"""Observe original base hurry expenditures and the following collection stores."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_turn_order_win as debug


HURRY = 0x004F3FE0
HURRY_RETURN = 0x004F7A39
MINERAL_STORE = 0x004F46FF
DEBIT_STORE = 0x004F4745
COLLECTION_STORE = 0x004F7BE7
BASE_POINTER = 0x0090EA30
BASE_INDEX = 0x00689370
BASE_TABLE = 0x0097D040
BASE_COUNT = 0x009A64CC
BASE_STRIDE = 308
FACTION_ENERGY = 0x0096CC00
FACTION_STRIDE = 0x20CC
HUMAN_MASK = 0x009A64E8
STORES = {
    2: (MINERAL_STORE, b'\x89\x41\x40', 'hurry-minerals', 'minerals', 'Dr1'),
    4: (DEBIT_STORE, b'\x01\x04\x8d' + struct.pack('<I', FACTION_ENERGY), 'hurry-debit', 'credits', 'Dr2'),
    8: (COLLECTION_STORE, b'\x89\x87' + struct.pack('<I', FACTION_ENERGY), 'base-collection', 'credits', 'Dr3'),
}


class HurryObserver(debug.Observer):
    def arm(self, slot):
        if (slot != 0 or self.word(debug.CURRENT_TURN) != 2 or self.read(0x00400000, 2) != b'MZ'
                or self.read(HUMAN_MASK, 1) != b'\x02' or self.word(BASE_COUNT) != 7):
            raise RuntimeError('Original hurry trace armed outside the declared second round')
        call = self.read(HURRY_RETURN - 5, 5)
        if call[0] != 0xE8 or HURRY_RETURN + struct.unpack_from('<i', call, 1)[0] != HURRY:
            raise RuntimeError('Original upkeep call does not target base_hurry')
        for address, instruction, _, _, _ in STORES.values():
            if self.read(address, len(instruction)) != instruction:
                raise RuntimeError('Original hurry or collection write did not match its intended store')
        hooks = (HURRY, MINERAL_STORE, DEBIT_STORE, COLLECTION_STORE, 0, 0x55)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original hurry watchpoints failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.call = None
        self.pending = None
        # The inherited event loop uses this field as its armed flag.
        self.unit_position = True
        self.emit('ready')

    def base(self):
        slot = self.word(BASE_INDEX)
        pointer = self.word(BASE_POINTER)
        if not 0 <= slot < self.word(BASE_COUNT) <= 512 or pointer != BASE_TABLE + slot * BASE_STRIDE:
            raise RuntimeError('Original hurry base ID and table pointer disagreed')
        x, y, owner = struct.unpack('<hhB', self.read(pointer, 5))
        turn = self.word(debug.CURRENT_TURN)
        if (not 1 <= owner <= 7 or turn != (3 if owner == 1 else 2)
                or owner != self.word(debug.ACTIVE_FACTION) or not 0 <= x < 40 or not 0 <= y < 80 or (x + y) % 2):
            raise RuntimeError('Original hurry event did not belong to the declared active city')
        return dict(turn=turn, owner=owner, x=x, y=y, project=self.word(pointer + 80), minerals=self.word(pointer + 64),
                    credits=self.word(FACTION_ENERGY + owner * FACTION_STRIDE)), pointer

    def hurry_edge(self, ctx, state):
        if ctx.Eip == HURRY:
            if self.call is not None or self.pending is not None or self.word(ctx.Esp) != HURRY_RETURN:
                raise RuntimeError('Unexpected original hurry caller or call nesting')
            self.call = (ctx.Esp, state['owner'], state['x'], state['y'], state['project'])
            self.emit('hurry-entry', **state)
            ctx.Dr0 = HURRY_RETURN
        elif ctx.Eip == HURRY_RETURN:
            self.check_hurry_call(ctx, state, returned=True)
            if self.pending is not None:
                raise RuntimeError('Original hurry returned with an unfinished store observation')
            self.emit('hurry-return', **state)
            self.call = None
            ctx.Dr0 = HURRY
        else:
            raise RuntimeError('Unexpected original hurry execution edge')

    def check_hurry_call(self, ctx, state, *, returned=False):
        # The callee's EBP is the entry stack minus its saved frame pointer.
        stack = ctx.Esp - 4 if returned else ctx.Ebp + 4
        if self.call != (stack, state['owner'], state['x'], state['y'], state['project']):
            raise RuntimeError('Original hurry event missed its saved caller, owner or project')

    def store_operand(self, ctx, state, pointer):
        value = c.c_int32(ctx.Eax).value
        if ctx.Eip == MINERAL_STORE:
            self.check_hurry_call(ctx, state)
            if ctx.Ecx != pointer or c.c_int32(ctx.Edi).value != state['minerals'] or value < state['minerals']:
                raise RuntimeError('Original hurry mineral store missed its city or existing stock')
            return value
        stride = state['owner'] * FACTION_STRIDE
        if ctx.Eip == DEBIT_STORE:
            self.check_hurry_call(ctx, state)
            if ctx.Ecx * 4 != stride or value >= 0 or not 0 <= state['credits'] + value < state['credits']:
                raise RuntimeError('Original hurry debit did not match an affordable expenditure by its owner')
            return state['credits'] + value
        if self.call is not None or ctx.Edi != stride or value != state['credits'] + self.word(pointer + 256):
            raise RuntimeError('Original base collection did not match the city economy total and faction')
        return value

    def store_edge(self, ctx, hit, state, pointer):
        address, instruction, kind, field, register = STORES[hit]
        after_address = address + len(instruction)
        if ctx.Eip == address and self.pending is None:
            proposed = self.store_operand(ctx, state, pointer)
            self.pending = (hit, state, proposed)
            setattr(ctx, register, after_address)
        elif ctx.Eip == after_address and self.pending is not None:
            captured_hit, before, proposed = self.pending
            if captured_hit != hit or state != dict(before, **{field: proposed}):
                raise RuntimeError('Original hurry or collection write disagreed with the native post-store read')
            self.emit(kind, before=before[field], **state)
            self.pending = None
            setattr(ctx, register, address)
        else:
            raise RuntimeError('Unexpected original hurry or collection store boundary')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        state, pointer = self.base()
        if hit == 1:
            self.hurry_edge(ctx, state)
        elif hit in STORES:
            self.store_edge(ctx, hit, state, pointer)
        else:
            raise RuntimeError('Unexpected original hurry hardware event')
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if self.call is not None or self.pending is not None:
            raise RuntimeError('Original hurry observer ended inside an observed call or write')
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
        HurryObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
