"""Read original base production calls and queue state without changing game memory."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

# The embeddable Windows Python runs this file by path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_turn_order_win as debug


PRODUCTION_ENTRY = 0x004F07E0
UPKEEP_CALL = 0x004F7A2F
PRODUCTION_RETURN = UPKEEP_CALL + 5
SELECTION_ENTRY = 0x004F81A0
SELECTION_RETURN = 0x004E61D5
COMMIT_ENTRY = 0x004E5A60
COMMIT_RETURN = 0x004E61DC
BASE_TABLE = 0x0097D040
BASE_STRIDE = 308
BASE_COUNT = 0x009A64CC
CURRENT_BASE_ID = 0x00689370
CURRENT_BASE_POINTER = 0x0090EA30
HUMAN_MASK = 0x009A64E8
EXECUTION_WATCHES = 0x55


class ProductionObserver(debug.Observer):
    def check_call(self, return_address, target):
        instruction = self.read(return_address - 5, 5)
        if instruction[0] != 0xE8 or return_address + struct.unpack_from('<i', instruction, 1)[0] != target:
            raise RuntimeError('Original production call target did not match its return edge')

    def base_state(self, slot, *, require_current=False):
        if not 0 <= slot < self.word(BASE_COUNT) <= 512:
            raise RuntimeError('Original production base slot out of bounds')
        address = BASE_TABLE + BASE_STRIDE * slot
        if require_current and (self.word(CURRENT_BASE_ID) != slot or self.word(CURRENT_BASE_POINTER) != address):
            raise RuntimeError('Original production current base ID and table pointer disagreed')
        raw = self.read(address, 84)
        x, y, owner = struct.unpack_from('<hhB', raw)
        if not (1 <= owner <= 7 and 0 <= x < 40 and 0 <= y < 80 and (x + y) % 2 == 0):
            raise RuntimeError('Original production base record is outside the fixture')
        if self.word(debug.ACTIVE_FACTION) != owner:
            raise RuntimeError('Original production base owner differed from the active faction')
        return dict(turn=self.word(debug.CURRENT_TURN), owner=owner, x=x, y=y,
                    minerals=struct.unpack_from('<i', raw, 64)[0], project_id=struct.unpack_from('<i', raw, 80)[0])

    def arm(self, slot):
        if (slot != 0 or self.word(debug.CURRENT_TURN) != 1 or self.read(0x00400000, 2) != b'MZ'
                or self.read(HUMAN_MASK, 1) != b'\x02' or self.word(BASE_COUNT) != 7):
            raise RuntimeError('Original production observer armed outside the declared fixture')
        self.check_call(PRODUCTION_RETURN, PRODUCTION_ENTRY)
        self.check_call(SELECTION_RETURN, SELECTION_ENTRY)
        self.check_call(COMMIT_RETURN, COMMIT_ENTRY)
        if self.read(SELECTION_RETURN, 2) != b'\x50\x57':
            raise RuntimeError('Original project selector return was not forwarded to the queue change')
        hooks = (PRODUCTION_ENTRY, PRODUCTION_RETURN, SELECTION_ENTRY, SELECTION_RETURN, 0, EXECUTION_WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original production watchpoints failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        # The inherited event loop uses this field as its armed flag.
        self.unit_position = True
        self.production_call = None
        self.decision = None
        self.emit('ready')

    def production_entry(self, ctx):
        if self.production_call is not None or self.decision is not None or self.word(ctx.Esp) != PRODUCTION_RETURN:
            raise RuntimeError('Unexpected original base production caller')
        slot = self.word(CURRENT_BASE_ID)
        state = self.base_state(slot, require_current=True)
        self.production_call = (slot, ctx.Esp + 4, state['owner'])
        self.emit('production-entry', **state)

    def production_return(self, ctx):
        if self.production_call is None or self.decision is not None:
            raise RuntimeError('Original production returned without a matching call')
        slot, stack, owner = self.production_call
        state = self.base_state(slot, require_current=True)
        if ctx.Esp != stack or state['owner'] != owner:
            raise RuntimeError('Original production return missed its saved stack or owner')
        result = c.c_int32(ctx.Eax).value
        self.emit('production-return', result=result, **state)
        self.production_call = None

    def selection_entry(self, ctx):
        return_address, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
        if return_address != SELECTION_RETURN:
            return
        if self.production_call is not None or self.decision is not None:
            raise RuntimeError('Original project selection overlapped another tracked call')
        state = self.base_state(slot)
        if self.read(HUMAN_MASK, 1)[0] & (1 << state['owner']):
            raise RuntimeError('Original rival project selection resolved to a human base')
        self.decision = (slot, ctx.Esp + 4, state['owner'], state['project_id'])
        self.emit('selection-entry', **state)

    def selection_return(self, ctx):
        if self.decision is None:
            raise RuntimeError('Original project selector returned without a matching call')
        slot, stack, owner, previous = self.decision
        state = self.base_state(slot)
        if ctx.Esp != stack or (state['owner'], state['project_id']) != (owner, previous):
            raise RuntimeError('Original project selector changed the base identity or queue before returning')
        selected = c.c_int32(ctx.Eax).value
        self.decision = (slot, ctx.Esp - 8, owner, previous, selected)
        self.emit('selection-return', selected=selected, **state)
        ctx.Dr2, ctx.Dr3 = COMMIT_ENTRY, COMMIT_RETURN

    def commit_entry(self, ctx):
        if self.decision is None:
            raise RuntimeError('Original queue change lacked a project selection')
        slot, stack, owner, previous, selected = self.decision
        return_address, argument, project = struct.unpack('<Iii', self.read(ctx.Esp, 12))
        state = self.base_state(slot)
        if (return_address != COMMIT_RETURN or ctx.Esp + 4 != stack or (argument, project) != (slot, selected)
                or (state['owner'], state['project_id']) != (owner, previous)):
            raise RuntimeError('Original queue change arguments disagreed with its project selector')
        self.emit('commit-entry', selected=project, **state)

    def commit_return(self, ctx):
        if self.decision is None:
            raise RuntimeError('Original queue change returned without a selection')
        slot, stack, owner, _, selected = self.decision
        state = self.base_state(slot)
        if ctx.Esp != stack or (state['owner'], state['project_id']) != (owner, selected):
            raise RuntimeError('Original queue change did not retain its selected project for the tracked base')
        self.emit('commit-return', **state)
        self.decision = None
        ctx.Dr2, ctx.Dr3 = SELECTION_ENTRY, SELECTION_RETURN

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 1 and ctx.Eip == PRODUCTION_ENTRY:
            self.production_entry(ctx)
        elif hit == 2 and ctx.Eip == PRODUCTION_RETURN:
            self.production_return(ctx)
        elif hit == 4 and ctx.Eip == SELECTION_ENTRY:
            self.selection_entry(ctx)
        elif hit == 8 and ctx.Eip == SELECTION_RETURN:
            self.selection_return(ctx)
        elif hit == 4 and ctx.Eip == COMMIT_ENTRY:
            self.commit_entry(ctx)
        elif hit == 8 and ctx.Eip == COMMIT_RETURN:
            self.commit_return(ctx)
        else:
            raise RuntimeError('Original production observer received an unexpected hardware event')
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if self.production_call is not None or self.decision is not None:
            raise RuntimeError('Original production observation ended inside a tracked call')
        super().restore()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('executable', type=Path)
    parser.add_argument('events', type=Path)
    parser.add_argument('arm', type=Path)
    parser.add_argument('stop', type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        ProductionObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
