"""Observe original University base production, project selection, and queue changes."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

# The embeddable Windows Python leaves the script's directory out of its path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_base_decisions_win as production


debug = production.debug
FACILITY_BYTE_OFFSET = 140
FACTION_ENERGY = 0x0096CC00
FACTION_STRIDE = 0x20CC
UNIVERSITY = 3
TARGET_SLOT = 2
FIRST_TURN = 12
LAST_TURN = 16

# Three instruction execution traps and one one-byte write trap.
WATCHES = 0x10000055
CALLS = {
    1: ('production', production.PRODUCTION_ENTRY, production.PRODUCTION_RETURN),
    2: ('selection', production.SELECTION_ENTRY, production.SELECTION_RETURN),
    4: ('queue-change', production.COMMIT_ENTRY, production.COMMIT_RETURN),
}
REGISTERS = {1: 'Dr0', 2: 'Dr1', 4: 'Dr2'}


class FacilityObserver(production.ProductionObserver):
    def city(self, *, require_current=False):
        state = self.base_state(TARGET_SLOT, require_current=require_current)
        if (state['owner'], state['x'], state['y']) != (UNIVERSITY, 12, 8):
            raise RuntimeError('Original facility observer lost its University Base binding')
        if not FIRST_TURN <= state['turn'] <= LAST_TURN:
            raise RuntimeError('Original facility call escaped the declared advances')
        state['facility_bits_0_7'] = self.read(self.address + FACILITY_BYTE_OFFSET, 1)[0]
        state['mineral_surplus'] = self.word(self.address + 212)
        state['energy_credits'] = self.word(FACTION_ENERGY + UNIVERSITY * FACTION_STRIDE)
        return state

    def arm(self, slot):
        self.address = production.BASE_TABLE + TARGET_SLOT * production.BASE_STRIDE
        if (slot != TARGET_SLOT or self.word(debug.CURRENT_TURN) != FIRST_TURN
                or self.read(0x00400000, 2) != b'MZ' or self.read(production.HUMAN_MASK, 1) != b'\x02'
                or self.word(production.BASE_COUNT) != 7
                or struct.unpack('<hhB', self.read(self.address, 5)) != (12, 8, UNIVERSITY)):
            raise RuntimeError('Original facility observer armed outside the declared fixture')
        for _, entry, return_address in CALLS.values():
            self.check_call(return_address, entry)
        if self.read(production.SELECTION_RETURN, 2) != b'\x50\x57':
            raise RuntimeError('Original facility selector return is not forwarded to the queue change')
        self.frames = {}
        self.pending = None
        hooks = (production.PRODUCTION_ENTRY, production.SELECTION_ENTRY, production.COMMIT_ENTRY,
                 self.address + FACILITY_BYTE_OFFSET, 0, WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original facility watches failed register readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def start_call(self, hit, ctx, name, return_address):
        is_production = name == 'production'
        slot = self.word(production.CURRENT_BASE_ID) if is_production else self.word(ctx.Esp + 4)
        if slot != TARGET_SLOT:
            return
        if self.word(debug.ACTIVE_FACTION) != UNIVERSITY:
            return  # Off-turn UI can read or recalculate another faction's base.
        if self.word(ctx.Esp) != return_address:
            raise RuntimeError('Original facility call reached an unverified caller')
        state = self.city(require_current=is_production)
        extra = {}
        if name == 'queue-change':
            selected = self.word(ctx.Esp + 8)
            if self.pending != (ctx.Esp + 4, selected, state['project_id']):
                raise RuntimeError('Original facility queue change did not receive the paired selection')
            extra['selected'] = selected
        elif self.pending is not None:
            raise RuntimeError('Original facility selection was waiting for a queue change')
        self.frames[hit] = ctx.Esp + 4
        self.emit(f'{name}-entry', **state, **extra)
        setattr(ctx, REGISTERS[hit], return_address)

    def finish_call(self, hit, ctx, name, entry, return_address):
        if ctx.Eip != return_address or self.frames.pop(hit, None) != ctx.Esp:
            raise RuntimeError('Original facility return missed its saved instruction or stack edge')
        state = self.city(require_current=name == 'production')
        extra = {}
        if name == 'selection':
            selected = c.c_int32(ctx.Eax).value
            self.pending = (ctx.Esp - 8, selected, state['project_id'])
            extra['selected'] = selected
        elif name == 'queue-change':
            if self.pending is None or self.pending[:2] != (ctx.Esp, state['project_id']):
                raise RuntimeError('Original facility queue differs from the selected project')
            self.pending = None
        else:
            extra['result'] = c.c_int32(ctx.Eax).value
        self.emit(f'{name}-return', **state, **extra)
        setattr(ctx, REGISTERS[hit], entry)

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 8:
            raise RuntimeError('Original University low facility byte was written in the declared interval')
        if hit not in CALLS:
            raise RuntimeError('Original facility observer received an unexpected hardware event')
        name, entry, return_address = CALLS[hit]
        if ctx.Eip == entry and hit not in self.frames:
            self.start_call(hit, ctx, name, return_address)
        else:
            self.finish_call(hit, ctx, name, entry, return_address)
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if self.frames or self.pending is not None:
            raise RuntimeError('Original facility observer ended inside a paired call')
        debug.Observer.restore(self)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        FacilityObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
