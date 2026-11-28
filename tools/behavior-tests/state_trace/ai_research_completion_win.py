"""Observe one original University labs threshold and technology award."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_technology_win as technology


debug = technology.debug
UNIVERSITY = technology.UNIVERSITY
RESEARCH = 0x005BE940
RESEARCH_RETURN = 0x004F4FA1
COMPARE = 0x005BEA71
ADVANCE_RETURN = 0x005BEAA1
ACQUIRE_RETURN = 0x005BE608
LABS_ZEROED = 0x005BEABC
SELECT_RETURN = 0x005BEB62
BASE_COUNT = 0x009A64CC
BASE_TABLE = 0x0097D040
BASE_STRIDE = 308
CURRENT_BASE = 0x00689370
CURRENT_BASE_POINTER = 0x0090EA30
PLANETARY_NETWORKS = 32
COURSE = (
    (RESEARCH, 'research-entry'),
    (COMPARE, 'threshold-test'),
    (technology.ADVANCE, 'advance-entry'),
    (technology.ACQUIRE, 'acquisition-entry'),
    (technology.OWNERSHIP_STORED, 'ownership-write'),
    (ACQUIRE_RETURN, 'acquisition-return'),
    (ADVANCE_RETURN, 'advance-return'),
    (LABS_ZEROED, 'labs-reset'),
    (technology.SELECT, 'selection-entry'),
    (SELECT_RETURN, 'selection-return'),
    (RESEARCH_RETURN, 'research-return'),
)
CALLS = {RESEARCH_RETURN: RESEARCH, ADVANCE_RETURN: technology.ADVANCE,
         ACQUIRE_RETURN: technology.ACQUIRE, SELECT_RETURN: technology.SELECT, 0x005BEA52: 0x005BE6B0}


class CompletionObserver(technology.TechnologyObserver):
    def arm(self, request):
        if (request != 0 or self.word(debug.CURRENT_TURN) != 6 or self.read(0x00400000, 2) != b'MZ'
                or self.read(technology.HUMAN_PLAYERS, 1) != b'\x02'):
            raise RuntimeError('Original technology completion observer armed outside MY2106')
        for ret, target in CALLS.items():
            call = self.read(ret - 5, 5)
            if call[0] != 0xE8 or ret + struct.unpack_from('<i', call, 1)[0] != target:
                raise RuntimeError('Original research call target disagreed with its verified return edge')
        if self.read(COMPARE, 8) != b'\x39\x87\xa8\xcd\x96\x00\x7c\x5c':
            raise RuntimeError('Original research threshold comparison did not match its expected instruction')
        store = technology.OWNERSHIP_STORED
        expected = b'\x88\x99' + struct.pack('<I', technology.TECH_OWNERS)
        if self.read(store - 6, 6) != expected:
            raise RuntimeError('Original technology ownership store did not match its declared table')
        hooks = (RESEARCH, 0, 0, 0, 0, 1)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original research completion watch failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.frames = []
        self.step = 0
        # The shared debugger loop uses the field as its armed flag.
        self.unit_position = True
        self.emit('ready')

    def enter_frame(self, ctx, ret):
        actual, faction = struct.unpack('<Ii', self.read(ctx.Esp, 8))
        if (actual, faction) != (ret, UNIVERSITY):
            raise RuntimeError('Original University research call stack did not match its declared edge')
        self.frames.append((ret, ctx.Esp + 4))

    def leave_frame(self, ctx):
        if not self.frames or self.frames.pop() != (ctx.Eip, ctx.Esp):
            raise RuntimeError('Original University research return missed its saved edge or stack')

    def research_entry(self, ctx):
        self.enter_frame(ctx, RESEARCH_RETURN)
        base_id = self.word(CURRENT_BASE)
        address = BASE_TABLE + base_id * BASE_STRIDE
        if not 0 <= base_id < self.word(BASE_COUNT) <= 512 or self.word(CURRENT_BASE_POINTER) != address:
            raise RuntimeError('Original University current base ID and pointer disagreed')
        x, y, owner = struct.unpack('<hhB', self.read(address, 5))
        if owner != UNIVERSITY:
            raise RuntimeError('Original research labs came from a different base owner')
        return dict(contribution=self.word(ctx.Esp + 8), x=x, y=y)

    def handle_step(self, ctx, state):
        ip = ctx.Eip
        if ip == RESEARCH:
            return self.research_entry(ctx)
        if ip == COMPARE:
            if (ctx.Esi, ctx.Edi + 0x0096CDA8) != (UNIVERSITY, technology.FACTION_RESEARCH):
                raise RuntimeError('Original labs comparison addressed the wrong faction record')
            return dict(required=c.c_int32(ctx.Eax).value)
        if ip == technology.ADVANCE:
            self.enter_frame(ctx, ADVANCE_RETURN)
        elif ip == technology.ACQUIRE:
            self.enter_frame(ctx, ACQUIRE_RETURN)
            item, source, share = struct.unpack('<iii', self.read(ctx.Esp + 8, 12))
            if (item, source, share) != (PLANETARY_NETWORKS, 0, 0) or item in state['owned']:
                raise RuntimeError('Original research acquisition arguments did not match its target')
            self.before_owners = self.read(technology.TECH_OWNERS, technology.TECH_COUNT)
            return dict(tech=item)
        elif ip == technology.OWNERSHIP_STORED:
            if (ctx.Ebp, ctx.Ecx, ctx.Edi) != (self.frames[-1][1] - 8, PLANETARY_NETWORKS, UNIVERSITY):
                raise RuntimeError('Original research ownership write missed its faction, row or stack')
            after = self.read(technology.TECH_OWNERS, technology.TECH_COUNT)
            expected = bytearray(self.before_owners)
            expected[PLANETARY_NETWORKS] |= 1 << UNIVERSITY
            if after != expected or (ctx.Ebx & 255) != after[PLANETARY_NETWORKS]:
                raise RuntimeError('Original research ownership write changed unexpected technology or faction bits')
            return dict(tech=PLANETARY_NETWORKS)
        elif ip == technology.SELECT:
            self.enter_frame(ctx, SELECT_RETURN)
        elif ip in (ACQUIRE_RETURN, ADVANCE_RETURN, SELECT_RETURN, RESEARCH_RETURN):
            self.leave_frame(ctx)
            if ip == ACQUIRE_RETURN:
                return dict(tech=PLANETARY_NETWORKS)
            if ip in (ADVANCE_RETURN, SELECT_RETURN):
                return dict(result=c.c_int32(ctx.Eax).value)
        return {}

    def observe_hit(self):
        ctx = self.context()
        if self.step >= len(COURSE) or ctx.Dr6 & 15 != 1 or ctx.Eip != COURSE[self.step][0]:
            raise RuntimeError('Unexpected original research completion event')
        # Other factions reach the same research entry before the University.
        if self.step != 0 or self.word(ctx.Esp + 4) == UNIVERSITY:
            state = self.state()
            if (state['turn'], state['active']) != (6, UNIVERSITY):
                raise RuntimeError('Original research completion escaped the University MY2106 turn')
            _, kind = COURSE[self.step]
            self.emit(kind, **state, **self.handle_step(ctx, state))
            self.step += 1
            if self.step < len(COURSE):
                ctx.Dr0 = COURSE[self.step][0]
            else:
                ctx.Dr0 = ctx.Dr7 = 0
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if self.step != len(COURSE):
            raise RuntimeError('Original research did not reach every declared completion phase')
        super().restore()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for operand in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(operand, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        CompletionObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
