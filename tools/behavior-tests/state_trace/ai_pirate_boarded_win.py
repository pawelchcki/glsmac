"""Observe a boarded Pirates Scout and its Foil in the original turn."""
import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_pirate_transport_win as prior


turn, combat, movement = prior.turn, prior.combat, prior.movement


class BoardedObserver(prior.Observer):
    def arm(self, slot):
        scout, ship = self.pair()
        if (slot != prior.SHIP or self.word(turn.CURRENT_TURN) != 4 or self.word(combat.UNIT_COUNT) != 9
                or self.word(combat.BASE_COUNT) != 8 or self.read(0x00400000, 2) != b'MZ'
                or (scout['tile'], scout['order'], scout['spent'], scout['order_words']) != (ship['tile'], 1, 3, [8, 72])
                or (ship['order'], ship['spent'], ship['order_words']) != (24, 9, list(prior.PORT))
                or tuple(ship['tile']) not in (prior.PORT, prior.OFFSHORE)):
            raise RuntimeError('Original boarded Scout did not read back at the exact original Transport')
        call = self.read(movement.ENEMY_VEHICLE_RETURN - 5, 5)
        if call[0] != 0xE8 or movement.ENEMY_VEHICLE_RETURN + struct.unpack_from('<i', call, 1)[0] != movement.ENEMY_VEHICLE:
            raise RuntimeError('Original Pirates vehicle action caller differs')
        hooks = (turn.ENEMY_TURN, movement.ENEMY_VEHICLE, self.address(prior.SHIP),
                 self.address(prior.SCOUT) + prior.FIRST_ORDER_WORD, 0, prior.WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != prior.WATCHES:
                raise RuntimeError('Original boarded Pirates watch registers failed readback')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.pending = None
        self.unit_position = hooks[2]
        self.emit('ready')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != turn.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original Pirates executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        BoardedObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
