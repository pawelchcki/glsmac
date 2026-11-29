"""Observe original terrain clearing and vehicle removal during a coastal rise."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as debug
import sea_level_turn_win as rising


TILE_ITEMS_STORED = 0x00591328
REMOVE_CALL, REMOVE_RETURN, REMOVE = 0x00591639, 0x0059163E, 0x005C08C0
FARM_AND_ROAD = 0x8004
VEHICLE_ON_TILE = 2
TILE_XY = (21, 67)


class ShoreObserver(rising.SeaLevelObserver):
    def __init__(self, output):
        super().__init__(output)
        self.remove_stack = None

    def shore_items_address(self):
        x, y = TILE_XY
        return self.word(rising.MAP_POINTER) + rising.MAP_STRIDE * (20 * y + x // 2) + 8

    def gaian_units(self):
        count = self.word(rising.UNIT_COUNT)
        if count not in (6, 7):
            raise RuntimeError('Original shore observer lost its bounded vehicle count')
        result = []
        for slot in range(count):
            data = self.read(debug.UNIT_TABLE + slot * debug.UNIT_STRIDE, debug.UNIT_STRIDE)
            if data[14] == 1:
                result.append({'slot': slot, 'tile': list(struct.unpack_from('<hh', data)),
                               'owner': data[14], 'prototype': struct.unpack_from('<h', data, 10)[0]})
        return result

    def arm(self, slot):
        if (slot != 0 or self.word(debug.CURRENT_TURN) != 1 or self.word(rising.SHORE_THRESHOLD) != 60
                or self.word(rising.BASE_COUNT) != 7 or self.word(rising.UNIT_COUNT) != 7
                or list(self.climate().values()) not in ([1, 20, 18, 1, 0, 0], [1, 20, 19, 1, 0, 0])
                or self.tiles() != [[96, 64], [96, 60], [96, 64], [96, 64]]
                or self.word(self.shore_items_address()) & (FARM_AND_ROAD | VEHICLE_ON_TILE) != FARM_AND_ROAD | VEHICLE_ON_TILE
                or self.gaian_units() != [{'slot': 0, 'tile': list(TILE_XY), 'owner': 1, 'prototype': 2}]):
            raise RuntimeError('Original shore observer did not find the occupied farm and road')
        for returned, target in ((rising.CLIMATE_RETURN, rising.CLIMATE), (rising.NOTICE_RETURN, rising.NOTICE),
                                 (REMOVE_RETURN, REMOVE)):
            self.verify_call(returned, target)
        if (self.read(rising.SCHEDULE, 5) != b'\xa1\xd8\x67\x9a\x00'
                or self.read(rising.PROGRESS - 6, 6) != b'\x89\x0d\xd4\x67\x9a\x00'
                or self.read(TILE_ITEMS_STORED - 2, 2) != b'\x89\x08'):
            raise RuntimeError('Original shore scheduling or improvement store differs')
        hooks = (rising.SCHEDULE, rising.PROGRESS, rising.CLIMATE, rising.NOTICE, 0, rising.WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != rising.WATCHES:
                raise RuntimeError('Original shore observer failed hardware watchpoint readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def sample(self, kind, **extra):
        super().sample(kind, shore_items=self.word(self.shore_items_address()), gaian_units=self.gaian_units(), **extra)

    def climate_edge(self, ctx):
        if ctx.Eip == rising.CLIMATE:
            if not self.updated or self.climate_stack is not None:
                raise RuntimeError('Original shore refresh has no paired scheduled frame')
            self.climate_stack = ctx.Esp + 4
            ctx.Dr0, ctx.Dr1, ctx.Dr2 = TILE_ITEMS_STORED, REMOVE_CALL, rising.CLIMATE_RETURN
            self.sample('climate-entry')
        else:
            if (ctx.Eip, ctx.Esp) != (rising.CLIMATE_RETURN, self.climate_stack) or self.remove_stack is not None:
                raise RuntimeError('Original shore refresh finished with an unmatched vehicle or climate frame')
            self.climate_stack = None
            ctx.Dr2, ctx.Dr7 = rising.CLIMATE, 0x50
            self.sample('climate-return')

    def shore_edge(self, ctx):
        if ctx.Eip == TILE_ITEMS_STORED and ctx.Eax == self.shore_items_address():
            if self.word(ctx.Eax) & FARM_AND_ROAD:
                raise RuntimeError('Original flooded terrain store retained a road or farm')
            self.sample('improvement-clear')
        elif ctx.Eip == REMOVE_CALL:
            slot = self.word(ctx.Esp)
            if self.remove_stack is not None or slot != 0 or len(self.gaian_units()) != 1:
                raise RuntimeError('Original shoreline removal called an unexpected vehicle')
            self.remove_stack = ctx.Esp
            ctx.Dr1 = REMOVE_RETURN
            self.sample('vehicle-remove-entry', slot=slot)
        elif ctx.Eip == REMOVE_RETURN:
            if ctx.Esp != self.remove_stack or self.gaian_units():
                raise RuntimeError('Original flooded vehicle removal did not return cleanly')
            self.remove_stack = None
            ctx.Dr1 = REMOVE_CALL
            self.sample('vehicle-remove-return')
        else:
            raise RuntimeError('Original shore observer recorded a store outside the one prepared site')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 4 and (self.climate_stack is not None or self.word(ctx.Esp) == rising.CLIMATE_RETURN):
            self.climate_edge(ctx)
        elif hit in (1, 2) and self.climate_stack is not None:
            self.shore_edge(ctx)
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
        ShoreObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
