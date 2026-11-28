"""Observe one original game's main thread under Windows guest debug events."""

import argparse
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
from pathlib import Path
import struct


EXECUTABLE_SHA256 = '01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf'
EXECUTABLE_SIZE = 3_084_288
TURN_UPKEEP = 0x005258C0
FACTION_UPKEEP = 0x00527290
ENEMY_TURN = 0x00579510
UNIT_TABLE = 0x00952828
UNIT_STRIDE = 52
UNIT_OWNER_OFFSET = 14
CURRENT_TURN = 0x009A64D4
ACTIVE_FACTION = 0x009A6820
SPARTAN_SLOT = 5

DEBUG_ONLY_THIS_PROCESS = 2
DBG_CONTINUE = 0x10002
DBG_EXCEPTION_NOT_HANDLED = 0x80010001
EXCEPTION_EVENT = 1
CREATE_PROCESS_EVENT = 3
EXIT_PROCESS_EVENT = 5
LOAD_DLL_EVENT = 6
BREAKPOINT_CODES = (0x80000003, 0x4000001F)
SINGLE_STEP_CODES = (0x80000004, 0x4000001E)
CONTEXT_READ = 0x10017
CONTEXT_DEBUG = 0x10010
CONTEXT_CONTROL_DEBUG = 0x10011
RESUME_FLAG = 0x10000
EXEC_AND_WRITE_WATCHES = 0xD0000055
MAX_EVENTS = 4096


class StartupInfo(c.Structure):
    _fields_ = [
        ('size', w.DWORD), ('reserved', w.LPWSTR), ('desktop', w.LPWSTR), ('title', w.LPWSTR),
        *((name, w.DWORD) for name in ('x', 'y', 'xsize', 'ysize', 'xchars', 'ychars', 'fill', 'flags')),
        ('show', w.WORD), ('reserved_size', w.WORD), ('reserved_bytes', c.c_void_p),
        ('stdin', w.HANDLE), ('stdout', w.HANDLE), ('stderr', w.HANDLE),
    ]


class ProcessInfo(c.Structure):
    _fields_ = [('process', w.HANDLE), ('thread', w.HANDLE), ('pid', w.DWORD), ('tid', w.DWORD)]


class Context32(c.Structure):
    _fields_ = [
        *((name, w.DWORD) for name in ('flags', 'Dr0', 'Dr1', 'Dr2', 'Dr3', 'Dr6', 'Dr7')),
        ('float_save', c.c_ubyte * 112),
        *((name, w.DWORD) for name in ('SegGs', 'SegFs', 'SegEs', 'SegDs', 'Edi', 'Esi', 'Ebx',
                                       'Edx', 'Ecx', 'Eax', 'Ebp', 'Eip', 'SegCs', 'EFlags', 'Esp', 'SegSs')),
        ('extended', c.c_ubyte * 512),
    ]


class ExceptionInfo(c.Structure):
    # This observer needs the exception code at offset zero of the native union.
    _fields_ = [('code', w.DWORD)]


class EventData(c.Union):
    # CREATE_PROCESS_DEBUG_INFO.hFile and LOAD_DLL_DEBUG_INFO.hFile both start
    # at union offset zero. Keep the complete Windows x64 union allocation.
    _fields_ = [('exception', ExceptionInfo), ('file', w.HANDLE), ('padding', c.c_byte * 160)]


class DebugEvent(c.Structure):
    _fields_ = [('code', w.DWORD), ('pid', w.DWORD), ('tid', w.DWORD), ('data', EventData)]


def windows_api():
    if c.sizeof(Context32) != 716 or c.sizeof(DebugEvent) != 176:
        raise RuntimeError('Original AI watcher requires 64-bit Windows Python and 32-bit game contexts')
    api = c.WinDLL('kernel32', use_last_error=True)
    signatures = {
        'CreateProcessW': (w.BOOL, w.LPCWSTR, w.LPWSTR, c.c_void_p, c.c_void_p, w.BOOL, w.DWORD,
                           c.c_void_p, w.LPCWSTR, c.POINTER(StartupInfo), c.POINTER(ProcessInfo)),
        'WaitForDebugEvent': (w.BOOL, c.POINTER(DebugEvent), w.DWORD),
        'ContinueDebugEvent': (w.BOOL, w.DWORD, w.DWORD, w.DWORD),
        'ReadProcessMemory': (w.BOOL, w.HANDLE, c.c_void_p, c.c_void_p, c.c_size_t, c.POINTER(c.c_size_t)),
        'Wow64GetThreadContext': (w.BOOL, w.HANDLE, c.POINTER(Context32)),
        'Wow64SetThreadContext': (w.BOOL, w.HANDLE, c.POINTER(Context32)),
        'SuspendThread': (w.DWORD, w.HANDLE),
        'ResumeThread': (w.DWORD, w.HANDLE),
        'CloseHandle': (w.BOOL, w.HANDLE),
    }
    for name, (result, *arguments) in signatures.items():
        function = getattr(api, name)
        function.restype, function.argtypes = result, arguments
    return api


def ensure(success):
    if not success:
        raise c.WinError(c.get_last_error())


