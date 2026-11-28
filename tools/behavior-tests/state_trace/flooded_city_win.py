"""Observe original submerged-city population and emergency facility transitions."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as debug
import sea_level_turn_win as rising


CITY = 0x0097D040
FACILITY_OFFSET, DOME = 140, 26
FACTION_SUBMERGED = 0x009B2294
INSTALL_CALL, INSTALL_RETURN, INSTALL = 0x00591415, 0x0059141A, 0x004E48B0
COUNT_STORED = 0x0059145A


class FloodObserver(rising.SeaLevelObserver):
    def __init__(self, output):
        super().__init__(output)
        self.install_stack = None

    def city(self):
        row = self.read(CITY, 152)
        if struct.unpack_from('<hhB', row) != (19, 67, 1):
            raise RuntimeError('Original flood watch lost the prepared Gaian city')
        dome = bool(row[FACILITY_OFFSET + DOME // 8] & (1 << (DOME % 8)))
        return {'population': struct.unpack_from('<b', row, 6)[0], 'pressure_dome': dome,
                'stored_nutrients': struct.unpack_from('<i', row, 60)[0],
                'submerged_count': self.word(FACTION_SUBMERGED)}

    def arm(self, slot):
        city = self.city()
        if (slot != 0 or self.word(debug.CURRENT_TURN) != 1 or self.word(rising.SHORE_THRESHOLD) != 60
                or self.word(rising.BASE_COUNT) != 7 or self.word(rising.UNIT_COUNT) != 7
                or list(self.climate().values()) != [1, 20, 19, 1, 0, 0]
                or self.tiles() != [[96, 64]] * 3 + [[96, 60]]
                or (city['population'], city['stored_nutrients']) != (6, 16)):
            raise RuntimeError('Original flood watch did not find its prepared shoreline city')
        for returned, target in ((rising.CLIMATE_RETURN, rising.CLIMATE), (rising.NOTICE_RETURN, rising.NOTICE),
                                 (INSTALL_RETURN, INSTALL)):
            self.verify_call(returned, target)
        if (self.read(rising.SCHEDULE, 5) != b'\xa1\xd8\x67\x9a\x00'
                or self.read(rising.PROGRESS - 6, 6) != b'\x89\x0d\xd4\x67\x9a\x00'
                or self.read(INSTALL_CALL - 6, 6) != b'\x88\x8e\x46\xd0\x97\x00'
                or self.read(COUNT_STORED - 7, 7) != b'\x89\x0c\x9d\x90\x22\x9b\x00'):
            raise RuntimeError('Original flood scheduling or casualty stores differ')
        hooks = (rising.SCHEDULE, rising.PROGRESS, rising.CLIMATE, rising.NOTICE, 0, rising.WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != rising.WATCHES:
                raise RuntimeError('Original flood watch failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def sample(self, kind, **extra):
        super().sample(kind, city=self.city(), **extra)

    def climate_edge(self, ctx):
        if ctx.Eip == rising.CLIMATE:
            if not self.updated or self.climate_stack is not None:
                raise RuntimeError('Original shoreline refresh has no paired scheduled update')
            self.climate_stack = ctx.Esp + 4
            ctx.Dr0, ctx.Dr1, ctx.Dr2 = INSTALL_CALL, INSTALL_RETURN, rising.CLIMATE_RETURN
            self.sample('climate-entry')
        else:
            if (ctx.Eip, ctx.Esp) != (rising.CLIMATE_RETURN, self.climate_stack) or self.install_stack is not None:
                raise RuntimeError('Original shoreline refresh left an unpaired native frame')
            self.climate_stack = None
            ctx.Dr2, ctx.Dr7 = rising.CLIMATE, 0x50
            self.sample('climate-return')

    def emergency_edge(self, ctx):
        if ctx.Eip == INSTALL_CALL:
            facility, target, installed = struct.unpack('<3i', self.read(ctx.Esp, 12))
            if self.install_stack is not None or (facility, target, installed, ctx.Esi) != (DOME, 0, 1, 0):
                raise RuntimeError('Original emergency facility call did not match the prepared city')
            self.install_stack = ctx.Esp
            self.sample('population-write', facility=facility, base_slot=target)
        elif ctx.Eip == INSTALL_RETURN:
            if ctx.Esp != self.install_stack or not self.city()['pressure_dome']:
                raise RuntimeError('Original emergency facility did not return installed')
            self.install_stack = None
            ctx.Dr1 = COUNT_STORED
            self.sample('emergency-dome-installed')
        elif ctx.Eip == COUNT_STORED and ctx.Ebx == 1 and self.city()['submerged_count'] == 1:
            self.sample('submerged-count-write')
            ctx.Dr7 &= ~0x5
        else:
            raise RuntimeError('Original flood watch received an unexpected casualty event')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 4 and (self.climate_stack is not None or self.word(ctx.Esp) == rising.CLIMATE_RETURN):
            self.climate_edge(ctx)
        elif hit in (1, 2) and self.climate_stack is not None:
            self.emergency_edge(ctx)
        else:
            super().observe_hit()
            return
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        FloodObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
