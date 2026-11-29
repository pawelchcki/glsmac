"""Observe original turn scheduling, climate refresh and sea-rise notice calls."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as debug


SCHEDULE, PROGRESS = 0x00525AF9, 0x00525B22
CLIMATE, CLIMATE_RETURN = 0x005C5A30, 0x00525B73
NOTICE, NOTICE_RETURN = 0x0048C0A0, 0x00525BAC
WATCHES = 0x55
CLIMATE_BASE, SEA_LEVEL, CLIMATE_LEVEL, SHORE_THRESHOLD = 0x009A67CC, 0x0094987C, 0x009A6824, 0x0068FB58
CLIMATE_FIELDS = ('step', 'threshold', 'progress', 'pending', 'sea_level', 'warming_level')
TILES = [(20, 66), (21, 67), (20, 68), (19, 67)]
MAP_POINTER, MAP_STRIDE = 0x0094A30C, 44
UNIT_COUNT, BASE_COUNT = 0x009A64C8, 0x009A64CC


class SeaLevelObserver(debug.Observer):
    def __init__(self, output):
        super().__init__(output)
        self.climate_stack = None
        self.scheduled = False
        self.updated = False

    def verify_call(self, returned, target):
        code = self.read(returned - 5, 5)
        if code[0] != 0xE8 or returned + struct.unpack_from('<i', code, 1)[0] != target:
            raise RuntimeError('Original sea-level call site no longer matches its loaded target')

    def climate(self):
        schedule = struct.unpack('<4i', self.read(CLIMATE_BASE, 16))
        return dict(zip(CLIMATE_FIELDS, (*schedule, self.word(SEA_LEVEL), self.word(CLIMATE_LEVEL)), strict=True))

    def tiles(self):
        base = self.word(MAP_POINTER)
        return [list(self.read(base + MAP_STRIDE * (20 * y + x // 2), 2)) for x, y in TILES]

    def arm(self, slot):
        initial = self.climate()
        if (slot != 0 or self.word(debug.CURRENT_TURN) != 1 or self.word(SHORE_THRESHOLD) != 60
                or self.word(BASE_COUNT) != 7 or self.word(UNIT_COUNT) != 7
                or list(initial.values()) not in ([1, 20, 18, 1, 0, 0], [1, 20, 19, 1, 0, 0])
                or self.tiles() != [[96, 60]] * 3 + [[96, 64]]):
            raise RuntimeError('Original sea-level observer missed the guarded scheduled lowland world')
        self.verify_call(CLIMATE_RETURN, CLIMATE)
        self.verify_call(NOTICE_RETURN, NOTICE)
        if (self.read(SCHEDULE, 5) != b'\xa1\xd8\x67\x9a\x00'
                or self.read(PROGRESS - 6, 6) != b'\x89\x0d\xd4\x67\x9a\x00'):
            raise RuntimeError('Original sea-level schedule or progress store differs')
        hooks = (SCHEDULE, PROGRESS, CLIMATE, NOTICE, 0, WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != WATCHES:
                raise RuntimeError('Original sea-level observer failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def sample(self, kind, **extra):
        turn, active = self.word(debug.CURRENT_TURN), self.word(debug.ACTIVE_FACTION)
        if (turn, active) != (2, 7):
            raise RuntimeError('Original scheduled sea-level observation escaped the declared turn edge')
        self.emit(kind, turn=turn, active_slot=active, climate=self.climate(), tiles=self.tiles(),
                  units=self.word(UNIT_COUNT), bases=self.word(BASE_COUNT), **extra)

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 1:
            if self.scheduled:
                raise RuntimeError('Original sea-level observer saw another schedule pass')
            self.scheduled = True
            self.sample('schedule-check')
        elif hit == 2:
            if not self.scheduled or self.updated:
                raise RuntimeError('Original sea-level progress did not follow the schedule check')
            self.updated = True
            self.sample('progress-write')
        elif hit == 4:
            if ctx.Eip == CLIMATE:
                if self.word(ctx.Esp) == CLIMATE_RETURN:
                    if not self.updated or self.climate_stack is not None:
                        raise RuntimeError('Original climate refresh has no paired scheduled update')
                    self.climate_stack = ctx.Esp + 4
                    ctx.Dr2 = CLIMATE_RETURN
                    self.sample('climate-entry')
            else:
                if (ctx.Eip, ctx.Esp) != (CLIMATE_RETURN, self.climate_stack):
                    raise RuntimeError('Original climate refresh did not return to its bound stack')
                self.climate_stack = None
                ctx.Dr2 = CLIMATE
                self.sample('climate-return')
        elif hit == 8 and self.word(ctx.Esp) == NOTICE_RETURN:
            tag = struct.unpack('<I', self.read(ctx.Esp + 8, 4))[0]
            if self.read(tag, 10) != b'SEARISING\0' or self.climate_stack is not None:
                raise RuntimeError('Original scheduled notice did not enter with the verified rising-sea tag')
            self.sample('sea-rise-notice')
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))

    def restore(self):
        if not self.updated or self.climate_stack is not None:
            raise RuntimeError('Original sea-level watch ended before its scheduling or climate return')
        super().restore()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        SeaLevelObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
