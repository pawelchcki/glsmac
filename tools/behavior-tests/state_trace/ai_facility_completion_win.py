"""Observe one original University Recycling Tanks mineral debit and installation."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_facility_production_win as facility


debug = facility.debug
production = facility.production
TURN = 13
PROJECT = -3
BIT = 1 << 3
STAGED_MINERALS = 35
COST_CHECK = 0x004F1D42
MINERAL_STORE = 0x004F1FAA
MINERAL_STORED = MINERAL_STORE + 3
FACILITY_STORE = 0x004F21C0
FACILITY_STORED = FACILITY_STORE + 2


class CompletionObserver(facility.FacilityObserver):
    def city(self, *, require_current=False):
        state = super().city(require_current=require_current)
        if state['turn'] != TURN:
            raise RuntimeError('Original facility completion escaped its one armed turn')
        income = struct.unpack('<iii', self.read(self.address + 176, 12))
        state.update(zip(('nutrient_intake', 'mineral_intake', 'energy_intake'), income, strict=True))
        return state

    def arm(self, slot):
        self.address = production.BASE_TABLE + facility.TARGET_SLOT * production.BASE_STRIDE
        if (slot != facility.TARGET_SLOT or self.word(debug.CURRENT_TURN) != TURN
                or self.read(0x00400000, 2) != b'MZ' or self.read(production.HUMAN_MASK, 1) != b'\x02'
                or self.word(production.BASE_COUNT) != 7
                or struct.unpack('<hhB', self.read(self.address, 5)) != (12, 8, facility.UNIVERSITY)
                or self.word(self.address + 80) != PROJECT or self.word(self.address + 64) != STAGED_MINERALS
                or self.read(self.address + facility.FACILITY_BYTE_OFFSET, 1) != b'\x02'):
            raise RuntimeError('Original facility completion observer armed outside the declared fixture')
        for _, entry, return_address in facility.CALLS.values():
            self.check_call(return_address, entry)
        signatures = {production.SELECTION_RETURN: b'\x50\x57', COST_CHECK: b'\x39\x7a\x40',
                      MINERAL_STORE: b'\x89\x72\x40', FACILITY_STORE: b'\x08\x10'}
        if any(self.read(address, len(code)) != code for address, code in signatures.items()):
            raise RuntimeError('Original facility completion native operands changed')
        self.frames = {}
        self.pending = None
        self.cost = None
        self.debited = False
        self.installed = False
        hooks = (production.PRODUCTION_ENTRY, production.SELECTION_ENTRY, production.COMMIT_ENTRY,
                 self.address + facility.FACILITY_BYTE_OFFSET, 0, facility.WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original facility completion watches failed register readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def start_call(self, hit, ctx, name, return_address):
        super().start_call(hit, ctx, name, return_address)
        if name == 'production' and hit in self.frames:
            if self.frames.keys() != {1} or self.cost is not None:
                raise RuntimeError('Original facility completion entered a second production call')
            ctx.Dr1 = COST_CHECK

    def facility_progress(self, ctx):
        state = self.city(require_current=True)
        if 1 not in self.frames or state['project_id'] != PROJECT or ctx.Edx != self.address:
            raise RuntimeError('Original facility cost operands escaped the tracked production call')
        if ctx.Eip == COST_CHECK:
            cost = c.c_int32(ctx.Edi).value
            if self.cost is not None or not 0 < cost <= state['minerals'] or state['facility_bits_0_7'] & BIT:
                raise RuntimeError('Original facility completion had an unexpected cost check')
            self.cost = (cost, state['minerals'], state['facility_bits_0_7'])
            self.emit('facility-cost-check', required_minerals=cost, **state)
            ctx.Dr1 = MINERAL_STORED
        elif ctx.Eip == MINERAL_STORED:
            if self.cost is None or self.debited or self.cost[1] - self.cost[0] != state['minerals']:
                raise RuntimeError('Original facility debit did not use the checked mineral cost')
            if state['minerals'] != ctx.Esi or state['facility_bits_0_7'] != self.cost[2]:
                raise RuntimeError('Original facility debit changed another watched field')
            self.debited = True
            self.emit('facility-mineral-debit', **state)
            ctx.Dr1 = production.SELECTION_ENTRY
        else:
            raise RuntimeError('Unexpected original facility completion progress edge')

    def facility_write(self, ctx):
        state = self.city(require_current=True)
        if (ctx.Eip != FACILITY_STORED or ctx.Eax != self.address + facility.FACILITY_BYTE_OFFSET
                or ctx.Edx & 0xFF != BIT or 1 not in self.frames or not self.debited or self.installed
                or state['project_id'] != PROJECT or state['minerals'] != self.cost[1] - self.cost[0]
                or state['facility_bits_0_7'] != self.cost[2] | BIT):
            raise RuntimeError('Original facility write did not install Recycling Tanks in the tracked city')
        self.installed = True
        self.emit('facility-install', mask=BIT, **state)

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 8:
            self.facility_write(ctx)
        elif hit == 2 and ctx.Eip in (COST_CHECK, MINERAL_STORED):
            self.facility_progress(ctx)
        else:
            return super().observe_hit()
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if not self.installed:
            raise RuntimeError('Original facility completion capture ended without the verified bit write')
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
        CompletionObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
