"""Observe original base production and reuse of the lost Transport's slot."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_base_decisions_win as production
import ai_pirate_naval_win as birth
import cargo_sea_fall_win as sea


debug, rising = sea.debug, sea.rising
CITY = (19, 67)
PROJECT, SCOUT_SLOT, SHIP_SLOT = 68, 0, 7
WATCH_PRODUCTION = 0x15


class ReuseObserver(sea.CargoFallObserver):
    def __init__(self, output):
        super().__init__(output)
        self.production_phase = False
        self.production_stack = None
        self.birth_stack = None
        self.production_observed = False

    def arm(self, slot):
        self.verify_call(production.PRODUCTION_RETURN, production.PRODUCTION_ENTRY)
        self.verify_call(birth.CREATE_RETURN, birth.CREATE)
        super().arm(slot)

    def base(self):
        state = production.ProductionObserver.base_state(self, 0, require_current=True)
        if (state['turn'], state['owner'], state['x'], state['y'], state['project_id'], self.word(rising.BASE_COUNT)) != (
                4, 1, *CITY, PROJECT, 7):
            raise RuntimeError('Original replacement Transport lost its verified current production base')
        return state

    def sample_production(self, kind, **extra):
        actors = self.gaian_units()
        if not actors or (actors[0]['slot'], actors[0]['tile'], actors[0]['transport_link']) != (SCOUT_SLOT, list(CITY), SHIP_SLOT):
            raise RuntimeError('Original replacement Transport lost the previously independent Scout or its raw link')
        self.emit(kind, **self.base(), units=self.word(rising.UNIT_COUNT), gaian=actors, **extra)

    def base_edge(self, ctx):
        if ctx.Eip == production.PRODUCTION_ENTRY:
            if (self.production_stack is not None or self.production_observed
                    or self.word(ctx.Esp) != production.PRODUCTION_RETURN):
                raise RuntimeError('Original replacement Transport production entered from another path')
            self.production_stack = ctx.Esp + 4
            self.sample_production('base-production-entry')
        elif ctx.Eip == production.PRODUCTION_RETURN:
            if self.production_stack != ctx.Esp or self.birth_stack is not None:
                raise RuntimeError('Original replacement Transport production lost its matching return')
            self.sample_production('base-production-return')
            self.production_stack = None
            self.production_observed = True

    def creation_edge(self, ctx):
        if ctx.Eip == birth.CREATE:
            caller, design, owner, x, y = struct.unpack('<Iiiii', self.read(ctx.Esp, 20))
            if (caller, design, owner, x, y) != (birth.CREATE_RETURN, PROJECT, 1, *CITY):
                raise RuntimeError('Original replacement Transport allocation lost its scoped arguments')
            if self.birth_stack is not None or self.word(rising.UNIT_COUNT) != SHIP_SLOT:
                raise RuntimeError('Original replacement Transport slot is not vacant at allocation')
            self.birth_stack = ctx.Esp + 4
            self.sample_production('vehicle-create-entry')
            ctx.Dr2 = birth.CREATE_RETURN
        elif ctx.Eip == birth.CREATE_RETURN:
            slot = ctx.Eax
            if (self.birth_stack != ctx.Esp or slot != SHIP_SLOT or self.word(rising.UNIT_COUNT) != SHIP_SLOT + 1
                    or [(row['slot'], row['prototype'], row['tile']) for row in self.gaian_units()][-1]
                    != (SHIP_SLOT, PROJECT, list(CITY))):
                raise RuntimeError('Original replacement Transport allocation did not reuse the earlier native slot')
            self.sample_production('vehicle-create-return', slot=slot)
            self.birth_stack = None
            ctx.Dr2 = birth.CREATE

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if not self.production_phase:
            triggered = hit == 8 and self.word(ctx.Esp) == rising.NOTICE_RETURN
            super().observe_hit()
            if not triggered:
                return
            self.production_phase = True
            ctx = self.context()
            ctx.Dr0, ctx.Dr1, ctx.Dr2, ctx.Dr3, ctx.Dr7 = (
                production.PRODUCTION_ENTRY, production.PRODUCTION_RETURN, birth.CREATE, 0, WATCH_PRODUCTION)
        elif (self.word(debug.CURRENT_TURN), self.word(debug.ACTIVE_FACTION)) == (4, 1):
            if hit in (1, 2):
                self.base_edge(ctx)
            elif hit == 4 and self.production_stack is not None:
                self.creation_edge(ctx)
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))

    def restore(self):
        if not self.production_observed or self.production_stack is not None or self.birth_stack is not None:
            raise RuntimeError('Original replacement Transport trace ended without its next Gaian production return')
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
        ReuseObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
