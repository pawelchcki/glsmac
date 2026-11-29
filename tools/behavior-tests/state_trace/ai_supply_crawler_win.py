"""Observe original Hive Crawler movement, order changes and home bindings."""
import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_hive_chopper_win as shared


turn, combat, movement = shared.turn, shared.combat, shared.movement
WATCHES = 0x1D000055


class CrawlerObserver(shared.ChopperObserver):
    def emit(self, kind, **fields):
        super().emit(kind.replace('air-action-', 'crawler-action-'), **fields)

    def actor(self):
        watched = self.unit(self.slot)
        if (watched.get('owner'), watched.get('prototype_id')) != (2, 5):
            raise RuntimeError('Original crawler observer lost its owner/design binding')
        raw = self.read(self.unit_position, turn.UNIT_STRIDE)
        return dict(watched, spent=raw[40], work=raw[37], home=struct.unpack_from('<h',raw,46)[0],
                    order_words=[struct.unpack_from('<h', raw, offset)[0] for offset in (20, 28)],
                    adjacent_order_bytes=list(raw[18:20]))

    def arm(self, slot):
        self.slot = slot
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        crawler = self.actor()
        if (slot != 2 or self.word(turn.CURRENT_TURN) != 1 or self.word(combat.UNIT_COUNT) != 8
                or self.word(combat.BASE_COUNT) != 7 or self.read(0x00400000, 2) != b'MZ'
                or [crawler['x'],crawler['y'],crawler['order'],crawler['spent']] != [1,3,0,0]
                or crawler['home'] not in (-1,1)):
            raise RuntimeError('Original crawler observer lost its guarded starting Scout/crawler roster')
        call = self.read(movement.ENEMY_VEHICLE_RETURN - 5, 5)
        if call[0] != 0xE8 or movement.ENEMY_VEHICLE_RETURN + struct.unpack_from('<i', call, 1)[0] != movement.ENEMY_VEHICLE:
            raise RuntimeError('Original crawler vehicle caller differs')
        hooks = (turn.ENEMY_TURN, movement.ENEMY_VEHICLE, self.unit_position,
                 self.unit_position + 17, 0, WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != WATCHES:
                raise RuntimeError('Original crawler watch registers failed readback')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.pending = None
        self.emit('ready')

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
                self.emit('crawler-position-write', actor=self.actor(), **common)
            if hit & 8:
                self.emit('crawler-order-write', actor=self.actor(), **common)
        else:
            raise RuntimeError('Original crawler observer received unexpected hardware event')
        ctx.EFlags |= turn.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = turn.CONTEXT_CONTROL_DEBUG
        turn.ensure(self.api.Wow64SetThreadContext(self.info.thread, turn.c.byref(ctx)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('executable','events','arm','stop'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    exe=args.executable
    if exe.stat().st_size != turn.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x',buffering=1,encoding='utf-8') as output:
        CrawlerObserver(output).run(exe,args.arm,args.stop)


if __name__=='__main__':
    main()
