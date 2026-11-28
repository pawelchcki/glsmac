"""Read original University technology call boundaries and ownership writes."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_turn_order_win as debug


UNIVERSITY = 3
ADVANCE = 0x005BE530
ACQUIRE = 0x005BB000
SELECT = 0x005BE380
OWNERSHIP_STORED = 0x005BB47C
TECH_OWNERS = 0x009A6670
TECH_COUNT = 89
FACTION_RESEARCH = 0x0096CDA8 + UNIVERSITY * 0x20CC
FACTION_FREE_SELECTIONS = 0x00946F24 + UNIVERSITY * 0x59C
HUMAN_PLAYERS = 0x009A64E8
ENTRY_WATCHES = 0x15
RETURN_WATCH = 0x40
SITES = {
    (ACQUIRE, 0x005B29D5): 'setup-player',
    (ADVANCE, 0x005271EE): 'production-phase',
    (SELECT, 0x005BE5E6): 'tech-advance',
    (ACQUIRE, 0x005BE608): 'tech-advance',
    (SELECT, 0x005BEB62): 'tech-research',
}
KINDS = {ACQUIRE: 'acquisition', ADVANCE: 'advance', SELECT: 'selection'}


class Frame(NamedTuple):
    kind: str
    source: str
    return_address: int
    return_stack: int
    tech: int | None
    previous_owners: bytes


class TechnologyObserver(debug.Observer):
    def state(self, ownership=None):
        if ownership is None:
            ownership = self.read(TECH_OWNERS, TECH_COUNT)
        accumulated, target = struct.unpack('<ii', self.read(FACTION_RESEARCH, 8))
        return dict(turn=self.word(debug.CURRENT_TURN), active=self.word(debug.ACTIVE_FACTION),
                    accumulated=accumulated, target=target,
                    owned=[i for i, mask in enumerate(ownership) if mask & (1 << UNIVERSITY)])

    def arm(self, request):
        if request != 0 or self.word(debug.CURRENT_TURN) != 0 or self.read(0x00400000, 2) != b'MZ':
            raise RuntimeError('Original AI technology observer armed outside the pre-confirmation fixture')
        for target, ret in SITES:
            call = self.read(ret - 5, 5)
            if call[0] != 0xE8 or ret + struct.unpack_from('<i', call, 1)[0] != target:
                raise RuntimeError('Original technology call target disagreed with its verified return edge')
        if self.read(OWNERSHIP_STORED - 6, 6) != b'\x88\x99' + struct.pack('<I', TECH_OWNERS):
            raise RuntimeError('Original technology ownership write did not match the declared table')
        hooks = (ACQUIRE, ADVANCE, SELECT, 0, 0, ENTRY_WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original AI technology watchpoints failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.frames = []
        self.ownership_written = False
        # The inherited event loop uses this field as its armed flag.
        self.unit_position = True
        self.emit('ready')

    def enter(self, ctx):
        ret, faction = struct.unpack('<Ii', self.read(ctx.Esp, 8))
        if faction != UNIVERSITY:
            return
        site = SITES.get((ctx.Eip, ret))
        if site is None:
            raise RuntimeError('Unexpected original University technology call site')
        state = self.state()
        expected = {'setup-player': (0, 0), 'production-phase': (1, UNIVERSITY),
                    'tech-advance': (1, UNIVERSITY), 'tech-research': (2, UNIVERSITY)}
        if (state['turn'], state['active']) != expected[site]:
            raise RuntimeError('Original University technology call escaped the declared phase')
        if site != 'setup-player' and self.read(HUMAN_PLAYERS, 1) != b'\x02':
            raise RuntimeError('Original University technology observer lost the lone human Gaian control')
        parent = self.frames[-1].kind if self.frames else None
        if parent != ('advance' if site == 'tech-advance' else None):
            raise RuntimeError('Original technology call did not match the expected invocation nesting')
        kind = KINDS[ctx.Eip]
        extras = {}
        tech = None
        owners = b''
        if kind == 'acquisition':
            tech, other, share = struct.unpack('<iii', self.read(ctx.Esp + 8, 12))
            owners = self.read(TECH_OWNERS, TECH_COUNT)
            if not 0 <= tech < TECH_COUNT or other != 0 or share != 0 or tech in state['owned']:
                raise RuntimeError('Original University acquisition arguments conflicted with its initial ownership')
            extras.update(tech=tech, other_faction=other, share=share)
            self.ownership_written = False
            ctx.Dr1 = OWNERSHIP_STORED
        elif kind == 'advance':
            extras['free_selection_count'] = self.word(FACTION_FREE_SELECTIONS)
        self.frames.append(Frame(kind, site, ret, ctx.Esp + 4, tech, owners))
        ctx.Dr3 = ret
        ctx.Dr7 |= RETURN_WATCH
        self.emit(f'{kind}-entry', source=site, **state, **extras)

    def ownership_write(self, ctx):
        frame = self.frames[-1] if self.frames else None
        if (frame is None or frame.kind != 'acquisition' or self.ownership_written
                or (ctx.Ebp, ctx.Ecx, ctx.Edi) != (frame.return_stack - 8, frame.tech, UNIVERSITY)):
            raise RuntimeError('Original technology ownership write lost its acquisition stack or arguments')
        ownership = self.read(TECH_OWNERS, TECH_COUNT)
        expected = bytearray(frame.previous_owners)
        expected[frame.tech] |= 1 << UNIVERSITY
        if ownership != expected or (ctx.Ebx & 255) != ownership[frame.tech]:
            raise RuntimeError('Original technology ownership write changed unexpected faction or technology bits')
        self.ownership_written = True
        self.emit('ownership-write', source=frame.source, tech=frame.tech, **self.state(ownership))

    def leave(self, ctx):
        if not self.frames:
            raise RuntimeError('Original technology observer received an unmatched return')
        frame = self.frames.pop()
        if (ctx.Eip, ctx.Esp) != (frame.return_address, frame.return_stack):
            raise RuntimeError('Original technology return missed its saved return edge or stack')
        state = self.state()
        extras = {}
        if frame.kind == 'acquisition':
            if not self.ownership_written or frame.tech not in state['owned']:
                raise RuntimeError('Original technology acquisition returned before the verified ownership write')
            ctx.Dr1 = ADVANCE
            extras['tech'] = frame.tech
        else:
            extras['result'] = c.c_int32(ctx.Eax).value
        self.emit(f'{frame.kind}-return', source=frame.source, **state, **extras)
        if self.frames:
            ctx.Dr3 = self.frames[-1].return_address
        else:
            ctx.Dr3 = 0
            ctx.Dr7 &= ~RETURN_WATCH

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if (hit, ctx.Eip) in {(1, ACQUIRE), (2, ADVANCE), (4, SELECT)}:
            self.enter(ctx)
        elif hit == 2 and ctx.Eip == OWNERSHIP_STORED:
            self.ownership_write(ctx)
        elif hit == 8:
            self.leave(ctx)
        else:
            raise RuntimeError('Original AI technology observer received an unexpected hardware event')
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if self.frames:
            raise RuntimeError('Original technology observation ended inside a tracked call')
        super().restore()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('executable', type=Path)
    parser.add_argument('events', type=Path)
    parser.add_argument('arm', type=Path)
    parser.add_argument('stop', type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        TechnologyObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