class Observer:
    def __init__(self, output):
        self.api = windows_api()
        self.output = output
        self.info = ProcessInfo()
        self.event_count = 0
        self.unit_position = None
        self.previous_registers = None

    def emit(self, kind, **fields):
        self.event_count += 1
        if self.event_count > MAX_EVENTS:
            raise RuntimeError('Original AI trace exceeded its event limit')
        self.output.write(json.dumps({'kind': kind, **fields}) + '\n')

    def read(self, address, size):
        data = c.create_string_buffer(size)
        length = c.c_size_t()
        ensure(self.api.ReadProcessMemory(self.info.process, address, data, size, c.byref(length)))
        if length.value != size:
            raise RuntimeError('Incomplete original game memory read')
        return data.raw

    def word(self, address):
        return struct.unpack('<i', self.read(address, 4))[0]

    def context(self):
        ctx = Context32()
        ctx.flags = CONTEXT_READ
        ensure(self.api.Wow64GetThreadContext(self.info.thread, c.byref(ctx)))
        return ctx

    @staticmethod
    def registers(ctx):
        return ctx.Dr0, ctx.Dr1, ctx.Dr2, ctx.Dr3, ctx.Dr6, ctx.Dr7

    def replace_registers(self, registers):
        ctx = self.context()
        ctx.Dr0, ctx.Dr1, ctx.Dr2, ctx.Dr3, ctx.Dr6, ctx.Dr7 = registers
        ctx.flags = CONTEXT_DEBUG
        ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def arm(self, slot):
        if not 0 <= slot < 2048:
            raise RuntimeError('Original AI watched unit slot is out of bounds')
        position = UNIT_TABLE + UNIT_STRIDE * slot
        if (self.word(CURRENT_TURN) != 1 or self.read(0x00400000, 2) != b'MZ'
                or self.read(position + UNIT_OWNER_OFFSET, 1) != bytes([SPARTAN_SLOT])):
            raise RuntimeError('Original AI observer armed outside the declared fixture')
        hooks = (TURN_UPKEEP, FACTION_UPKEEP, ENEMY_TURN, position, 0, EXEC_AND_WRITE_WATCHES)
        ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original AI watchpoints failed hardware readback')
        finally:
            ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = position
        self.emit('ready')

    def restore(self):
        ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.replace_registers(self.previous_registers)
        finally:
            ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)

    def observe_hit(self):
        ctx = self.context()
        hits = ctx.Dr6 & 15
        common = {'turn': self.word(CURRENT_TURN), 'active': self.word(ACTIVE_FACTION)}
        if hits == 1:
            self.emit('turn-upkeep', **common)
        elif hits in (2, 4):
            kind = 'faction-upkeep' if hits == 2 else 'enemy-turn'
            self.emit(kind, faction=self.word(ctx.Esp + 4), **common)
        elif hits == 8:
            x, y = struct.unpack('<hh', self.read(self.unit_position, 4))
            self.emit('position-write', x=x, y=y, **common)
        else:
            raise RuntimeError('Original AI observer received an unexpected hardware event')
        ctx.EFlags |= RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = CONTEXT_CONTROL_DEBUG
        ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def continue_event(self, event):
        status = DBG_CONTINUE
        if event.code in (CREATE_PROCESS_EVENT, LOAD_DLL_EVENT) and event.data.file:
            self.api.CloseHandle(event.data.file)
        elif event.code == EXCEPTION_EVENT:
            code = event.data.exception.code
            if code in SINGLE_STEP_CODES and event.tid == self.info.tid and self.unit_position is not None:
                self.observe_hit()
            elif code not in BREAKPOINT_CODES:
                self.emit('debug-exception', code=code)
                status = DBG_EXCEPTION_NOT_HANDLED
        elif event.code == EXIT_PROCESS_EVENT:
            raise RuntimeError('Original game exited before its AI capture ended')
        ensure(self.api.ContinueDebugEvent(event.pid, event.tid, status))

    def run(self, executable, arm_path, stop_path):
        info = StartupInfo()
        info.size = c.sizeof(info)
        ensure(self.api.CreateProcessW(str(executable), None, None, None, False, DEBUG_ONLY_THIS_PROCESS,
                                       None, str(executable.parent), c.byref(info), c.byref(self.info)))
        self.emit('started')
        try:
            while not stop_path.is_file():
                if self.unit_position is None and arm_path.is_file():
                    self.arm(int(arm_path.read_text()))
                event = DebugEvent()
                if self.api.WaitForDebugEvent(c.byref(event), 200):
                    self.continue_event(event)
                elif c.get_last_error() != 121:  # ERROR_SEM_TIMEOUT
                    ensure(False)
            if self.unit_position is None:
                raise RuntimeError('Original AI observer ended before arming')
            self.restore()
            self.emit('finished')
        finally:
            self.api.CloseHandle(self.info.thread)
            self.api.CloseHandle(self.info.process)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('executable', type=Path)
    parser.add_argument('events', type=Path)
    parser.add_argument('arm', type=Path)
    parser.add_argument('stop', type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        Observer(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
