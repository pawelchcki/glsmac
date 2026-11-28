"""Observe the original University Applied Physics threshold and ownership write."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_research_completion_win as completion


technology, debug = completion.technology, completion.debug
APPLIED_PHYSICS = 3
UNIVERSITY_BASE = (12, 8)


class PhysicsCompletionObserver(completion.CompletionObserver):
    def arm(self, request):
        state = self.state()
        if (state['turn'], state['accumulated'], state['target'], state['owned']) != (6, 9, APPLIED_PHYSICS, [0, 2]):
            raise RuntimeError('Original Applied Physics completion lost the declared University research entry state')
        super().arm(request)

    def research_entry(self, ctx):
        entry = super().research_entry(ctx)
        if (self.word(completion.CURRENT_BASE), entry['x'], entry['y']) != (2, *UNIVERSITY_BASE):
            raise RuntimeError('Original Applied Physics labs came from another active University base')
        return entry

    def handle_step(self, ctx, state):
        ip = ctx.Eip
        if ip == technology.ACQUIRE:
            self.enter_frame(ctx, completion.ACQUIRE_RETURN)
            identity, source, share = struct.unpack('<iii', self.read(ctx.Esp + 8, 12))
            if (identity, source, share) != (APPLIED_PHYSICS, 0, 0) or identity in state['owned']:
                raise RuntimeError('Original Applied Physics award does not match its verified acquisition inputs')
            self.before_owners = self.read(technology.TECH_OWNERS, technology.TECH_COUNT)
            return {'tech': identity}
        if ip == technology.OWNERSHIP_STORED:
            if ((ctx.Ebp, ctx.Ecx, ctx.Edi) != (self.frames[-1][1] - 8, APPLIED_PHYSICS, completion.UNIVERSITY)
                    or state['owned'] != [0, 2, 3]):
                raise RuntimeError('Original Applied Physics ownership write disagreed with its slot, row or stack')
            expected = bytearray(self.before_owners)
            expected[APPLIED_PHYSICS] |= 1 << completion.UNIVERSITY
            if (self.read(technology.TECH_OWNERS, technology.TECH_COUNT) != expected
                    or ctx.Ebx & 255 != expected[APPLIED_PHYSICS]):
                raise RuntimeError('Original Applied Physics award changed unrelated technology ownership')
            return {'tech': APPLIED_PHYSICS}
        if ip == completion.ACQUIRE_RETURN:
            self.leave_frame(ctx)
            return {'tech': APPLIED_PHYSICS}
        return super().handle_step(ctx, state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for operand in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(operand, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        PhysicsCompletionObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
