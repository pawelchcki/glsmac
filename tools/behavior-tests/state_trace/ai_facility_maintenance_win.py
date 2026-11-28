"""Observe original rival facility cost, treasury writes and the paid ledger."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_base_decisions_win as production


debug = production.debug
MAINTENANCE = 0x004F65F0
MAINTENANCE_RETURN = 0x004F7CF7
COST = 0x004F6510
BUDGET_RETURN = 0x00526C5D
COST_RETURN = 0x004F666A
DEBIT_WRITE = 0x004F66E8
DEBIT_RETURN = 0x004F66EE
LEDGER_WRITE = 0x004F66F8
LEDGER_RETURN = 0x004F66FE
FACILITY_BYTES = 140
ENERGY = 0x0096CC00
MAINTENANCE_LEDGER = 0x0096CCE0
FACTION_STRIDE = 0x20CC
EXECUTE = 0x55
SITES = {2: (1, 1, 3), 3: (2, 12, 8)}


class MaintenanceObserver(production.ProductionObserver):
    def sample(self, owner):
        slot, x, y = SITES[owner]
        state = self.base_state(slot, require_current=True)
        if (state['owner'], state['x'], state['y']) != (owner, x, y):
            raise RuntimeError('Original maintenance read outside its verified city and active owner')
        treasury = owner * FACTION_STRIDE
        location = production.BASE_TABLE + slot * production.BASE_STRIDE + FACILITY_BYTES
        bits = int.from_bytes(self.read(location, 2), 'little')
        state.pop('project_id')
        state.pop('minerals')
        return dict(state, slot=slot, facility_bits=bits, credits=self.word(ENERGY + treasury),
                    ledger=self.word(MAINTENANCE_LEDGER + treasury))

    def arm(self, key):
        if (key not in (0, 6) or self.word(debug.CURRENT_TURN) != 1 or self.read(0x00400000, 2) != b'MZ'
                or self.word(production.BASE_COUNT) != 7 or self.read(production.HUMAN_MASK, 1) != b'\x02'):
            raise RuntimeError('Original maintenance observer armed outside the declared opening')
        location = production.BASE_TABLE + production.BASE_STRIDE + FACILITY_BYTES
        if self.read(location, 2) != (b'\x52\x00' if key == 6 else b'\x12\x00'):
            raise RuntimeError('Original maintenance observer did not read back its declared installation mode')
        for returned, target in ((MAINTENANCE_RETURN, MAINTENANCE), (BUDGET_RETURN, COST), (COST_RETURN, COST)):
            self.check_call(returned, target)
        stores = {DEBIT_WRITE: b'\x89\x8f' + struct.pack('<I', ENERGY),
                  LEDGER_WRITE: b'\x89\x97' + struct.pack('<I', MAINTENANCE_LEDGER)}
        if any(self.read(address, len(signature)) != signature for address, signature in stores.items()):
            raise RuntimeError('Original maintenance write escaped the verified treasury or ledger field')
        self.maintenance = None
        self.quote = None
        self.charge = None
        self.debited = False
        hooks = (MAINTENANCE, COST, DEBIT_RETURN, LEDGER_RETURN, 0, EXECUTE)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != EXECUTE:
                raise RuntimeError('Original maintenance watchpoints failed register readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def maintenance_edge(self, ctx, owner):
        if ctx.Eip == MAINTENANCE:
            if owner not in SITES:
                return
            if self.maintenance is not None or self.word(ctx.Esp) != MAINTENANCE_RETURN:
                raise RuntimeError('Original maintenance entered outside its verified base-upkeep call')
            self.maintenance = (owner, ctx.Esp + 4)
            self.emit('maintenance-entry', **self.sample(owner))
            ctx.Dr0 = MAINTENANCE_RETURN
        elif ctx.Eip == MAINTENANCE_RETURN and self.maintenance == (owner, ctx.Esp):
            if self.quote is not None or self.charge is not None:
                raise RuntimeError('Original maintenance ended before closing a facility charge')
            self.emit('maintenance-return', **self.sample(owner))
            self.maintenance = None
            ctx.Dr0 = MAINTENANCE
        else:
            raise RuntimeError('Original maintenance missed its owner or paired return')

    def cost_edge(self, ctx, owner, turn):
        if ctx.Eip == COST:
            returned, facility, argument_owner = struct.unpack('<Iii', self.read(ctx.Esp, 12))
            maintenance = self.maintenance is not None and returned == COST_RETURN
            budget = returned == BUDGET_RETURN and (owner, turn) == (2, 1)
            if not (maintenance or budget):
                return
            state = self.sample(owner)
            if (argument_owner != owner or facility not in (1, 4, 6, 8) or not state['facility_bits'] & (1 << facility)
                    or self.quote is not None or self.charge is not None):
                raise RuntimeError('Original installed facility quote missed its owned base or expected arguments')
            source = 'facility-cost' if maintenance else 'budget-cost'
            self.quote = (returned, ctx.Esp + 4, facility, state['credits'], state['ledger'], source)
            self.emit(f'{source}-entry', **state, facility=facility)
            ctx.Dr1 = returned
        elif self.quote is not None and (ctx.Eip, ctx.Esp) == self.quote[:2]:
            _, _, facility, credits, ledger, source = self.quote
            state = self.sample(owner)
            cost = c.c_int32(ctx.Eax).value
            if (state['credits'], state['ledger']) != (credits, ledger) or cost not in (0, 1):
                raise RuntimeError('Original facility quote unexpectedly changed its treasury or ledger')
            self.emit(f'{source}-return', **state, facility=facility, cost=cost)
            self.quote = None
            if source == 'facility-cost':
                self.charge = (facility, cost, credits, ledger)
            ctx.Dr1 = COST
        else:
            raise RuntimeError('Original facility quote missed its paired return')

    def state_write(self, ctx, hit, owner):
        if self.maintenance is None:
            return
        if self.charge is None or ctx.Edi != owner * FACTION_STRIDE:
            raise RuntimeError('Original maintenance write escaped its facility charge or treasury owner')
        facility, cost, credits, ledger = self.charge
        state = self.sample(owner)
        if ctx.Esi != facility or state['credits'] != credits - cost:
            raise RuntimeError('Original facility debit disagreed with the owned native charge')
        if hit == 4 and ctx.Eip == DEBIT_RETURN and not self.debited:
            if state['ledger'] != ledger or c.c_int32(ctx.Eax).value != cost or c.c_int32(ctx.Ecx).value != state['credits']:
                raise RuntimeError('Original facility treasury store did not match its checked debit')
            self.debited = True
            self.emit('facility-debit', **state, facility=facility, cost=cost)
        elif hit == 8 and ctx.Eip == LEDGER_RETURN and self.debited:
            if state['ledger'] != ledger + cost or ctx.Edx != state['ledger']:
                raise RuntimeError('Original facility ledger store did not match its paid debit')
            self.emit('facility-ledger', **state, facility=facility, cost=cost)
            self.debited = False
            self.charge = None
        else:
            raise RuntimeError('Original facility treasury and ledger stores were out of order')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        owner, turn = (self.word(address) for address in (debug.ACTIVE_FACTION, debug.CURRENT_TURN))
        if hit == 1:
            self.maintenance_edge(ctx, owner)
        elif hit == 2:
            self.cost_edge(ctx, owner, turn)
        elif hit in (4, 8):
            self.state_write(ctx, hit, owner)
        else:
            raise RuntimeError('Unexpected original facility maintenance watch event')
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if self.maintenance is not None or self.quote is not None or self.charge is not None or self.debited:
            raise RuntimeError('Original facility maintenance stopped inside a scoped charge')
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
        MaintenanceObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
