"""Observe the original falling-sea branch at the pinned climate edges."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as debug
import sea_level_turn_win as rising


class SeaFallObserver(rising.SeaLevelObserver):
    def arm(self, slot):
        initial = self.climate()
        tiles = self.tiles()
        if (slot != 0 or self.word(debug.CURRENT_TURN) != 1 or self.word(rising.SHORE_THRESHOLD) != 60
                or self.word(rising.BASE_COUNT) != 7 or self.word(rising.UNIT_COUNT) != 7
                or list(initial.values()) not in ([1, 20, 18, -1, 0, 0], [1, 20, 19, -1, 0, 0])
                or [(climate >> 5, contour) for climate, contour in tiles] != [(2, 59)] * 3 + [(3, 64)]):
            raise RuntimeError('Original sea-fall observer missed its prepared adjacent shelf')
        self.verify_call(rising.CLIMATE_RETURN, rising.CLIMATE)
        self.verify_call(rising.NOTICE_RETURN, rising.NOTICE)
        if (self.read(rising.SCHEDULE, 5) != b'\xa1\xd8\x67\x9a\x00'
                or self.read(rising.PROGRESS - 6, 6) != b'\x89\x0d\xd4\x67\x9a\x00'):
            raise RuntimeError('Original sea-fall schedule or progress store differs')
        hooks = (rising.SCHEDULE, rising.PROGRESS, rising.CLIMATE, rising.NOTICE, 0, rising.WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != rising.WATCHES:
                raise RuntimeError('Original sea-fall observer failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def observe_hit(self):
        ctx = self.context()
        if ctx.Dr6 & 15 != 8 or self.word(ctx.Esp) != rising.NOTICE_RETURN:
            super().observe_hit()
            return
        tag = struct.unpack('<I', self.read(ctx.Esp + 8, 4))[0]
        if self.read(tag, 11) != b'SEAFALLING\0' or self.climate_stack is not None:
            raise RuntimeError('Original scheduled notice did not enter with the verified falling-sea tag')
        self.sample('sea-fall-notice')
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        SeaFallObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
