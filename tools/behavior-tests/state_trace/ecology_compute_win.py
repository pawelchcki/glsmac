"""Observe the signed original city damage values during mineral upkeep."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as debug
import ecology_bloom_win as bloom


MINERALS = 0x004E9CB0
AFTER_MINERAL_STORE = 0x004E9F91
MINERAL_EDGES = {
    0x004F7A2A: 'upkeep-initial',
    0x004EC3E0: 'base-recompute',
    0x004F7A9E: 'upkeep-later',
    0x004F62E7: 'worker-recalculation',
}
TECH_RANKING, TRANSCENDENT_THOUGHTS = 0x0096CD3C, 0x0096CD48
WATCHES = 0x55


class ComputeObserver(debug.Observer):
    def __init__(self, output):
        super().__init__(output)
        self.minerals = None
        self.ecology = None
        self.complete = False

    def verify_call(self, returned, target):
        call = self.read(returned - 5, 5)
        if call[0] != 0xE8 or returned + struct.unpack_from('<i', call, 1)[0] != target:
            raise RuntimeError('Original ecology compute call target changed')

    def arm(self, slot):
        if (slot != 0 or self.word(debug.CURRENT_TURN) != 1 or self.word(bloom.BASE_COUNT) != 7
                or struct.unpack('<hhBxB', self.read(bloom.BASE_TABLE, 7)) != (19, 67, 1, 6)):
            raise RuntimeError('Original ecology computation observer missed the prepared Gaian city')
        for edge in MINERAL_EDGES:
            self.verify_call(edge, MINERALS)
        self.verify_call(bloom.ECOLOGY_RETURN, bloom.ECOLOGY_ENTRY)
        if self.read(AFTER_MINERAL_STORE - 3, 3) != b'\x89\x71\x48':
            raise RuntimeError('Original mineral-damage write differs')
        hooks = (MINERALS, bloom.ECOLOGY_ENTRY, bloom.ECOLOGY_RETURN, AFTER_MINERAL_STORE, 0, WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            installed = self.registers(self.context())
            if installed[:4] != hooks[:4] or installed[5] != WATCHES:
                raise RuntimeError('Original ecology compute hardware watches failed readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def city_in_scope(self):
        return (self.word(bloom.CURRENT_BASE_SLOT) == 0 and self.word(bloom.CURRENT_BASE) == bloom.BASE_TABLE
                and self.word(debug.CURRENT_TURN) == 2 and self.word(debug.ACTIVE_FACTION) == 1)

    def sample(self, kind, **extra):
        if not self.city_in_scope():
            raise RuntimeError('Original ecology compute event escaped the Gaian city and turn')
        row = self.read(bloom.BASE_TABLE, 308)
        x, y, owner = struct.unpack_from('<hhB', row)
        if (x, y, owner) != (19, 67, 1):
            raise RuntimeError('Original ecology compute event lost its city')
        installed = [i for i in range(70) if row[140 + i // 8] & (1 << (i % 8))]
        self.emit(kind, turn=2, owner=owner, tile=[x, y], population=row[6], facilities=installed,
                  worked_mask=struct.unpack_from('<I', row, 120)[0],
                  damage=struct.unpack_from('<i', row, bloom.DAMAGE_OFFSET)[0],
                  mineral_intake=struct.unpack_from('<i', row, 180)[0],
                  adjusted_mineral_intake=struct.unpack_from('<i', row, 196)[0],
                  mineral_surplus=struct.unpack_from('<i', row, 212)[0],
                  tech_ranking=self.word(TECH_RANKING + bloom.FACTION_STRIDE),
                  transcendent_thoughts=self.word(TRANSCENDENT_THOUGHTS + bloom.FACTION_STRIDE),
                  clean_minerals_modifier=self.word(bloom.CLEAN_MINERALS + bloom.FACTION_STRIDE),
                  ecology_accumulator=self.word(bloom.ECOLOGY_ACCUMULATOR + bloom.FACTION_STRIDE), **extra)

    def mineral_edge(self, ctx):
        if ctx.Eip == MINERALS:
            if not self.city_in_scope():
                return
            caller = self.word(ctx.Esp)
            source = MINERAL_EDGES.get(caller)
            if self.minerals is not None or source is None:
                raise RuntimeError('Original MY2102 mineral computation entered from an unverified caller')
            self.minerals = (caller, ctx.Esp + 4)
            self.sample('minerals-entry', source=source)
            ctx.Dr0 = caller
        else:
            if self.minerals != (ctx.Eip, ctx.Esp):
                raise RuntimeError('Original mineral computation did not return to its entry stack')
            self.sample('minerals-return', source=MINERAL_EDGES[ctx.Eip])
            self.minerals = None
            ctx.Dr0 = MINERALS

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 1:
            self.mineral_edge(ctx)
        elif hit == 8 and self.minerals is not None:
            if ctx.Eip != AFTER_MINERAL_STORE or ctx.Ecx != bloom.BASE_TABLE:
                raise RuntimeError('Original mineral-damage write missed the active Gaian base')
            self.sample('mineral-damage-write', source=MINERAL_EDGES[self.minerals[0]])
        elif hit == 2 and self.city_in_scope():
            if self.word(ctx.Esp) != bloom.ECOLOGY_RETURN or self.minerals is not None or self.ecology is not None:
                raise RuntimeError('Original ecology response did not follow an intact mineral frame')
            self.ecology = ctx.Esp + 4
            self.sample('ecology-entry')
        elif hit == 4 and self.ecology is not None:
            if (ctx.Eip, ctx.Esp) != (bloom.ECOLOGY_RETURN, self.ecology):
                raise RuntimeError('Original ecology response did not return to its entry stack')
            self.sample('ecology-return')
            self.ecology = None
            self.complete = True
            ctx.Dr7 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))

    def restore(self):
        if not self.complete or self.minerals is not None or self.ecology is not None:
            raise RuntimeError('Original ecology compute observation ended inside the watched upkeep')
        super().restore()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        ComputeObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
