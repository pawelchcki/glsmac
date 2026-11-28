"""Observe the original Pirate Sea Former’s Kelp Farm assignment and work."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_rival_former_win as former


debug = former.debug
OWNER = 7
WATCH_START = 1
WATCH_END = 4
START_TILE = (2, 76)
WORK_TILE = (2, 78)
SEA_FORMER = 4
ACTION = 0
ORDER = 4
FIRST_ROUND_WRITES = {
    0x00560AED: ('navigation-order-write', 'Eax', b'\xc6\x80', 24),
    0x004CB44E: ('arrival-order-clear', 'Eax', b'\xc6\x80', 0),
    0x00572C9D: ('planning-order-clear', 'Edx', b'\xc6\x82', 0),
    0x00573636: ('ai-assignment', 'Esi', b'\xc6\x86', ORDER),
}


class KelpObserver(former.FormerObserver):
    def arm(self, slot):
        if (self.word(debug.CURRENT_TURN) != WATCH_START or self.read(former.HUMAN_MASK, 1) != b'\x02'
                or self.read(0x00400000, 2) != b'MZ' or self.word(former.TILE_HALF_WIDTH) != 20
                or self.word(former.TILE_COUNT) != 1600):
            raise RuntimeError('Original Kelp observer armed outside the declared Pirate fixture')
        self.slot = slot
        self.offset = slot * debug.UNIT_STRIDE
        self.tile_base = self.word(former.TILE_POINTER)
        initial = self.unit()
        if (initial['x'], initial['y'], initial['order'], initial['work'], initial['items']) != (*START_TILE, 0, 0, 0x101003):
            raise RuntimeError('Original Kelp observer requires the source-granted idle Sea Former at its ocean base')
        edges = ((former.ENEMY_VEH_RETURN, former.ENEMY_VEH), (former.ENEMY_MOVE_RETURN, former.ENEMY_MOVE),
                 (former.TERRAFORM_RETURN, former.TERRAFORM))
        for ret, target in edges:
            call = self.read(ret - 5, 5)
            if call[0] != 0xE8 or ret + struct.unpack_from('<i', call, 1)[0] != target:
                raise RuntimeError('Original Kelp caller instruction changed')
        for address, (_, _, instruction) in former.WRITERS.items():
            if self.read(address - len(instruction), len(instruction)) != instruction:
                raise RuntimeError('Original Kelp order store changed')
        for address, (_, _, opcode, order) in FIRST_ROUND_WRITES.items():
            instruction = opcode + struct.pack('<I', former.ORDER_FIELD) + bytes([order])
            if self.read(address - len(instruction), len(instruction)) != instruction:
                raise RuntimeError('Original Sea Former initial order store changed')
        hooks = (former.ENEMY_VEH, former.ENEMY_MOVE_RETURN, former.TERRAFORM, 0, 0, former.EXECUTION_WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original Kelp watches failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.vehicle_stack = None
        self.work_stack = None
        self.move_returned = False
        self.unit_position = True
        self.emit('ready')

    def unit(self):
        if not 0 <= self.slot < self.word(former.UNIT_COUNT) <= 2048 or not self.tile_base or self.word(former.TILE_POINTER) != self.tile_base:
            raise RuntimeError('Original Kelp unit slot or map storage changed')
        raw = self.read(debug.UNIT_TABLE + self.offset, debug.UNIT_STRIDE)
        x, y = struct.unpack_from('<hh', raw)
        design = struct.unpack_from('<h', raw, 10)[0]
        owner = raw[debug.UNIT_OWNER_OFFSET]
        if (owner, design) != (OWNER, SEA_FORMER) or (x, y) not in (START_TILE, WORK_TILE):
            raise RuntimeError('Original Kelp action drifted from its declared owner, design or tile')
        items = struct.unpack('<I', self.read(self.tile_base + 44 * (y * 20 + x // 2) + 8, 4))[0]
        return dict(slot=self.slot, owner=owner, design=design, x=x, y=y, order=raw[17], work=raw[37],
                    spent=raw[40], items=items, home=struct.unpack_from('<h', raw, 46)[0])

    def sample(self):
        turn, active = self.word(debug.CURRENT_TURN), self.word(debug.ACTIVE_FACTION)
        if not WATCH_START <= turn <= WATCH_END or active != OWNER:
            raise RuntimeError('Original Kelp event escaped the declared Pirate turn')
        return dict(turn=turn, active=active, **self.unit())

    def order_write(self, ctx):
        writer = FIRST_ROUND_WRITES.get(ctx.Eip)
        if writer is None:
            return super().order_write(ctx)
        kind, register, _, order = writer
        state = self.sample()
        if (self.vehicle_stack is None or self.work_stack is not None or getattr(ctx, register) != self.offset
                or (state['turn'], state['order']) != (WATCH_START, order)
                or self.move_returned != (kind == 'arrival-order-clear')):
            raise RuntimeError('Original Sea Former initial order store escaped its verified action or field')
        self.emit(kind, **state)

    def terraform_edge(self, ctx):
        if ctx.Eip == former.TERRAFORM:
            ret, slot, action, mode = struct.unpack('<Iiii', self.read(ctx.Esp, 16))
            if slot != self.slot:
                return
            state = self.sample()
            if (self.vehicle_stack is None or not self.move_returned or self.work_stack is not None
                    or (state['x'], state['y']) != WORK_TILE
                    or (ret, action, mode, state['order']) != (former.TERRAFORM_RETURN, ACTION, 1, ORDER)):
                raise RuntimeError('Original Kelp work did not match the verified owned order and caller')
            self.work_stack = ctx.Esp + 4
            ctx.Dr2 = former.TERRAFORM_RETURN
            self.emit('terraform-entry', action=action, mode=mode, **state)
        elif ctx.Eip == former.TERRAFORM_RETURN and self.work_stack == ctx.Esp:
            self.emit('terraform-return', action=ACTION, result=c.c_int32(ctx.Eax).value, **self.sample())
            self.work_stack = None
            ctx.Dr2 = former.TERRAFORM
        else:
            raise RuntimeError('Original Kelp work missed its matching return')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for operand in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(operand, type=Path)
    args = parser.parse_args()
    exe = args.executable
    if exe.stat().st_size != debug.EXECUTABLE_SIZE or hashlib.sha256(exe.read_bytes()).hexdigest() != debug.EXECUTABLE_SHA256:
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as output:
        KelpObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
