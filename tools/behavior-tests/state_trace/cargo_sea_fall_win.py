"""Observe the original falling-sea climate call around a loaded Transport."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as debug
import sea_level_turn_win as rising


REMOVE_CALL, REMOVE_RETURN, REMOVE = 0x00591639, 0x0059163E, 0x005C08C0
SHORE = (21, 67)


class CargoFallObserver(rising.SeaLevelObserver):
    def __init__(self, output):
        super().__init__(output)
        self.remove_stack = None

    def gaian_units(self):
        count = self.word(rising.UNIT_COUNT)
        if not 6 <= count <= 8:
            raise RuntimeError('Original loaded Transport observer lost its bounded vehicle census')
        result = []
        for slot in range(count):
            row = self.read(debug.UNIT_TABLE + slot * debug.UNIT_STRIDE, debug.UNIT_STRIDE)
            if row[14] == 1:
                result.append(dict(slot=slot, tile=list(struct.unpack_from('<hh', row)),
                                   prototype=struct.unpack_from('<h', row, 10)[0], order=row[17],
                                   transport_link=struct.unpack_from('<h', row, 20)[0],
                                   spent=row[40], damage=row[16]))
        return result

    def arm(self, slot):
        initial = self.climate()
        tile = self.tiles()[1]
        actors = self.gaian_units()
        if (slot != 0 or self.word(debug.CURRENT_TURN) != 2 or self.word(rising.SHORE_THRESHOLD) != 60
                or self.word(rising.BASE_COUNT) != 7 or self.word(rising.UNIT_COUNT) != 8
                or list(initial.values()) not in ([1, 20, 18, -1, 0, 0], [1, 20, 19, -1, 0, 0])
                or (tile[0] >> 5, tile[1]) != (2, 59)
                or [(row['slot'], row['prototype'], row['tile'], row['order']) for row in actors]
                != [(0, 2, list(SHORE), 1), (7, 68, list(SHORE), 2)]
                or actors[0]['transport_link'] != 7):
            raise RuntimeError('Original cargo sea-fall watch missed the loaded Transport on its prepared shelf')
        for returned, target in ((rising.CLIMATE_RETURN, rising.CLIMATE), (rising.NOTICE_RETURN, rising.NOTICE),
                                 (REMOVE_RETURN, REMOVE)):
            self.verify_call(returned, target)
        if (self.read(rising.SCHEDULE, 5) != b'\xa1\xd8\x67\x9a\x00'
                or self.read(rising.PROGRESS - 6, 6) != b'\x89\x0d\xd4\x67\x9a\x00'):
            raise RuntimeError('Original cargo sea-fall scheduling and progress store differ')
        hooks = (rising.SCHEDULE, rising.PROGRESS, rising.CLIMATE, rising.NOTICE, 0, rising.WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            readback = self.registers(self.context())
            if readback[:4] != hooks[:4] or readback[5] != rising.WATCHES:
                raise RuntimeError('Original cargo sea-fall hooks failed the native hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def sample(self, kind, **extra):
        turn, active = self.word(debug.CURRENT_TURN), self.word(debug.ACTIVE_FACTION)
        if (turn, active) != (3, 7):
            raise RuntimeError('Original sea fall escaped the expected MY2103 global turn edge')
        self.emit(kind, turn=turn, active_slot=active, climate=self.climate(), tiles=self.tiles(),
                  units=self.word(rising.UNIT_COUNT), bases=self.word(rising.BASE_COUNT), gaian=self.gaian_units(), **extra)

    def climate_edge(self, ctx):
        if ctx.Eip == rising.CLIMATE:
            if not self.updated or self.climate_stack is not None:
                raise RuntimeError('Original cargo climate action lacks its scheduled turn')
            self.climate_stack = ctx.Esp + 4
            ctx.Dr0, ctx.Dr2 = REMOVE_CALL, rising.CLIMATE_RETURN
            ctx.Dr7 = 0x51
            self.sample('climate-entry')
        else:
            if (ctx.Eip, ctx.Esp) != (rising.CLIMATE_RETURN, self.climate_stack) or self.remove_stack is not None:
                raise RuntimeError('Original cargo climate action lost a paired native stack')
            self.climate_stack = None
            ctx.Dr2, ctx.Dr7 = rising.CLIMATE, 0x50
            self.sample('climate-return')

    def removal_edge(self, ctx):
        if ctx.Eip == REMOVE_CALL:
            slot = self.word(ctx.Esp)
            hulls = [row for row in self.gaian_units() if row['slot'] == slot and row['prototype'] == 68]
            if self.remove_stack is not None or len(hulls) != 1:
                raise RuntimeError('Original climate removal targets an unexpected vehicle')
            self.remove_stack = ctx.Esp
            ctx.Dr0 = REMOVE_RETURN
            self.sample('vehicle-remove-entry', slot=slot)
        else:
            if (ctx.Eip, ctx.Esp) != (REMOVE_RETURN, self.remove_stack):
                raise RuntimeError('Original climate vehicle removal lost its paired stack')
            self.remove_stack = None
            ctx.Dr0 = REMOVE_CALL
            self.sample('vehicle-remove-return')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 4 and (self.climate_stack is not None or self.word(ctx.Esp) == rising.CLIMATE_RETURN):
            self.climate_edge(ctx)
        elif hit == 1 and self.climate_stack is not None:
            self.removal_edge(ctx)
        elif hit == 8 and self.word(ctx.Esp) == rising.NOTICE_RETURN:
            tag = struct.unpack('<I', self.read(ctx.Esp + 8, 4))[0]
            if self.read(tag, 11) != b'SEAFALLING\0' or self.climate_stack is not None:
                raise RuntimeError('Original cargo climate route did not emit its verified falling-sea notice')
            self.sample('sea-fall-notice')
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
        CargoFallObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
