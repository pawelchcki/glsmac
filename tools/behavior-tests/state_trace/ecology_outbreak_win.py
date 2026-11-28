"""Watch original ecology upkeep and its nested neutral-unit creation calls."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as turn
import ecology_bloom_win as bloom


CREATE_UNIT = 0x005C03D0
CREATE_RETURNS = {0x004F7148, 0x004F740C, 0x004F7501}
EXECUTION_WATCHES = 0x55


class OutbreakObserver(bloom.EcologyObserver):
    def __init__(self, output, directory):
        super().__init__(output, directory)
        self.birth = None

    def check_call(self, return_edge, expected_target):
        code = self.read(return_edge - 5, 5)
        if code[0] != 0xE8 or return_edge + struct.unpack_from('<i', code, 1)[0] != expected_target:
            raise RuntimeError('Original ecology call no longer matches its loaded return edge')

    def arm(self, slot):
        if (slot != 0 or struct.unpack('<hhB', self.read(bloom.BASE_TABLE, 5)) != (19, 67, 1)
                or self.word(turn.CURRENT_TURN) != 1 or self.word(bloom.UNIT_COUNT) != 7 or self.word(bloom.BASE_COUNT) != 7):
            raise RuntimeError('Original outbreak observer armed outside the declared first-city world')
        self.check_call(bloom.ECOLOGY_RETURN, bloom.ECOLOGY_ENTRY)
        for return_edge in CREATE_RETURNS:
            self.check_call(return_edge, CREATE_UNIT)
        hooks = (bloom.ECOLOGY_ENTRY, bloom.ECOLOGY_RETURN, turn.ENEMY_TURN, CREATE_UNIT, 0, EXECUTION_WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != EXECUTION_WATCHES:
                raise RuntimeError('Original outbreak hardware watchpoint readback changed')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = True
        self.emit('ready')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit != 8:
            if self.birth is not None:
                raise RuntimeError('Original ecology left a nested unit creation call without its paired return')
            super().observe_hit()
            return
        turn_number, active = self.word(turn.CURRENT_TURN), self.word(turn.ACTIVE_FACTION)
        unit_count, base_count = self.word(bloom.UNIT_COUNT), self.word(bloom.BASE_COUNT)
        context = {'turn': turn_number, 'active': active, 'unit_count': unit_count, 'base_count': base_count}
        if self.stack is not None and not self.completed:
            if (turn_number, active) != (2, 1) or self.word(bloom.CURRENT_BASE) != bloom.BASE_TABLE:
                raise RuntimeError('Original wildlife creation escaped the watched city ecology call')
            if self.birth is None:
                returned, prototype, owner, x, y = struct.unpack('<I4i', self.read(ctx.Esp, 20))
                if (returned not in CREATE_RETURNS or owner != 0 or not 0 <= prototype < 64
                        or not (0 <= x < 40 and 0 <= y < 80 and (x + y) % 2 == 0)):
                    raise RuntimeError('Original wildlife creation had an unexpected caller, owner or tile')
                self.birth = (returned, ctx.Esp + 4, prototype, owner, x, y)
                self.emit('wildlife-entry', prototype_id=prototype, owner=owner, x=x, y=y, **context)
                ctx.Dr3 = returned
            else:
                returned, stack, prototype, owner, x, y = self.birth
                if (ctx.Eip, ctx.Esp) != (returned, stack):
                    raise RuntimeError('Original wildlife creation missed its verified return stack')
                slot = struct.unpack('<i', struct.pack('<I', ctx.Eax))[0]
                if not 0 <= slot < unit_count:
                    raise RuntimeError('Original wildlife creation did not return a live unit slot')
                row = self.read(turn.UNIT_TABLE + slot * turn.UNIT_STRIDE, turn.UNIT_STRIDE)
                if ((row[14], struct.unpack_from('<h', row, 10)[0], *struct.unpack_from('<hh', row))
                        != (owner, prototype, x, y)):
                    raise RuntimeError('Original wildlife record did not match the actual creation arguments')
                self.emit('wildlife-return', slot=slot, prototype_id=prototype, owner=owner, x=x, y=y,
                          morale=row[36], damage=row[16], **context)
                self.birth = None
                ctx.Dr3 = CREATE_UNIT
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
        OutbreakObserver(output, args.events.parent).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
