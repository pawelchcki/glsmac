"""Observe original Pirates Transport Foil selection, production and naval actions."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_base_decisions_win as production
import ai_rival_movement_win as movement


debug = production.debug
PIRATES = 7
BASE = 6
BASE_TILE = (2, 76)
FIRST = 2
BUILD = 3
GUNSHIP = 22
TRANSPORT = 3
CREATE = 0x005C03D0
CREATE_RETURN = 0x004F109C
EXECUTE = 0x55
EXECUTE_AND_POSITION = EXECUTE | 0x00D00000


class NavalObserver(production.ProductionObserver):
    def unit(self, slot):
        if not 0 <= slot < self.word(movement.UNIT_COUNT) <= 2048:
            raise RuntimeError('Original naval action addressed an invalid unit')
        address = debug.UNIT_TABLE + debug.UNIT_STRIDE * slot
        raw = self.read(address, debug.UNIT_STRIDE)
        x, y = struct.unpack_from('<hh', raw)
        return dict(slot=slot, owner=raw[debug.UNIT_OWNER_OFFSET], x=x, y=y,
                    design=struct.unpack_from('<h', raw, 10)[0], order=raw[17], spent=raw[40],
                    home=struct.unpack_from('<h', raw, 46)[0])

    def city(self, *, require_current=False):
        state = self.base_state(BASE, require_current=require_current)
        if (state['owner'], state['x'], state['y']) != (PIRATES, *BASE_TILE):
            raise RuntimeError('Original naval observation lost its Pirates production base')
        return state

    def arm(self, slot):
        if (slot != 6 or self.word(debug.CURRENT_TURN) != FIRST
                or self.read(0x00400000, 2) != b'MZ' or self.read(production.HUMAN_MASK, 1) != b'\x02'
                or self.word(production.BASE_COUNT) != 8 or self.word(movement.UNIT_COUNT) != 7):
            raise RuntimeError('Original naval observer armed outside the declared opening')
        ship = self.unit(slot)
        if (ship['owner'], ship['design'], ship['x'], ship['y']) != (PIRATES, GUNSHIP, *BASE_TILE):
            raise RuntimeError('Original naval observer armed without its original Gunship')
        for return_address, entry in ((production.SELECTION_RETURN, production.SELECTION_ENTRY),
                                      (production.COMMIT_RETURN, production.COMMIT_ENTRY),
                                      (movement.ENEMY_VEHICLE_RETURN, movement.ENEMY_VEHICLE),
                                      (CREATE_RETURN, CREATE)):
            self.check_call(return_address, entry)
        if self.read(production.SELECTION_RETURN, 2) != b'\x50\x57':
            raise RuntimeError('Original naval selector return differs from its forwarded queue argument')
        for after, (_, opcode, offset) in movement.WRITES.items():
            instruction = opcode + struct.pack('<I', debug.UNIT_TABLE + offset)
            if self.read(after - len(instruction), len(instruction)) != instruction:
                raise RuntimeError('Original naval coordinate write missed its vehicle table binding')
        self.gunship_slot = slot
        self.transport_slot = None
        self.selector = None
        self.queue = None
        self.birth = None
        self.action = None
        hooks = (production.SELECTION_ENTRY, production.COMMIT_ENTRY, movement.ENEMY_VEHICLE, CREATE, 0, EXECUTE)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original naval watches failed hardware register readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def select(self, ctx, scoped):
        if ctx.Eip == production.SELECTION_ENTRY:
            if not scoped or self.word(ctx.Esp + 4) != BASE:
                return
            state = self.city()
            if self.word(ctx.Esp) != production.SELECTION_RETURN or self.selector is not None or self.queue is not None:
                raise RuntimeError('Original naval selection entered an unverified caller')
            self.selector = (ctx.Esp + 4, state['project_id'])
            self.emit('selection-entry', **state)
            ctx.Dr0 = production.SELECTION_RETURN
        elif scoped and ctx.Eip == production.SELECTION_RETURN:
            state = self.city()
            if self.selector != (ctx.Esp, state['project_id']):
                raise RuntimeError('Original naval selection lost its stack or previous project')
            selected = c.c_int32(ctx.Eax).value
            self.selector = None
            self.queue = (ctx.Esp - 8, state['project_id'], selected)
            self.emit('selection-return', selected=selected, **state)
            ctx.Dr0 = production.SELECTION_ENTRY
        else:
            raise RuntimeError('Original naval selection escaped its verified return')

    def commit(self, ctx, scoped):
        if ctx.Eip == production.COMMIT_ENTRY:
            if not scoped or self.word(ctx.Esp + 4) != BASE:
                return
            state = self.city()
            selected = self.word(ctx.Esp + 8)
            if (self.word(ctx.Esp) != production.COMMIT_RETURN
                    or self.queue != (ctx.Esp + 4, state['project_id'], selected)):
                raise RuntimeError('Original naval queue change disagreed with the paired native selection')
            self.emit('queue-entry', selected=selected, **state)
            ctx.Dr1 = production.COMMIT_RETURN
        elif scoped and ctx.Eip == production.COMMIT_RETURN:
            state = self.city()
            if self.queue is None or (ctx.Esp, state['project_id']) != (self.queue[0], self.queue[2]):
                raise RuntimeError('Original naval queue return disagreed with its selected project')
            self.emit('queue-return', **state)
            self.queue = None
            ctx.Dr1 = production.COMMIT_ENTRY
        else:
            raise RuntimeError('Original naval queue change escaped its verified return')

    def create(self, ctx, turn, active):
        if ctx.Eip == CREATE:
            caller, design, owner, x, y = struct.unpack('<Iiiii', self.read(ctx.Esp, 20))
            if owner != PIRATES or design != TRANSPORT or caller != CREATE_RETURN:
                return
            state = self.city(require_current=True)
            if (turn, active, x, y, state['project_id']) != (BUILD, PIRATES, *BASE_TILE, TRANSPORT) or self.birth is not None:
                raise RuntimeError('Original Transport Foil creation escaped its declared base production')
            count = self.word(movement.UNIT_COUNT)
            self.birth = (ctx.Esp + 4, count)
            self.emit('vehicle-create-entry', count=count, **state)
            ctx.Dr3 = CREATE_RETURN
        elif ctx.Eip == CREATE_RETURN:
            state = self.city(require_current=True)
            slot = c.c_int32(ctx.Eax).value
            if self.birth != (ctx.Esp, slot) or self.word(movement.UNIT_COUNT) != slot + 1:
                raise RuntimeError('Original Transport Foil create return did not append the native vehicle')
            ship = self.unit(slot)
            if (turn, active, ship['owner'], ship['design'], ship['x'], ship['y']) != (BUILD, PIRATES, PIRATES, TRANSPORT, *BASE_TILE):
                raise RuntimeError('Original Transport Foil appeared outside the verified production base')
            self.transport_slot = slot
            self.birth = None
            self.emit('vehicle-create-return', count=slot + 1, turn=turn, **ship)
            ctx.Dr3 = CREATE
        else:
            raise RuntimeError('Original Transport Foil birth escaped its paired call')

    def action_edge(self, ctx, turn, active):
        slot = self.gunship_slot if turn == FIRST else self.transport_slot if turn == BUILD else None
        if ctx.Eip == movement.ENEMY_VEHICLE:
            if active != PIRATES or slot is None or self.word(ctx.Esp + 4) != slot:
                return
            if (self.word(ctx.Esp) != movement.ENEMY_VEHICLE_RETURN or self.action is not None
                    or self.queue is not None or self.selector is not None):
                raise RuntimeError('Original naval action overlapped another call or left its verified caller')
            ship = self.unit(slot)
            design = GUNSHIP if turn == FIRST else TRANSPORT
            if (ship['owner'], ship['design']) != (PIRATES, design):
                raise RuntimeError('Original naval action did not bind its watched ship')
            self.action = (slot, ctx.Esp + 4)
            ctx.Dr1 = debug.UNIT_TABLE + debug.UNIT_STRIDE * slot
            ctx.Dr7 = EXECUTE_AND_POSITION
            ctx.Dr2 = movement.ENEMY_VEHICLE_RETURN
            self.emit('unit-action-entry', turn=turn, **ship)
        elif ctx.Eip == movement.ENEMY_VEHICLE_RETURN and active == PIRATES and self.action == (slot, ctx.Esp):
            self.emit('unit-action-return', turn=turn, **self.unit(slot))
            self.action = None
            ctx.Dr1, ctx.Dr2, ctx.Dr7 = production.COMMIT_ENTRY, movement.ENEMY_VEHICLE, EXECUTE
        else:
            raise RuntimeError('Original naval action return missed its saved stack')

    def position(self, ctx, turn, active):
        slot, _ = self.action
        writer = movement.WRITES.get(ctx.Eip)
        if active != PIRATES or writer is None or ctx.Esi != debug.UNIT_STRIDE * slot:
            raise RuntimeError('Original naval coordinate write escaped its scoped action')
        self.emit('position-write', write=writer[0], turn=turn, **self.unit(slot))

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        turn, active = (self.word(address) for address in (debug.CURRENT_TURN, debug.ACTIVE_FACTION))
        scoped = (turn, active) == (FIRST, PIRATES)
        if hit == 1:
            self.select(ctx, scoped)
        elif hit == 2 and self.action is not None:
            self.position(ctx, turn, active)
        elif hit == 2:
            self.commit(ctx, scoped)
        elif hit == 4:
            self.action_edge(ctx, turn, active)
        elif hit == 8:
            self.create(ctx, turn, active)
        else:
            raise RuntimeError('Unexpected original naval watch event')
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if self.transport_slot is None or any(frame is not None for frame in (self.birth, self.selector, self.queue, self.action)):
            raise RuntimeError('Original naval observation ended without the birth or inside a tracked call')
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
        NavalObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
