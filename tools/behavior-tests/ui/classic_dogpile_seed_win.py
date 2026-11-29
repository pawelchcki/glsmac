"""Set the declared two RNG inputs of the pinned original Classic GUI thread."""

import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
from pathlib import Path
import struct
import sys


CLASSIC_SHA256 = '0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01'
CRT_TLS_INDEX = 0x006C5620
GAME_SEED = 0x009C3974
GUI_TEB_TLS = 0xE10
CRT_SEED_OFFSET = 0x14


class ThreadBasicInfo(c.Structure):
    _fields_ = [('exit', c.c_long), ('teb', c.c_void_p), ('pid', c.c_void_p),
                ('tid', c.c_void_p), ('affinity', c.c_size_t), ('priority', c.c_long),
                ('base_priority', c.c_long)]


def bind(library, name, args, result):
    function = getattr(library, name)
    function.argtypes = args
    function.restype = result
    return function


def seed_gui(seed):
    kernel = c.WinDLL('kernel32', use_last_error=True)
    user = c.WinDLL('user32', use_last_error=True)
    nt = c.WinDLL('ntdll')
    callback = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    enumerate_windows = bind(user, 'EnumWindows', [callback, w.LPARAM], w.BOOL)
    visible = bind(user, 'IsWindowVisible', [w.HWND], w.BOOL)
    client_rect = bind(user, 'GetClientRect', [w.HWND, c.POINTER(w.RECT)], w.BOOL)
    client_thread = bind(user, 'GetWindowThreadProcessId', [w.HWND, c.POINTER(w.DWORD)], w.DWORD)
    open_process = bind(kernel, 'OpenProcess', [w.DWORD, w.BOOL, w.DWORD], w.HANDLE)
    open_thread = bind(kernel, 'OpenThread', [w.DWORD, w.BOOL, w.DWORD], w.HANDLE)
    close_handle = bind(kernel, 'CloseHandle', [w.HANDLE], w.BOOL)
    image_name = bind(kernel, 'QueryFullProcessImageNameW', [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)], w.BOOL)
    transfer_args = [w.HANDLE, c.c_void_p, c.c_void_p, c.c_size_t, c.POINTER(c.c_size_t)]
    read_memory = bind(kernel, 'ReadProcessMemory', transfer_args, w.BOOL)
    write_memory = bind(kernel, 'WriteProcessMemory', transfer_args, w.BOOL)
    thread_info = bind(nt, 'NtQueryInformationThread', [
        w.HANDLE, w.DWORD, c.c_void_p, w.ULONG, c.POINTER(w.ULONG),
    ], c.c_long)
    windows = []

    @callback
    def visit(window, _):
        rect = w.RECT()
        process_id = w.DWORD()
        if visible(window) and client_rect(window, c.byref(rect)) and (rect.right, rect.bottom) == (1024, 768):
            thread_id = client_thread(window, c.byref(process_id))
            windows.append((process_id.value, thread_id))
        return True

    if not enumerate_windows(visit, 0) or len(windows) != 1:
        raise RuntimeError('expected one original Classic viewport')
    process_id, thread_id = windows[0]
    process = open_process(0x438, False, process_id)
    thread = open_thread(0x40, False, thread_id)
    try:
        if not process or not thread:
            raise c.WinError(c.get_last_error())
        image_buffer = c.create_unicode_buffer(32768)
        capacity = w.DWORD(len(image_buffer))
        if not image_name(process, 0, image_buffer, c.byref(capacity)):
            raise c.WinError(c.get_last_error())
        image_path = Path(image_buffer.value)
        if image_path.name.casefold() != 'terran.exe' or hashlib.sha256(image_path.read_bytes()).hexdigest() != CLASSIC_SHA256:
            raise RuntimeError('unexpected original Classic seed fixture image')

        def word(address):
            output = c.create_string_buffer(4)
            got = c.c_size_t()
            if not read_memory(process, address, output, len(output), c.byref(got)) or got.value != len(output):
                raise c.WinError(c.get_last_error())
            return struct.unpack('<I', output.raw)[0]

        def write_word(address, number):
            value = c.c_uint32(number)
            written = c.c_size_t()
            if (not write_memory(process, address, c.byref(value), 4, c.byref(written))
                    or written.value != 4 or word(address) != number):
                raise RuntimeError('original Classic seed write verification failed')

        info = ThreadBasicInfo()
        returned = w.ULONG()
        if thread_info(thread, 0, c.byref(info), c.sizeof(info), c.byref(returned)) or not info.teb:
            raise RuntimeError('original Classic GUI thread information unavailable')
        if info.pid != process_id or info.tid != thread_id:
            raise RuntimeError('original Classic GUI thread identity differs')
        matching_tebs = []
        for teb in (info.teb, info.teb + 0x2000, info.teb - 0x2000):
            try:
                if word(teb + 0x18) == teb and word(teb + 0x20) == process_id and word(teb + 0x24) == thread_id:
                    matching_tebs.append(teb)
            except OSError:
                continue
        if len(matching_tebs) != 1:
            raise RuntimeError('expected one original 32-bit Classic thread environment block')
        tls = word(CRT_TLS_INDEX)
        if not 0 <= tls < 64:
            raise RuntimeError('original Classic CRT TLS index differs')
        thread_data = word(matching_tebs[0] + GUI_TEB_TLS + tls * 4)
        if word(thread_data) != thread_id:
            raise RuntimeError('original Classic CRT thread data differs')
        addresses = {'crt': thread_data + CRT_SEED_OFFSET, 'game': GAME_SEED}
        prior = {field: word(address) for field, address in addresses.items()}
        for address in addresses.values():
            write_word(address, seed)
        return {'seed': seed, 'prior': prior,
                'readback': {field: word(address) for field, address in addresses.items()}}
    finally:
        if process:
            close_handle(process)
        if thread:
            close_handle(thread)


def main():
    receipt = Path(sys.argv[1])
    seed = int(sys.argv[2])
    if not 0 <= seed <= 0xFFFFFFFF:
        raise ValueError('original Classic RNG seed must fit an unsigned word')
    result = seed_gui(seed)
    receipt.write_text(json.dumps(result, sort_keys=True) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
