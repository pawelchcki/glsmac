"""Observe original Hive Chopper evaluation, coordinate writes, and action return."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_rival_attack_win as combat
import ai_rival_movement_win as movement

turn = combat.turn
WATCHES = 0xD0000055


class ChopperObserver(combat.AttackObserver):
    def arm(self, slot):
        aircraft, target = self.unit(slot), self.unit(0)
        if (slot != 2 or self.word(turn.CURRENT_TURN) != 1 or self.word(combat.UNIT_COUNT) != 8
                or self.word(combat.BASE_COUNT) != 7 or self.read(0x00400000, 2) != b'MZ'
                or (aircraft['owner'], aircraft['prototype_id'], aircraft['x'], aircraft['y'], aircraft['damage'])
                != (2, 12, 1, 5, 0)
                or (target['owner'], target['prototype_id'], target['x'], target['y'], target['damage'])
                != (1, 2, 2, 6, 9)
                or self.read(turn.UNIT_TABLE + 39, 1) != b'\x04'):
            raise RuntimeError('Original aircraft observer armed outside the declared visible target fixture')
        call = self.read(movement.ENEMY_VEHICLE_RETURN - 5, 5)
        if call[0] != 0xE8 or movement.ENEMY_VEHICLE_RETURN + struct.unpack_from('<i', call, 1)[0] != movement.ENEMY_VEHICLE:
            raise RuntimeError('Original vehicle action caller does not target the pinned routine')
        self.slot = slot
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        hooks = (turn.ENEMY_TURN, movement.ENEMY_VEHICLE, combat.BATTLE_FIGHT_2, self.unit_position, 0, WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != WATCHES:
                raise RuntimeError('Original Chopper hardware watchpoints failed readback')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.pending = None
        self.emit('ready')

    def actor(self):
        return dict(self.unit(self.slot), spent=self.read(self.unit_position + 40, 1)[0])

    def vehicle_edge(self, ctx, common):
        if ctx.Eip == movement.ENEMY_VEHICLE:
            returned, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            if slot != self.slot:
                return
            if self.pending is not None or returned != movement.ENEMY_VEHICLE_RETURN or common['active'] != 2:
                raise RuntimeError('Original Chopper action entered from an unexpected caller or faction')
            self.emit('air-action-entry', actor=self.actor(), **common)
            self.pending = ctx.Esp + 4
            ctx.Dr1 = returned
        elif self.pending is not None and (ctx.Eip, ctx.Esp) == (movement.ENEMY_VEHICLE_RETURN, self.pending):
            self.emit('air-action-return', actor=self.actor(), result=int(ctx.Eax), **common)
            self.pending = None
            ctx.Dr1 = movement.ENEMY_VEHICLE
        else:
            raise RuntimeError('Original Chopper action missed its pinned return')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {'turn': self.word(turn.CURRENT_TURN), 'active': self.word(turn.ACTIVE_FACTION),
                  'unit_count': self.word(combat.UNIT_COUNT), 'base_count': self.word(combat.BASE_COUNT)}
        if hit == 1 and ctx.Eip == turn.ENEMY_TURN:
            self.emit('enemy-turn', faction=self.word(ctx.Esp + 4), **common)
        elif hit == 2:
            self.vehicle_edge(ctx, common)
        elif hit == 4 and ctx.Eip == combat.BATTLE_FIGHT_2:
            slot, offset, x, y, table, option = struct.unpack('<6i', self.read(ctx.Esp + 4, 24))
            self.emit('battle-fight', attacker=self.unit(slot), target=[x, y], offset=offset,
                      table_offset=table, option=option, **common)
        elif hit == 8:
            self.emit('air-position-write', actor=self.actor(), **common)
        else:
            raise RuntimeError('Original Chopper observer received an unexpected hardware event')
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
        raise RuntimeError('Unsupported original Chopper executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        ChopperObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
