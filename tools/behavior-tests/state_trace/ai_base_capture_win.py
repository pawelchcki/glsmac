"""Read the original base-ownership transfer bracket and neighboring faction turns."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_rival_attack_win as combat
import ai_turn_order_win as turn


CAPTURE_BASE = 0x0050C510
CAPTURE_RETURNS = {0x004CCF18, 0x0059877D, 0x005A4AB5}
BASE_TABLE, BASE_STRIDE = 0x0097D040, 308
FACTION_ENERGY, FACTION_RELATIONS, FACTION_STRIDE = 0x0096CC00, 0x0096C9F8, 0x20CC
ALIVE_MASK = 0x009A64E9


class CaptureObserver(combat.AttackObserver):
    def __init__(self, output, directory):
        super().__init__(output)
        self.directory = directory
        self.pending = None
        self.actor = None

    def arm(self, slot):
        invader = self.unit(slot)
        if (slot != 1 or self.word(turn.CURRENT_TURN) != 1 or self.word(combat.UNIT_COUNT) != 7
                or self.word(combat.BASE_COUNT) != 7 or self.read(0x00400000, 2) != b'MZ'
                or (invader['owner'], invader['prototype_id'], invader['x'], invader['y'], invader['damage'])
                != (2, 2, 11, 7, 0)):
            raise RuntimeError('Original city capture armed outside its known Scout and city fixture')
        hooks = (turn.ENEMY_TURN, combat.BATTLE_FIGHT_2, CAPTURE_BASE, combat.VEH_KILL, 0,
                 combat.EXECUTE_WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            registers = self.registers(self.context())
            if registers[:4] != hooks[:4] or registers[5] != hooks[5]:
                raise RuntimeError('Original city capture hardware watchpoint readback differs')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.actor = slot
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        self.emit('ready')

    def capture_state(self, slot):
        row = self.read(BASE_TABLE + BASE_STRIDE * slot, 152)
        x, y, owner, former, population, assimilation = struct.unpack_from('<hhbbbB', row)
        if (x, y) != (12, 8):
            raise RuntimeError('Original transfer lost its declared base tile')
        items = row[140:152]
        return {'city': {'x': x, 'y': y, 'owner': owner, 'former_owner': former,
                         'population': population, 'assimilation_turns': assimilation,
                         'nutrients': struct.unpack_from('<i', row, 60)[0],
                         'minerals': struct.unpack_from('<i', row, 64)[0],
                         'project': struct.unpack_from('<i', row, 80)[0],
                         'facility_ids': [index for index in range(70) if items[index // 8] & (1 << index % 8)]},
                'actor': self.unit(self.actor),
                'treasury': [self.word(FACTION_ENERGY + FACTION_STRIDE * owner) for owner in range(1, 8)],
                'relations': [list(struct.unpack('<8I', self.read(FACTION_RELATIONS + owner * FACTION_STRIDE, 32)))
                              for owner in range(1, 8)],
                'alive_mask': self.read(ALIVE_MASK, 1)[0]}

    def marker(self, phase):
        pending = self.directory / f'{phase}.tmp'
        pending.write_text(json.dumps({'event_index': self.event_count - 3}))
        pending.replace(self.directory / f'{phase}.json')
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if (self.directory / f'{phase}.ack').is_file():
                return
            time.sleep(.02)
        raise RuntimeError('Original ownership transfer observation missed its frame acknowledgment')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit != 4 and not (self.pending is not None and hit == 8):
            super().observe_hit()
            return
        common = {'turn': self.word(turn.CURRENT_TURN), 'active': self.word(turn.ACTIVE_FACTION),
                  'unit_count': self.word(combat.UNIT_COUNT), 'base_count': self.word(combat.BASE_COUNT)}
        if hit == 4:
            returned, slot, owner, option = struct.unpack('<Iiii', self.read(ctx.Esp, 16))
            if self.pending is not None or returned not in CAPTURE_RETURNS or (slot, owner) != (2, 2):
                raise RuntimeError('Unexpected original base ownership transfer caller or target')
            code = self.read(returned - 5, 5)
            if code[0] != 0xE8 or returned + struct.unpack_from('<i', code, 1)[0] != CAPTURE_BASE:
                raise RuntimeError('Original city transfer return site did not match a loaded direct call')
            self.pending = (returned, ctx.Esp + 4, slot, owner, option)
            ctx.Dr3 = returned
            phase = 'capture-entry'
        else:
            returned, stack, slot, owner, option = self.pending
            if (ctx.Eip, ctx.Esp) != (returned, stack):
                raise RuntimeError('Original city transfer missed the native return or expected stack')
            self.pending = None
            ctx.Dr3 = combat.VEH_KILL
            phase = 'capture-return'
        self.emit(phase, slot=slot, owner=owner, option=option, **self.capture_state(slot), **common)
        self.marker(phase)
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
    if (exe.stat().st_size != turn.EXECUTABLE_SIZE
            or hashlib.sha256(exe.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256):
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        CaptureObserver(output, args.events.parent).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
