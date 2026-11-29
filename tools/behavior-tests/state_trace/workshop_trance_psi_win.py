"""Observe the pinned original's psi calculation for the paired Trance case."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_hive_psi_attack_win as psi
import ai_rival_attack_win as combat
import ai_turn_order_win as turn


class TranceObserver(psi.PsiObserver):
    def arm(self, slot):
        attacker, defender = self.unit(slot), self.unit(0)
        prototype = self.read(0x009AB868 + 64 * 52, 52)
        if (self.word(turn.CURRENT_TURN) != 1 or self.word(combat.UNIT_COUNT) != 8
                or self.word(combat.BASE_COUNT) != 7 or self.read(0x00400000, 2) != b'MZ'
                or (attacker['owner'], attacker['prototype_id'], attacker['x'], attacker['y'], attacker['damage'])
                != (2, 8, 1, 5, 0)
                or (defender['owner'], defender['x'], defender['y'], defender['damage']) != (1, 2, 6, 9)
                or defender['prototype_id'] not in (2, 64)
                or prototype[:32].split(b'\0', 1)[0] != b'Trance Scout Infantry'
                or struct.unpack_from('<I', prototype, 32)[0] != 262144
                or prototype[36:40] != bytes((0, 0, 0, 1))
                or not struct.unpack_from('<H', prototype, 48)[0] & 1):
            raise RuntimeError('Original Trance observer armed outside the two declared Workshop encounters')
        hooks = (turn.ENEMY_TURN, combat.BATTLE_FIGHT_2, combat.BATTLE_COMPUTE,
                 combat.VEH_KILL, 0, combat.EXECUTE_WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != combat.EXECUTE_WATCHES:
                raise RuntimeError('Original Trance watchpoints failed hardware register readback')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        self.emit('ready')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if (args.executable.stat().st_size != turn.EXECUTABLE_SIZE
            or hashlib.sha256(args.executable.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256):
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        TranceObserver(output).run(args.executable, args.arm, args.stop)


if __name__ == '__main__':
    main()
