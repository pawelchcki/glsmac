"""Watch original first-city ecology entry, the fixture input, and native return."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as turn


ECOLOGY_ENTRY, ECOLOGY_RETURN = 0x004F67F0, 0x004F7BC2
BASE_TABLE, CURRENT_BASE, CURRENT_BASE_SLOT = 0x0097D040, 0x0090EA30, 0x00689370
UNIT_COUNT, BASE_COUNT = 0x009A64C8, 0x009A64CC
DAMAGE_OFFSET = 72
CLEAN_MINERALS, ECOLOGY_ACCUMULATOR, FACTION_STRIDE = 0x0096CE44, 0x0096D1DC, 0x20CC
WATCHES = 0x15


class EcologyObserver(turn.Observer):
    def __init__(self, output, directory):
        super().__init__(output)
        self.directory = directory
        self.stack = None
        self.completed = False

    def arm(self, slot):
        city = struct.unpack('<hhB', self.read(BASE_TABLE, 5))
        call = self.read(ECOLOGY_RETURN - 5, 5)
        if (slot != 0 or city != (19, 67, 1) or self.word(turn.CURRENT_TURN) != 1
                or self.word(UNIT_COUNT) != 7 or self.word(BASE_COUNT) != 7 or call[0] != 0xE8
                or ECOLOGY_RETURN + struct.unpack_from('<i', call, 1)[0] != ECOLOGY_ENTRY):
            raise RuntimeError('Original ecology observer armed outside its first-city and loaded caller guards')
        hooks = (ECOLOGY_ENTRY, ECOLOGY_RETURN, turn.ENEMY_TURN, 0, 0, WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original ecology hardware watchpoint readback changed')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def frame(self, phase):
        pending = self.directory / f'{phase}.tmp'
        pending.write_text(json.dumps({'event_index': self.event_count - 3}))
        pending.replace(self.directory / f'{phase}.json')
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if (self.directory / f'{phase}.ack').is_file():
                return
            time.sleep(.025)
        raise RuntimeError('Original ecology did not receive its paused native frame acknowledgment')

    def city(self):
        return {'damage': self.word(BASE_TABLE + DAMAGE_OFFSET),
                'clean_minerals_modifier': self.word(CLEAN_MINERALS + FACTION_STRIDE),
                'ecology_accumulator': self.word(ECOLOGY_ACCUMULATOR + FACTION_STRIDE)}

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        fields = {'turn': self.word(turn.CURRENT_TURN), 'active': self.word(turn.ACTIVE_FACTION),
                  'unit_count': self.word(UNIT_COUNT), 'base_count': self.word(BASE_COUNT)}
        if hit == 4:
            self.emit('enemy-turn', faction=self.word(ctx.Esp + 4), **fields)
        elif hit in (1, 2) and self.word(CURRENT_BASE_SLOT) == 0 and not self.completed:
            if self.word(CURRENT_BASE) != BASE_TABLE or (fields['turn'], fields['active']) != (2, 1):
                raise RuntimeError('Original ecology entry no longer belongs to the declared Gaian upkeep')
            if hit == 1:
                if self.word(ctx.Esp) != ECOLOGY_RETURN or self.stack is not None or self.city()['damage'] != 0:
                    raise RuntimeError('Original ecology used an unverified call or starting city input')
                self.stack = ctx.Esp + 4
                self.emit('eco-entry', **self.city(), **fields)
                self.frame('eco-entry')
                self.emit('eco-input', **self.city(), **fields)
            else:
                if (ctx.Eip, ctx.Esp) != (ECOLOGY_RETURN, self.stack):
                    raise RuntimeError('Original ecology did not return to the verified upkeep stack')
                self.emit('eco-return', **self.city(), **fields)
                self.frame('eco-return')
                self.completed = True
        elif hit not in (1, 2):
            raise RuntimeError('Original ecology observer received an unknown hardware event')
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
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        EcologyObserver(output, args.events.parent).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
