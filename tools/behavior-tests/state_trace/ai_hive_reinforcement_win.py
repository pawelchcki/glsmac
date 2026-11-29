"""Observe original Hive capital Scout production and same-round AI dispatch."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_base_decisions_win as production
import ai_pirate_naval_win as allocation
import ai_rival_movement_win as movement


debug = production.debug
NATIVE_TURN, HIVE, CITY, SCOUT = 4, 2, (1, 3), 2
ORIGINAL_SLOT, NEW_SLOT = 1, 7


class ReinforcementObserver(production.ProductionObserver):
    def __init__(self, output):
        super().__init__(output)
        self.production_call = None
        self.decision = None
        self.create_frame = None
        self.created = False
        self.dispatched = False
        self.vehicle_frame = None
        self.actions = []

    def base(self, current=False):
        state = self.base_state(1, require_current=current)
        if (state['turn'], state['owner'], state['x'], state['y']) != (NATIVE_TURN, HIVE, *CITY):
            raise RuntimeError('Original Hive reinforcement escaped its known active capital')
        return state

    def vehicle(self, slot):
        count = self.word(movement.UNIT_COUNT)
        if slot not in (ORIGINAL_SLOT, NEW_SLOT) or not 0 <= slot < count <= NEW_SLOT + 1:
            raise RuntimeError('Original Hive reinforcement trace escaped its bounded vehicle table')
        address = debug.UNIT_TABLE + debug.UNIT_STRIDE * slot
        row = self.read(address, debug.UNIT_STRIDE)
        design, = struct.unpack_from('<h', row, 10)
        if (row[debug.UNIT_OWNER_OFFSET], design) != (HIVE, SCOUT):
            raise RuntimeError('Original Hive reinforcement does not match the tracked Scout identity')
        return {'slot': slot, 'prototype_id': design, 'tile': list(struct.unpack_from('<hh', row)),
                'order': row[17], 'spent': row[40], 'damage': row[16], 'home': struct.unpack_from('<h', row, 46)[0]}

    def arm(self, request):
        if ((request, self.word(debug.CURRENT_TURN), self.word(production.BASE_COUNT), self.word(movement.UNIT_COUNT))
                != (0, NATIVE_TURN, 7, 7) or self.read(production.HUMAN_MASK, 1) != b'\x02'):
            raise RuntimeError('Original Hive reinforcement observer armed outside the fourth ordinary round')
        resident = self.vehicle(ORIGINAL_SLOT)
        if (resident['tile'], resident['order']) != (list(CITY), 2):
            raise RuntimeError('Original Hive reinforcement requires the already observed capital guard')
        for returned, entry in ((production.PRODUCTION_RETURN, production.PRODUCTION_ENTRY),
                                (allocation.CREATE_RETURN, allocation.CREATE),
                                (movement.ENEMY_VEHICLE_RETURN, movement.ENEMY_VEHICLE)):
            self.check_call(returned, entry)
        hooks = (production.PRODUCTION_ENTRY, production.PRODUCTION_RETURN, allocation.CREATE, debug.ENEMY_TURN, 0, 0x55)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original Hive reinforcement watches failed exact register readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def allocate(self, ctx):
        count = self.word(movement.UNIT_COUNT)
        if ctx.Eip == allocation.CREATE:
            caller, design, owner, x, y = struct.unpack('<Iiiii', self.read(ctx.Esp, 20))
            if (caller, design, owner, x, y, count) != (allocation.CREATE_RETURN, SCOUT, HIVE, *CITY, NEW_SLOT):
                raise RuntimeError('Original Hive reinforcement allocation escaped its declared caller, type or city')
            if not self.production_call or self.create_frame is not None:
                raise RuntimeError('Original Hive reinforcement allocation is outside the paired production call')
            self.create_frame = ctx.Esp + 4
            self.emit('vehicle-create-entry', units=count, **self.base(current=True))
            ctx.Dr2 = allocation.CREATE_RETURN
            return
        if (ctx.Eip, ctx.Esp, ctx.Eax, count) != (allocation.CREATE_RETURN, self.create_frame, NEW_SLOT, NEW_SLOT + 1):
            raise RuntimeError('Original Hive reinforcement failed to append the paired new Scout record')
        self.create_frame = None
        self.created = True
        self.emit('vehicle-create-return', units=count, vehicle=self.vehicle(NEW_SLOT), **self.base(current=True))
        ctx.Dr2 = 0
        ctx.Dr7 &= ~0x10

    def vehicle_edge(self, ctx):
        if ctx.Eip == movement.ENEMY_VEHICLE:
            caller, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            if slot not in (ORIGINAL_SLOT, NEW_SLOT) or caller != movement.ENEMY_VEHICLE_RETURN or not self.dispatched:
                raise RuntimeError('Original Hive reinforcement could not bind its two Scout actions')
            self.vehicle_frame = (ctx.Esp + 4, slot)
            self.emit('scout-action-entry', turn=NATIVE_TURN, owner=HIVE, **self.vehicle(slot))
            ctx.Dr0 = movement.ENEMY_VEHICLE_RETURN
        else:
            stack, slot = self.vehicle_frame
            if (ctx.Eip, ctx.Esp) != (movement.ENEMY_VEHICLE_RETURN, stack):
                raise RuntimeError('Original Hive reinforcement Scout action lost its matching return')
            self.emit('scout-action-return', turn=NATIVE_TURN, owner=HIVE, **self.vehicle(slot))
            self.vehicle_frame = None
            self.actions.append(slot)
            ctx.Dr0 = movement.ENEMY_VEHICLE

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if (self.word(debug.CURRENT_TURN), self.word(debug.ACTIVE_FACTION)) == (NATIVE_TURN, HIVE):
            if hit == 1:
                if ctx.Eip == production.PRODUCTION_ENTRY:
                    self.production_entry(ctx)
                else:
                    self.vehicle_edge(ctx)
            elif hit == 2:
                if not self.created or self.create_frame is not None:
                    raise RuntimeError('Original Hive production returned ahead of its verified reinforcement allocation')
                self.production_return(ctx)
                ctx.Dr0, ctx.Dr1 = movement.ENEMY_VEHICLE, 0
                ctx.Dr7 &= ~0x4
            elif hit == 4:
                self.allocate(ctx)
            elif hit == 8:
                if self.dispatched or not self.created or self.word(ctx.Esp + 4) != HIVE:
                    raise RuntimeError('Original Hive reinforcement did not reach its verified faction dispatch')
                self.dispatched = True
                self.emit('hive-dispatch-entry', **self.base(), scouts=[self.vehicle(slot) for slot in (ORIGINAL_SLOT, NEW_SLOT)])
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))

    def restore(self):
        if self.create_frame is not None or self.vehicle_frame is not None or not self.dispatched or NEW_SLOT not in self.actions:
            raise RuntimeError('Original Hive reinforcement did not reach its complete born-Scout action')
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
        ReinforcementObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
