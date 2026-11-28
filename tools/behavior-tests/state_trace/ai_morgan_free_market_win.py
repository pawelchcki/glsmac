"""Observe original Morgan policy selection, expense and owner upkeep."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_turn_order_win as debug


OWNER = 4
HUMAN_MASK = 0x009A64E8
OWNED_TECH = 0x009A6670 + 45
FACTION_STRIDE = 0x20CC
FACTION_STATE = 0x0096CC00 + OWNER * FACTION_STRIDE
CALLS = {
    1: ('policy-selection', 'Dr0', 0x005B4790, 0x00527309),
    2: ('policy-upkeep', 'Dr1', 0x005B44D0, 0x005272A9),
    4: ('policy-ratings', 'Dr2', 0x005B4600, 0x005B5548),
}
DEBIT_WRITE = 0x005B55DB
DEBIT_RETURN = 0x005B55E1
LEDGER_WRITE = 0x005B55EB
LEDGER_RETURN = 0x005B55F1
EXECUTE_CALLS = 0x15
EXECUTE_ALL = 0x55


class PolicyObserver(debug.Observer):
    def sample(self):
        turn, owner = self.word(debug.CURRENT_TURN), self.word(debug.ACTIVE_FACTION)
        if (turn, owner) not in ((7, OWNER), (8, OWNER)):
            raise RuntimeError('Original Morgan policy event escaped its verified owner turn')
        fields = struct.unpack('<33i', self.read(FACTION_STATE, 132))
        availability = bool(self.read(OWNED_TECH, 1)[0] & (1 << OWNER))
        return dict(turn=turn, owner=owner, prerequisite_owned=availability, energy=fields[0],
                    pending_models=list(fields[2:6]), models=list(fields[6:10]), upheaval_cost_paid=fields[10],
                    pending_ratings=list(fields[11:22]), ratings=list(fields[22:33]))

    def arm(self, owner):
        if (owner != OWNER or self.word(debug.CURRENT_TURN) != 7 or self.read(0x00400000, 2) != b'MZ'
                or self.read(HUMAN_MASK, 1) != b'\x02'):
            raise RuntimeError('Original Morgan policy observer armed outside its declared game')
        for _, _, entry, returned in CALLS.values():
            call = self.read(returned - 5, 5)
            if call[0] != 0xE8 or returned + struct.unpack_from('<i', call, 1)[0] != entry:
                raise RuntimeError('Original Morgan policy routine no longer matches its verified caller')
        stores = {DEBIT_WRITE: b'\x89\x87' + struct.pack('<I', 0x0096CC00),
                  LEDGER_WRITE: b'\x89\x87' + struct.pack('<I', 0x0096CC28)}
        if any(self.read(address, len(code)) != code for address, code in stores.items()):
            raise RuntimeError('Original Morgan policy debit or ledger store missed its bound faction field')
        self.frames = {}
        self.before_debit = None
        self.paid = False
        hooks = tuple(CALLS[index][2] for index in (1, 2, 4)) + (0, 0, EXECUTE_CALLS)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != EXECUTE_CALLS:
                raise RuntimeError('Original Morgan policy watches failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def call_edge(self, ctx, hit):
        name, register, entry, returned = CALLS[hit]
        if ctx.Eip == entry:
            caller, owner = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            if owner != OWNER or caller != returned:
                return
            if hit in self.frames or (hit == 4 and 1 not in self.frames):
                raise RuntimeError('Original Morgan policy callback escaped the verified selection scope')
            if hit == 1:
                arguments = struct.unpack('<6i', self.read(ctx.Esp + 4, 24))
                if arguments != (OWNER, -1, -1, -1, -1, 0):
                    raise RuntimeError('Original Morgan policy received unexpected native evaluation arguments')
                ctx.Dr3, ctx.Dr7 = DEBIT_WRITE, EXECUTE_ALL
            self.frames[hit] = ctx.Esp + 4
            self.emit(f'{name}-entry', **self.sample())
            setattr(ctx, register, returned)
        elif ctx.Eip == returned and self.frames.pop(hit, None) == ctx.Esp:
            self.emit(f'{name}-return', **self.sample())
            setattr(ctx, register, entry)
            if hit == 1:
                if self.before_debit is not None:
                    raise RuntimeError('Original Morgan returned before closing its observed debit')
                ctx.Dr3, ctx.Dr7 = 0, EXECUTE_CALLS
        else:
            raise RuntimeError('Original Morgan policy routine missed its paired return edge')

    def payment(self, ctx):
        state = self.sample()
        if (set(self.frames) != {1} or ctx.Edi != OWNER * FACTION_STRIDE or state['turn'] != 7
                or not state['prerequisite_owned'] or self.paid):
            raise RuntimeError('Original Morgan policy expense did not target its verified owner or quote')
        credits, ledger = state['energy'], state['upheaval_cost_paid']
        cost = ctx.Ecx if ctx.Eip != LEDGER_RETURN else self.before_debit[2] if self.before_debit else 0
        if cost != 24:
            raise RuntimeError('Original Morgan policy expense lost its observed quote')
        if ctx.Eip == DEBIT_WRITE:
            if self.before_debit is not None or credits - cost != ctx.Eax:
                raise RuntimeError('Original policy debit did not store the expected balance')
            self.before_debit = credits, ledger, cost
            ctx.Dr3 = DEBIT_RETURN
            kind = 'expense-before'
        elif ctx.Eip == DEBIT_RETURN:
            if self.before_debit != (credits + cost, ledger, cost) or credits != ctx.Eax:
                raise RuntimeError('Original policy debit did not change the observed treasury')
            ctx.Dr3 = LEDGER_RETURN
            kind = 'expense-debit'
        elif ctx.Eip == LEDGER_RETURN:
            if self.before_debit != (credits + cost, ledger - cost, cost) or ledger != ctx.Eax:
                raise RuntimeError('Original policy payment did not match the upkeep ledger')
            self.before_debit = None
            self.paid = True
            kind = 'expense-ledger'
            ctx.Dr3, ctx.Dr7 = 0, EXECUTE_CALLS
        else:
            raise RuntimeError('Original Morgan policy expense hit an unknown instruction edge')
        self.emit(kind, cost=cost, **state)

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 8:
            self.payment(ctx)
        elif hit in CALLS:
            self.call_edge(ctx, hit)
        else:
            raise RuntimeError('Unexpected original Morgan policy watch event')
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if self.frames or self.before_debit is not None or not self.paid:
            raise RuntimeError('Original Morgan policy capture missed a completed scoped payment')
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
        PolicyObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
