"""Observe a University city growing and adding an original worked tile."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

SOURCE = Path(__file__).resolve()
sys.path[:0] = [str(SOURCE.parent), str(SOURCE.parents[1])]
import ai_turn_order_win as debug
from ai_city_growth_contract import decode_base


GROWTH = 0x004EF1C0
GROWTH_RETURN = 0x004F7A57
YIELD = 0x004E80B0
YIELD_RETURNS = {
    0x004F7A20: 'base-upkeep-before-growth',
    0x004EC3D6: 'base-compute',
    0x004EF69F: 'growth-recalculation',
    0x004F7A94: 'base-upkeep-after-growth',
}
RESOURCE_YIELD = 0x004E7DC0
ADD_RESOURCE_RETURNS = {0x004E8D9F, 0x004E901A}
BASE_TABLE = 0x0097D040
BASE_COUNT = 0x009A64CC
BASE_INDEX = 0x00689370
BASE_POINTER = 0x0090EA30
BASE_STRIDE = 308
HUMAN_MASK = 0x009A64E8
POPULATION_OFFSET = 6
WORKED_MASK_OFFSET = 120
POPULATION_WRITE = 0x004EF68B
MASK_PREPARE = 0x004E8143
MASK_COMMIT = 0x004E9312
WATCH_CONFIGURATION = 0xD1000055
POPULATION_WRITE_MODE = 0x01000000


class CityGrowthObserver(debug.Observer):
    def arm(self, slot):
        if (self.word(debug.CURRENT_TURN) != 8 or self.read(HUMAN_MASK, 1) != b'\x02'
                or self.read(0x00400000, 2) != b'MZ' or not 0 <= slot < self.word(BASE_COUNT) == 7):
            raise RuntimeError('Original city growth observer armed outside the declared seven-base opening')
        self.slot = slot
        self.address = BASE_TABLE + slot * BASE_STRIDE
        base = self.base()
        if (base['owner'], base['x'], base['y'], base['population']) != (3, 12, 8, 1):
            raise RuntimeError('Original city growth fixture did not identify University Base')
        edges = {GROWTH_RETURN: GROWTH, **{ret: YIELD for ret in YIELD_RETURNS},
                 **{ret: RESOURCE_YIELD for ret in ADD_RESOURCE_RETURNS}}
        for ret, target in edges.items():
            instruction = self.read(ret - 5, 5)
            if instruction[0] != 0xE8 or ret + struct.unpack_from('<i', instruction, 1)[0] != target:
                raise RuntimeError('Original city growth call edge did not match its verified target')
        stores = {POPULATION_WRITE: b'\x88\x58\x06', MASK_PREPARE: b'\x89\x70\x78', MASK_COMMIT: b'\x89\x46\x78'}
        for ret, instruction in stores.items():
            if self.read(ret - len(instruction), len(instruction)) != instruction:
                raise RuntimeError('Original city growth store did not match its native field')
        for ret in ADD_RESOURCE_RETURNS:
            if self.read(ret + 14, 13) != b'\x8b\x14\x0f\x83\xc7\x04\x03\xd0\x43\x89\x54\x0f\xfc':
                raise RuntimeError('Original selected tile resource did not match its accumulation path')
        hooks = (GROWTH, YIELD, self.address + POPULATION_OFFSET, self.address + WORKED_MASK_OFFSET,
                 0, WATCH_CONFIGURATION)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original city growth watchpoints failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.growth_stack = None
        self.yield_frame = None
        self.resource_frame = None
        # The shared debugger loop uses this field as its armed flag.
        self.unit_position = True
        self.emit('ready')

    def base(self):
        if not 0 <= self.slot < self.word(BASE_COUNT) == 7:
            raise RuntimeError('Original city growth lost the declared base inventory')
        return decode_base(self.read(self.address, BASE_STRIDE))

    def current_base(self):
        return (self.word(debug.ACTIVE_FACTION) == 3 and self.word(BASE_INDEX) == self.slot
                and self.word(BASE_POINTER) == self.address)

    def sample(self, kind, **extra):
        base = self.base()
        if (self.word(debug.CURRENT_TURN) != 8 or not self.current_base()
                or (base['owner'], base['x'], base['y']) != (3, 12, 8)):
            raise RuntimeError('Original city growth event escaped the active University Base')
        self.emit(kind, turn=8, base=base, **extra)

    def growth(self, ctx):
        if ctx.Eip == GROWTH:
            if not self.current_base():
                return
            if self.growth_stack is not None or self.word(ctx.Esp) != GROWTH_RETURN:
                raise RuntimeError('Original city growth entered from an unexpected caller')
            self.growth_stack = ctx.Esp + 4
            self.sample('growth-entry')
            ctx.Dr0 = GROWTH_RETURN
        elif ctx.Eip == GROWTH_RETURN and self.growth_stack == ctx.Esp and self.yield_frame is None:
            self.sample('growth-return')
            self.growth_stack = None
            ctx.Dr0 = GROWTH
        else:
            raise RuntimeError('Original city growth lost its verified return frame')

    def yield_edge(self, ctx):
        if ctx.Eip == YIELD:
            if not self.current_base():
                return
            ret = self.word(ctx.Esp)
            if self.yield_frame is not None or ret not in YIELD_RETURNS:
                raise RuntimeError('Original city yield entered from an unexpected caller')
            source = YIELD_RETURNS[ret]
            self.yield_frame = (ret, ctx.Esp + 4, source)
            ctx.Dr1 = ret
            if source == 'growth-recalculation':
                if self.growth_stack is None:
                    raise RuntimeError('Original post-growth yields escaped base_growth')
                ctx.Dr2 = RESOURCE_YIELD
                ctx.Dr7 &= ~POPULATION_WRITE_MODE
            self.sample('yield-entry', source=source)
            return
        if self.yield_frame is None or (ctx.Eip, ctx.Esp) != self.yield_frame[:2] or self.resource_frame is not None:
            raise RuntimeError('Original city yield returned with a mismatched frame')
        self.sample('yield-return', source=self.yield_frame[2])
        self.yield_frame = None
        ctx.Dr1, ctx.Dr2, ctx.Dr7 = YIELD, self.address + POPULATION_OFFSET, WATCH_CONFIGURATION

    def population_or_resource(self, ctx):
        if ctx.Eip == POPULATION_WRITE:
            if self.growth_stack is None or ctx.Eax != self.address:
                raise RuntimeError('Original population store did not belong to the tracked growth call')
            self.sample('population-write')
        elif ctx.Eip == RESOURCE_YIELD:
            ret, kind, owner, slot, x, y = struct.unpack('<Iiiiii', self.read(ctx.Esp, 24))
            if ret in ADD_RESOURCE_RETURNS and (x, y) == (14, 8) and kind in (0, 1, 2):
                if (owner, slot) != (3, self.slot) or self.resource_frame is not None:
                    raise RuntimeError('Original selected tile resource call lost its faction or city')
                self.resource_frame = (ret, ctx.Esp + 4, kind, x, y)
                ctx.Dr2 = ret
        elif self.resource_frame is not None and (ctx.Eip, ctx.Esp) == self.resource_frame[:2]:
            _, _, kind, x, y = self.resource_frame
            if ctx.Edi != 192 + 4 * kind:
                raise RuntimeError('Original selected tile yield missed its actual intake accumulator')
            self.sample('tile-yield', resource=kind, tile_x=x, tile_y=y, amount=c.c_int32(ctx.Eax).value)
            self.resource_frame = None
            ctx.Dr2 = RESOURCE_YIELD
        else:
            raise RuntimeError('Original city growth received an unexpected population or resource watch')

    def mask_write(self, ctx):
        if self.yield_frame is None:
            raise RuntimeError('Original worked tile store escaped its yield calculation')
        if ctx.Eip == MASK_PREPARE and ctx.Eax == self.address:
            self.sample('mask-prepare')
        elif ctx.Eip == MASK_COMMIT and ctx.Esi == self.address:
            self.sample('mask-commit')
        else:
            raise RuntimeError('Original worked tile store missed its verified instruction or target')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 1:
            self.growth(ctx)
        elif hit == 2:
            self.yield_edge(ctx)
        elif hit == 4:
            self.population_or_resource(ctx)
        elif hit == 8:
            self.mask_write(ctx)
        else:
            raise RuntimeError('Unexpected original city growth hardware event')
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if any(frame is not None for frame in (self.growth_stack, self.yield_frame, self.resource_frame)):
            raise RuntimeError('Original city growth observer stopped inside an observed call')
        super().restore()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for operand in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(operand, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        CityGrowthObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
