"""Observe the original Pirates Foil and Scout during a verified turn."""
import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_rival_attack_win as combat
import ai_rival_movement_win as movement


turn = combat.turn
PORT = (2, 76)
OFFSHORE = (1, 75)
FIRST_ORDER_WORD = 20
SECOND_ORDER_WORD = 28
PIRATES, SCOUT, SHIP = 7, 7, 8
WATCHES = 0x5D000055


class Observer(combat.AttackObserver):
    def address(self, slot):
        return turn.UNIT_TABLE + slot * turn.UNIT_STRIDE

    def actor(self, slot):
        actor = self.unit(slot)
        raw = self.read(self.address(slot), turn.UNIT_STRIDE)
        if (actor.get('owner'), actor.get('prototype_id')) != (PIRATES, {SCOUT: 2, SHIP: 3}[slot]):
            raise RuntimeError('Original Pirates did not retain the identified Scout and Transport')
        return {'slot': slot, 'owner': actor['owner'], 'design': actor['prototype_id'],
                'tile': [actor['x'], actor['y']], 'damage': actor['damage'], 'order': actor['order'], 'spent': raw[40],
                'order_words': [struct.unpack_from('<h', raw, offset)[0]
                                for offset in (FIRST_ORDER_WORD, SECOND_ORDER_WORD)]}

    def pair(self):
        return [self.actor(SCOUT), self.actor(SHIP)]

    def arm(self, slot):
        scout, ship = self.pair()
        if (slot != SHIP or self.word(turn.CURRENT_TURN) != 4 or self.word(combat.UNIT_COUNT) != 9
                or self.word(combat.BASE_COUNT) != 8 or self.read(0x00400000, 2) != b'MZ'
                or tuple(ship['tile']) not in (PORT, OFFSHORE)
                or (ship['order'], ship['spent'], ship['order_words']) != (24, 9, list(PORT))
                or (scout['tile'], scout['order'], scout['spent'], scout['order_words'])
                    != (list(PORT), 2, 3, [2, 72])):
            raise RuntimeError('Original Pirate transport observer missed the declared production or deployment checkpoint')
        call = self.read(movement.ENEMY_VEHICLE_RETURN - 5, 5)
        if call[0] != 0xE8 or movement.ENEMY_VEHICLE_RETURN + struct.unpack_from('<i', call, 1)[0] != movement.ENEMY_VEHICLE:
            raise RuntimeError('Original vehicle action caller differs')
        hooks = (turn.ENEMY_TURN, movement.ENEMY_VEHICLE, self.address(SHIP), self.address(SCOUT) + FIRST_ORDER_WORD, 0, WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != WATCHES:
                raise RuntimeError('Original Pirate transport watch registers did not read back')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.pending = None
        self.unit_position = hooks[2]
        self.emit('ready')

    def vehicle_edge(self, ctx, common):
        if ctx.Eip == movement.ENEMY_VEHICLE:
            returned, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            if slot not in (SCOUT, SHIP):
                return
            if (self.pending is not None or returned != movement.ENEMY_VEHICLE_RETURN
                    or (common['turn'], common['active']) != (4, PIRATES)):
                raise RuntimeError('Original Pirate action missed its caller and active owner')
            self.pending = (ctx.Esp + 4, slot)
            self.emit('unit-action-entry', slot=slot, actors=self.pair(), **common)
            ctx.Dr1 = returned
        elif self.pending is not None and (ctx.Eip, ctx.Esp) == (movement.ENEMY_VEHICLE_RETURN, self.pending[0]):
            self.emit('unit-action-return', slot=self.pending[1], actors=self.pair(), result=int(ctx.Eax), **common)
            self.pending = None
            ctx.Dr1 = movement.ENEMY_VEHICLE
        else:
            raise RuntimeError('Original Pirate action missed its native return')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {'turn': self.word(turn.CURRENT_TURN), 'active': self.word(turn.ACTIVE_FACTION),
                  'unit_count': self.word(combat.UNIT_COUNT), 'base_count': self.word(combat.BASE_COUNT)}
        if hit == 1 and ctx.Eip == turn.ENEMY_TURN:
            self.emit('enemy-turn', faction=self.word(ctx.Esp + 4), **common)
        elif hit == 2:
            self.vehicle_edge(ctx, common)
        elif hit in (4, 8, 12):
            if hit & 4:
                self.emit('foil-position-write', active_vehicle=self.pending[1] if self.pending else None,
                          actors=self.pair(), **common)
            if hit & 8:
                self.emit('scout-order-word-write', active_vehicle=self.pending[1] if self.pending else None,
                          actors=self.pair(), **common)
        else:
            raise RuntimeError('Original Pirate transport observer received an unexpected hardware event')
        ctx.EFlags |= turn.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = turn.CONTEXT_CONTROL_DEBUG
        turn.ensure(self.api.Wow64SetThreadContext(self.info.thread, turn.c.byref(ctx)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != turn.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original Pirates executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        Observer(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
