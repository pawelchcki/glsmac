"""Observe original Hive artillery dispatch, battle results, and target damage."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_hive_chopper_win as shared


combat, movement, turn = shared.combat, shared.movement, shared.turn
DESIGNS = 0x009AB868
DESIGN_STRIDE = 52
TARGET_DAMAGE_OFFSET = 16
WATCHES = 0x10000055


class ArtilleryObserver(shared.ChopperObserver):
    def emit(self, kind, **fields):
        super().emit(kind.replace('air-action-', 'artillery-action-'), **fields)

    def arm(self, slot):
        gun, scout = self.unit(slot), self.unit(0)
        target = (scout['x'], scout['y'])
        if (slot != 2 or self.word(turn.CURRENT_TURN) != 1 or self.word(combat.UNIT_COUNT) != 8
                or self.word(combat.BASE_COUNT) != 7 or self.read(0x00400000, 2) != b'MZ'
                or (gun['owner'], gun['prototype_id'], gun['x'], gun['y'], gun['damage']) != (2, 23, 1, 5, 0)
                or (scout['owner'], scout['prototype_id'], scout['damage']) != (1, 2, 0)
                or target not in ((3, 3), (2, 6)) or self.read(turn.UNIT_TABLE + 39, 1) != b'\x04'):
            raise RuntimeError('Original artillery observer armed outside either declared visible target setup')
        design = DESIGNS + gun['prototype_id'] * DESIGN_STRIDE
        if (self.read(design, 32).split(b'\0', 1)[0] != b'Laser Artillery'
                or self.word(design + 32) != 32768 or self.read(design + 36, 4) != b'\x00\x01\x00\x01'):
            raise RuntimeError('Original artillery observer requires the declared parsed original design')
        self.check_call(movement.ENEMY_VEHICLE_RETURN, movement.ENEMY_VEHICLE)
        self.slot = slot
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        hooks = (turn.ENEMY_TURN, movement.ENEMY_VEHICLE, combat.BATTLE_FIGHT_2,
                 turn.UNIT_TABLE + TARGET_DAMAGE_OFFSET, 0, WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != WATCHES:
                raise RuntimeError('Original artillery hardware watchpoints failed readback')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.pending = self.battle_pending = None
        self.emit('ready')

    def check_call(self, returned, address):
        call = self.read(returned - 5, 5)
        if call[0] != 0xE8 or returned + struct.unpack_from('<i', call, 1)[0] != address:
            raise RuntimeError('Original artillery observer found an unexpected native caller')

    def battle_edge(self, ctx, common):
        if ctx.Eip == combat.BATTLE_FIGHT_2:
            returned, slot, offset, x, y, table, option = struct.unpack('<I6i', self.read(ctx.Esp, 28))
            self.emit('battle-entry', attacker=self.unit(slot), target=[x, y], offset=offset,
                      table_offset=table, option=option, **common)
            if slot == self.slot and option == 1:
                if self.pending is None or self.battle_pending is not None:
                    raise RuntimeError('Original artillery battle entry escaped its vehicle action')
                self.check_call(returned, combat.BATTLE_FIGHT_2)
                self.battle_pending = (returned, ctx.Esp + 4)
                ctx.Dr2 = returned
        elif self.battle_pending == (ctx.Eip, ctx.Esp):
            self.emit('battle-return', result=int(ctx.Eax), defender=self.unit(0), artillery=self.actor(), **common)
            self.battle_pending = None
            ctx.Dr2 = combat.BATTLE_FIGHT_2
        else:
            raise RuntimeError('Original artillery battle missed its pinned native return')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {'turn': self.word(turn.CURRENT_TURN), 'active': self.word(turn.ACTIVE_FACTION),
                  'unit_count': self.word(combat.UNIT_COUNT), 'base_count': self.word(combat.BASE_COUNT)}
        if hit == 1 and ctx.Eip == turn.ENEMY_TURN:
            self.emit('enemy-turn', faction=self.word(ctx.Esp + 4), **common)
        elif hit == 2:
            self.vehicle_edge(ctx, common)
        elif hit == 4:
            self.battle_edge(ctx, common)
        elif hit == 8:
            self.emit('target-damage-write', defender=self.unit(0), artillery=self.actor(), **common)
        else:
            raise RuntimeError('Original artillery observer received an unexpected hardware event')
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
        raise RuntimeError('Unsupported original artillery executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        ArtilleryObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
