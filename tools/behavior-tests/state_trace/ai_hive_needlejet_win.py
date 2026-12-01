"""Use the verified original vehicle observer on the Hive Gun Penetrator."""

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


class NeedlejetObserver(shared.ChopperObserver):
    def arm(self, slot):
        aircraft, scout = self.unit(slot), self.unit(0)
        if (slot != 2 or self.word(turn.CURRENT_TURN) != 1 or self.word(combat.UNIT_COUNT) != 8
                or self.word(combat.BASE_COUNT) != 7 or self.read(0x00400000, 2) != b'MZ'
                or (aircraft['owner'], aircraft['prototype_id'], aircraft['x'], aircraft['y'], aircraft['damage'])
                != (2, 128, 19, 69, 0)
                or (scout['owner'], scout['prototype_id'], scout['x'], scout['y'], scout['damage'])
                != (1, 2, 21, 67, 0)
                or self.read(turn.UNIT_TABLE + 39, 1) != b'\x04'):
            raise RuntimeError('Original Needlejet observer armed outside the declared vacant-city encounter')
        design = DESIGNS + aircraft['prototype_id'] * DESIGN_STRIDE
        if (self.read(design, 32).split(b'\0', 1)[0] != b'Gun Penetrator'
                or self.word(design + 32) != 0 or self.read(design + 36, 4) != bytes((5, 0, 0, 1))):
            raise RuntimeError('Original Needlejet observer requires the engine-generated Hive Gun design')
        call = self.read(movement.ENEMY_VEHICLE_RETURN - 5, 5)
        if call[0] != 0xE8 or movement.ENEMY_VEHICLE_RETURN + struct.unpack_from('<i', call, 1)[0] != movement.ENEMY_VEHICLE:
            raise RuntimeError('Original vehicle action caller does not target the pinned routine')
        self.slot = slot
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        hooks = (turn.ENEMY_TURN, movement.ENEMY_VEHICLE, combat.BATTLE_FIGHT_2, self.unit_position, 0, shared.WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != shared.WATCHES:
                raise RuntimeError('Original Needlejet hardware watchpoints failed readback')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.pending = None
        self.emit('ready')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != turn.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original Needlejet executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        NeedlejetObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
