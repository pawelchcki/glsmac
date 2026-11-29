"""Observe the next original Hive production entry and Scout dispatch."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_hive_capital_guard_win as prior


production, movement, debug = prior.production, prior.movement, prior.debug
HIVE = prior.HIVE


class SecondGuardObserver(prior.GuardObserver):
    def __init__(self, output):
        super().__init__(output)
        self.awaiting_second = False
        self.second_upkeep = False
        self.second_dispatch = False

    def selection_entry(self, ctx):
        if not self.second_upkeep or self.production_call is None:
            super().selection_entry(ctx)
            return
        caller, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
        if caller != production.SELECTION_RETURN:
            return
        if self.decision is not None or (slot, self.production_call[0], self.production_call[2]) != (1, 1, HIVE):
            raise RuntimeError('Original nested Hive selector escaped the paired capital upkeep call')
        state = self.base_state(slot, require_current=True)
        self.decision = (slot, ctx.Esp + 4, HIVE, state['project_id'])
        self.emit('selection-entry', **state)

    def vehicle_edge(self, ctx):
        if not self.second_upkeep:
            count = self.actions
            super().vehicle_edge(ctx)
            if self.actions != count:
                self.awaiting_second = True
                ctx.Dr0 = debug.FACTION_UPKEEP
            return
        if (self.word(debug.CURRENT_TURN), self.word(debug.ACTIVE_FACTION)) != (2, HIVE):
            if self.vehicle_stack is not None:
                raise RuntimeError('Original second-round Scout action crossed a faction boundary')
            return
        if ctx.Eip == movement.ENEMY_VEHICLE:
            caller, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            if slot != prior.SCOUT_SLOT:
                return
            if not self.second_dispatch or caller != movement.ENEMY_VEHICLE_RETURN or self.vehicle_stack is not None:
                raise RuntimeError('Original second-round Hive Scout missed its verified dispatch caller')
            self.vehicle_stack = ctx.Esp + 4
            self.emit('scout-action-entry', turn=2, owner=HIVE, **self.vehicle())
            ctx.Dr0 = movement.ENEMY_VEHICLE_RETURN
        elif (ctx.Eip, ctx.Esp) == (movement.ENEMY_VEHICLE_RETURN, self.vehicle_stack):
            self.emit('scout-action-return', turn=2, owner=HIVE, **self.vehicle())
            self.vehicle_stack = None
            self.actions += 1
            ctx.Dr0 = movement.ENEMY_VEHICLE
        else:
            raise RuntimeError('Original second-round Hive Scout lost its matching call stack')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        turn, active = (self.word(address) for address in (debug.CURRENT_TURN, debug.ACTIVE_FACTION))
        if self.awaiting_second and hit == 1 and ctx.Eip == debug.FACTION_UPKEEP:
            faction = self.word(ctx.Esp + 4)
            if (turn, active, faction) == (2, HIVE, HIVE):
                self.awaiting_second, self.second_upkeep, self.vehicle_armed = False, True, False
                self.emit('hive-upkeep-entry', turn=turn, owner=HIVE, **self.vehicle())
                ctx.Dr0, ctx.Dr1, ctx.Dr7 = production.PRODUCTION_ENTRY, production.PRODUCTION_RETURN, 0x55
        elif self.second_upkeep and self.vehicle_armed and hit == 2 and ctx.Eip == debug.ENEMY_TURN:
            if (turn, active, self.word(ctx.Esp + 4)) == (2, HIVE, HIVE):
                if self.second_dispatch:
                    raise RuntimeError('Original second-round Hive turn dispatched twice')
                self.second_dispatch = True
                self.emit('hive-dispatch-entry', turn=turn, owner=HIVE, **self.vehicle())
        elif self.second_upkeep and hit in (4, 8) and (turn, active) != (2, HIVE):
            if self.decision is not None:
                raise RuntimeError('Original Hive queue action crossed its second-round faction boundary')
        else:
            new_dispatch = (self.second_upkeep and not self.vehicle_armed and hit == 2
                            and ctx.Eip == production.PRODUCTION_RETURN and (turn, active) == (2, HIVE))
            super().observe_hit()
            if not new_dispatch:
                return
            ctx = self.context()
            ctx.Dr1, ctx.Dr7 = debug.ENEMY_TURN, 0x55
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))

    def restore(self):
        if not self.second_dispatch or self.awaiting_second or self.vehicle_stack is not None:
            raise RuntimeError('Original Hive second round did not complete its verified dispatch')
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
        SecondGuardObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
