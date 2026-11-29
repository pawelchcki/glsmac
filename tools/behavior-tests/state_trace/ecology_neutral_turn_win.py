"""Trace the born neutral stack through original enemy turns and vehicle actions."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_rival_attack_win as combat
import ai_rival_movement_win as movement
import ai_turn_order_win as turn
import ecology_outbreak_win as outbreak


ALIEN_MOVE, ALIEN_MOVE_RETURN = 0x00566810, 0x0056B663
ENEMY_RETURNS = {0x0052828E, 0x005295C5}
EXECUTION_WATCHES = 0x15


class NeutralObserver(outbreak.OutbreakObserver):
    def __init__(self, output, directory):
        super().__init__(output, directory)
        self.watching = False
        self.neutral = None
        self.action = None

    def unit(self, slot):
        if not 0 <= slot < self.word(outbreak.bloom.UNIT_COUNT):
            raise RuntimeError('Original neutral observer no longer has its live vehicle slot')
        row = self.read(turn.UNIT_TABLE + slot * turn.UNIT_STRIDE, turn.UNIT_STRIDE)
        x, y = struct.unpack_from('<hh', row)
        return {'slot': slot, 'x': x, 'y': y, 'owner': row[14], 'prototype_id': struct.unpack_from('<h', row, 10)[0],
                'damage': row[16], 'order': row[17], 'spent': row[40], 'morale': row[36]}

    def tracked(self):
        units = [self.unit(7), self.unit(8)]
        if [(unit['owner'], unit['prototype_id']) for unit in units] != [(0, 19), (0, 8)]:
            raise RuntimeError('Original neutral phase lost one of the identified outbreak vehicles')
        return units

    def begin_watch(self):
        self.check_call(ALIEN_MOVE_RETURN, ALIEN_MOVE)
        for edge in ENEMY_RETURNS:
            self.check_call(edge, turn.ENEMY_TURN)
        for after, (_, opcode, offset) in movement.WRITES.items():
            instruction = opcode + struct.pack('<I', turn.UNIT_TABLE + offset)
            if self.read(after - len(instruction), len(instruction)) != instruction:
                raise RuntimeError('Original neutral position watcher no longer matches the pinned table store')
        if [(unit['x'], unit['y']) for unit in self.tracked()] != [(20, 62)] * 2:
            raise RuntimeError('Original neutral follow-up was armed outside the verified outbreak')
        hooks = (turn.ENEMY_TURN, ALIEN_MOVE, combat.BATTLE_FIGHT_2, 0, 0, EXECUTION_WATCHES)
        self.replace_registers(hooks)
        actual = self.registers(self.context())
        if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
            raise RuntimeError('Original neutral follow-up hardware readback differs')
        self.watching = True

    def enemy_edge(self, ctx, common):
        if self.neutral is None:
            caller, faction = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            if caller not in ENEMY_RETURNS or faction != common['active']:
                raise RuntimeError('Original enemy-turn caller or active faction changed')
            if faction == 0:
                self.neutral = (caller, ctx.Esp + 4)
                ctx.Dr0 = caller
                ctx.Dr3 = turn.UNIT_TABLE + 8 * turn.UNIT_STRIDE
                ctx.Dr7 = turn.EXEC_AND_WRITE_WATCHES
                self.emit('neutral-turn-entry', units=self.tracked(), **common)
            else:
                self.emit('follow-enemy-turn', faction=faction, **common)
        else:
            if (ctx.Eip, ctx.Esp) != self.neutral or self.action is not None or common['active'] != 0:
                raise RuntimeError('Original neutral phase did not return with its verified caller and stack')
            self.emit('neutral-turn-return', units=self.tracked(), **common)
            self.neutral = None
            ctx.Dr0, ctx.Dr3, ctx.Dr7 = turn.ENEMY_TURN, 0, EXECUTION_WATCHES

    def alien_edge(self, ctx, common):
        if self.neutral is None or common['active'] != 0:
            raise RuntimeError('Original alien action escaped the observed neutral turn')
        if self.action is None:
            caller, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            units = self.tracked()
            if caller != ALIEN_MOVE_RETURN or slot not in (7, 8):
                raise RuntimeError('Original alien action used an unexpected caller or vehicle')
            self.action = (ctx.Esp + 4, slot)
            ctx.Dr1 = ALIEN_MOVE_RETURN
            self.emit('alien-move-entry', unit=units[slot - 7], **common)
        else:
            stack, slot = self.action
            if (ctx.Eip, ctx.Esp) != (ALIEN_MOVE_RETURN, stack):
                raise RuntimeError('Original alien action failed to return to its verified stack')
            result = struct.unpack('<i', struct.pack('<I', ctx.Eax))[0]
            self.emit('alien-move-return', unit=self.tracked()[slot - 7], result=result, **common)
            self.action = None
            ctx.Dr1 = ALIEN_MOVE

    def observe_hit(self):
        if not self.watching:
            super().observe_hit()
            if self.completed:
                self.begin_watch()
            return
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {'turn': self.word(turn.CURRENT_TURN), 'active': self.word(turn.ACTIVE_FACTION),
                  'unit_count': self.word(outbreak.bloom.UNIT_COUNT), 'base_count': self.word(outbreak.bloom.BASE_COUNT)}
        if hit == 1:
            self.enemy_edge(ctx, common)
        elif hit == 2:
            self.alien_edge(ctx, common)
        elif hit == 4:
            slot, _, x, y, _, option = struct.unpack('<6i', self.read(ctx.Esp + 4, 24))
            actor = self.unit(slot)
            if actor['owner'] == 0 or common['active'] == 0:
                self.emit('neutral-battle-entry', unit=actor, target=[x, y], option=option, **common)
        elif hit == 8:
            writer = movement.WRITES.get(ctx.Eip)
            if self.neutral is None or writer is None or ctx.Esi != 8 * turn.UNIT_STRIDE:
                raise RuntimeError('Original neutral coordinate watch did not match the verified vehicle store')
            self.emit('alien-position', unit=self.tracked()[1], write=writer[0], **common)
        else:
            raise RuntimeError('Original neutral follow-up received an unexpected hardware event')
        ctx.EFlags |= turn.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = turn.CONTEXT_CONTROL_DEBUG
        turn.ensure(self.api.Wow64SetThreadContext(self.info.thread, turn.c.byref(ctx)))

    def restore(self):
        if self.neutral is not None or self.action is not None:
            raise RuntimeError('Original neutral recording ended inside an action')
        super().restore()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != turn.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        NeutralObserver(output, args.events.parent).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
