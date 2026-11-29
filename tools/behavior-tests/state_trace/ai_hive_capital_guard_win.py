"""Observe original Hive production, queue selection and its starting Scout action."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_base_decisions_win as production
import ai_rival_movement_win as movement


debug = production.debug
HIVE, SCOUT_SLOT = 2, 1
CAPITAL = (1, 3)


class GuardObserver(production.ProductionObserver):
    def __init__(self, output):
        super().__init__(output)
        self.vehicle_armed = False
        self.vehicle_stack = None
        self.actions = 0

    def arm(self, slot):
        self.check_call(movement.ENEMY_VEHICLE_RETURN, movement.ENEMY_VEHICLE)
        initial = self.vehicle()
        if (initial['tile'], initial['order'], initial['spent'], initial['damage']) != (list(CAPITAL), 0, 0, 0):
            raise RuntimeError('Original Hive guard trace missed its healthy starting Scout')
        super().arm(slot)

    def emit(self, kind, **fields):
        if fields.get('owner', HIVE) == HIVE:
            super().emit(kind, **fields)

    def vehicle(self):
        if self.word(movement.UNIT_COUNT) != 7:
            raise RuntimeError('Original Hive guard trace lost the seven starting actors')
        address = debug.UNIT_TABLE + debug.UNIT_STRIDE * SCOUT_SLOT
        record = self.read(address, debug.UNIT_STRIDE)
        design, = struct.unpack_from('<h', record, 10)
        if (record[debug.UNIT_OWNER_OFFSET], design) != (HIVE, 2):
            raise RuntimeError('Original Hive guard trace no longer binds the same Scout')
        return {'slot': SCOUT_SLOT, 'prototype_id': design, 'tile': list(struct.unpack_from('<hh', record)),
                'order': record[17], 'spent': record[40], 'damage': record[16]}

    def vehicle_edge(self, ctx):
        if (self.word(debug.CURRENT_TURN), self.word(debug.ACTIVE_FACTION)) != (1, HIVE):
            if self.vehicle_stack is not None:
                raise RuntimeError('Original Hive Scout action crossed a faction boundary')
            return
        if ctx.Eip == movement.ENEMY_VEHICLE:
            caller, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            if slot != SCOUT_SLOT:
                return
            if caller != movement.ENEMY_VEHICLE_RETURN or self.vehicle_stack is not None:
                raise RuntimeError('Original Hive Scout action escaped its verified caller')
            self.vehicle_stack = ctx.Esp + 4
            self.emit('scout-action-entry', turn=1, owner=HIVE, **self.vehicle())
            ctx.Dr0 = movement.ENEMY_VEHICLE_RETURN
        elif (ctx.Eip, ctx.Esp) == (movement.ENEMY_VEHICLE_RETURN, self.vehicle_stack):
            self.emit('scout-action-return', turn=1, owner=HIVE, **self.vehicle())
            self.vehicle_stack = None
            self.actions += 1
            ctx.Dr0 = movement.ENEMY_VEHICLE
        else:
            raise RuntimeError('Original Hive Scout action missed the matching return stack')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if self.vehicle_armed and hit == 1:
            self.vehicle_edge(ctx)
        else:
            start_vehicle = (not self.vehicle_armed and hit == 2 and ctx.Eip == production.PRODUCTION_RETURN
                             and self.word(debug.ACTIVE_FACTION) == HIVE)
            super().observe_hit()
            if not start_vehicle:
                return
            self.vehicle_armed = True
            ctx = self.context()
            ctx.Dr0, ctx.Dr1, ctx.Dr7 = movement.ENEMY_VEHICLE, 0, 0x51
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))

    def restore(self):
        if not self.actions or self.vehicle_stack is not None:
            raise RuntimeError('Original Hive guard trace ended without its complete Scout action')
        super().restore()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        GuardObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
