"""Observe the original University Social Psych threshold and native ownership write."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_research_completion_win as completion


technology, debug = completion.technology, completion.debug
SOCIAL_PSYCH, WATCH_TURN = 4, 11
UNIVERSITY_BASE = (12, 8)
BEFORE, AFTER = [0, 2, 3], [0, 2, 3, 4]


class SocialCompletionObserver(completion.CompletionObserver):
    def arm(self, request):
        state = self.state()
        if ((request, state['turn'], state['target'], state['accumulated'], state['owned'])
                != (0, WATCH_TURN, SOCIAL_PSYCH, 9, BEFORE)
                or self.read(0x00400000, 2) != b'MZ' or self.read(technology.HUMAN_PLAYERS, 1) != b'\x02'):
            raise RuntimeError('Original Social Psych observer armed outside the declared University research state')
        for returned, target in completion.CALLS.items():
            call = self.read(returned - 5, 5)
            if call[0] != 0xE8 or returned + struct.unpack_from('<i', call, 1)[0] != target:
                raise RuntimeError('Original Social Psych call target disagreed with its verified return')
        if self.read(completion.COMPARE, 8) != b'\x39\x87\xa8\xcd\x96\x00\x7c\x5c':
            raise RuntimeError('Original Social Psych lab comparison did not match its verified instruction')
        store = technology.OWNERSHIP_STORED
        expected = b'\x88\x99' + struct.pack('<I', technology.TECH_OWNERS)
        if self.read(store - 6, 6) != expected:
            raise RuntimeError('Original Social Psych technology store does not target the verified ownership table')
        hooks = (completion.RESEARCH, 0, 0, 0, 0, 1)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            after = self.registers(self.context())
            if after[:4] != hooks[:4] or after[5] != hooks[5]:
                raise RuntimeError('Original Social Psych hardware watch failed exact readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.frames = []
        self.step = 0
        self.unit_position = True
        self.emit('ready')

    def research_entry(self, ctx):
        entry = super().research_entry(ctx)
        if (self.word(completion.CURRENT_BASE), entry['x'], entry['y']) != (2, *UNIVERSITY_BASE):
            raise RuntimeError('Original Social Psych contribution came from another University city')
        return entry

    def handle_step(self, ctx, state):
        ip = ctx.Eip
        if ip == technology.ACQUIRE:
            self.enter_frame(ctx, completion.ACQUIRE_RETURN)
            identity, source, share = struct.unpack('<iii', self.read(ctx.Esp + 8, 12))
            if (identity, source, share) != (SOCIAL_PSYCH, 0, 0) or state['owned'] != BEFORE:
                raise RuntimeError('Original Social Psych award missed its verified acquisition inputs')
            self.before_owners = self.read(technology.TECH_OWNERS, technology.TECH_COUNT)
            return {'tech': identity}
        if ip == technology.OWNERSHIP_STORED:
            if ((ctx.Ebp, ctx.Ecx, ctx.Edi) != (self.frames[-1][1] - 8, SOCIAL_PSYCH, completion.UNIVERSITY)
                    or state['owned'] != AFTER):
                raise RuntimeError('Original Social Psych award lost its ownership slot, row or stack')
            expected = bytearray(self.before_owners)
            expected[SOCIAL_PSYCH] |= 1 << completion.UNIVERSITY
            if (self.read(technology.TECH_OWNERS, technology.TECH_COUNT) != expected
                    or ctx.Ebx & 255 != expected[SOCIAL_PSYCH]):
                raise RuntimeError('Original Social Psych award changed unrelated technology ownership')
            return {'tech': SOCIAL_PSYCH}
        if ip == completion.ACQUIRE_RETURN:
            self.leave_frame(ctx)
            return {'tech': SOCIAL_PSYCH}
        return super().handle_step(ctx, state)

    def observe_hit(self):
        ctx = self.context()
        if self.step >= len(completion.COURSE) or ctx.Dr6 & 15 != 1 or ctx.Eip != completion.COURSE[self.step][0]:
            raise RuntimeError('Unexpected original Social Psych completion transition')
        if self.step != 0 or self.word(ctx.Esp + 4) == completion.UNIVERSITY:
            state = self.state()
            if (state['turn'], state['active']) != (WATCH_TURN, completion.UNIVERSITY):
                raise RuntimeError('Original Social Psych completion escaped its declared University turn')
            _, kind = completion.COURSE[self.step]
            self.emit(kind, **state, **self.handle_step(ctx, state))
            self.step += 1
            if self.step < len(completion.COURSE):
                ctx.Dr0 = completion.COURSE[self.step][0]
            else:
                ctx.Dr0 = ctx.Dr7 = 0
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for operand in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(operand, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        SocialCompletionObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
