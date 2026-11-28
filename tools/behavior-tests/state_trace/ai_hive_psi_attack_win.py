"""Observe one original faction-controlled Mind Worm attack on the ordinary AI turn."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_rival_attack_win as combat
import ai_turn_order_win as turn


COMPUTE_RETURNS = {0x00504751, 0x00506EAB, 0x005085E5}


class PsiObserver(combat.AttackObserver):
    pending = None

    def arm(self, slot):
        attacker, defender = self.unit(slot), self.unit(0)
        if (self.word(turn.CURRENT_TURN) != 1 or self.word(combat.UNIT_COUNT) != 8
                or self.word(combat.BASE_COUNT) != 7 or self.read(0x00400000, 2) != b'MZ'
                or (attacker['owner'], attacker['prototype_id'], attacker['x'], attacker['y'], attacker['damage'])
                != (2, 8, 1, 5, 0)
                or (defender['owner'], defender['prototype_id'], defender['x'], defender['y']) != (1, 2, 2, 6)
                or defender['damage'] not in (6, 9)):
            raise RuntimeError('Original psi observer armed outside the declared Mind Worm encounter')
        hooks = (turn.ENEMY_TURN, combat.BATTLE_FIGHT_2, combat.BATTLE_COMPUTE,
                 combat.VEH_KILL, 0, combat.EXECUTE_WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != combat.EXECUTE_WATCHES:
                raise RuntimeError('Original psi watchpoints failed hardware register readback')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        self.emit('ready')


    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if self.pending is None and hit != 4:
            super().observe_hit()
            return
        common = {'turn': self.word(turn.CURRENT_TURN), 'active': self.word(turn.ACTIVE_FACTION),
                  'unit_count': self.word(combat.UNIT_COUNT), 'base_count': self.word(combat.BASE_COUNT)}
        if self.pending is None:
            returned, attacker, defender, offense, defense, combat_type = struct.unpack('<IiiIIi', self.read(ctx.Esp, 24))
            attacker, defender = self.unit(attacker), self.unit(defender)
            if (returned not in COMPUTE_RETURNS or offense == defense
                    or any(address % 4 or not ctx.Esp + 24 <= address <= ctx.Esp + 2048
                           for address in (offense, defense))):
                raise RuntimeError('Original psi computation used an unverified caller or result storage')
            fields = {'attacker': attacker, 'defender': defender, 'combat_type': combat_type}
            self.emit('battle-compute', **fields, **common)
            self.pending = (returned, ctx.Esp + 4, offense, defense, fields)
            ctx.Dr3 = returned
        else:
            returned, stack, offense, defense, fields = self.pending
            if hit != 8 or (ctx.Eip, ctx.Esp) != (returned, stack):
                raise RuntimeError('Original psi computation missed its verified native return')
            self.emit('battle-compute-return', offense=self.word(offense), defense=self.word(defense),
                      **fields, **common)
            self.pending = None
            ctx.Dr3 = combat.VEH_KILL
        ctx.EFlags |= turn.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = turn.CONTEXT_CONTROL_DEBUG
        turn.ensure(self.api.Wow64SetThreadContext(self.info.thread, turn.c.byref(ctx)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    executable = args.executable
    if (executable.stat().st_size != turn.EXECUTABLE_SIZE
            or hashlib.sha256(executable.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256):
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        PsiObserver(output).run(executable, args.arm, args.stop)


if __name__ == '__main__':
    main()
