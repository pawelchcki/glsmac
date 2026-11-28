"""Observe original AI Former order writes and the original terraforming call."""

import argparse
import ctypes as c
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_turn_order_win as debug


ENEMY_VEH = 0x00579240
ENEMY_VEH_RETURN = 0x00579708
ENEMY_MOVE = 0x0056B5B0
ENEMY_MOVE_RETURN = 0x00579367
TERRAFORM = 0x004C9B00
TERRAFORM_RETURN = 0x004CF76B
UNIT_COUNT = 0x009A64C8
TILE_POINTER = 0x0094A30C
TILE_HALF_WIDTH = 0x0068FAF0
TILE_COUNT = 0x00949884
HUMAN_MASK = 0x009A64E8
OWNER = 2
FORMERS = 1
WATCH_START = 3
WATCH_END = 6
WORK_TILE = (1, 1)
WORK_ACTION = 4
ORDER = WORK_ACTION + 4
EXECUTION_WATCHES = 0x15
ORDER_WRITE_WATCH = 0x10000055
ORDER_FIELD = debug.UNIT_TABLE + 17
WRITERS = {
    0x005737A1: ('ai-assignment', 'Esi', b'\x88\x96' + struct.pack('<I', ORDER_FIELD)),
    0x004C9BF3: ('work-order-write', 'Edi', b'\x88\x87' + struct.pack('<I', ORDER_FIELD)),
    0x004CA08F: ('work-order-clear', 'Eax', b'\xc6\x80' + struct.pack('<I', ORDER_FIELD) + b'\x00'),
}


class FormerObserver(debug.Observer):
    def arm(self, slot):
        if (self.word(debug.CURRENT_TURN) != WATCH_START or self.read(HUMAN_MASK, 1) != b'\x02'
                or self.read(0x00400000, 2) != b'MZ' or self.word(TILE_HALF_WIDTH) != 20
                or self.word(TILE_COUNT) != 1600):
            raise RuntimeError('Original Former observer armed outside the declared Hive source fixture')
        self.slot = slot
        self.offset = slot * debug.UNIT_STRIDE
        self.tile_base = self.word(TILE_POINTER)
        initial = self.unit()
        if (initial['x'], initial['y']) != WORK_TILE or (initial['order'], initial['work']) != (0, 0):
            raise RuntimeError('Original Hive Former did not begin at the declared idle tile')
        for ret, target in ((ENEMY_VEH_RETURN, ENEMY_VEH), (ENEMY_MOVE_RETURN, ENEMY_MOVE), (TERRAFORM_RETURN, TERRAFORM)):
            call = self.read(ret - 5, 5)
            if call[0] != 0xE8 or ret + struct.unpack_from('<i', call, 1)[0] != target:
                raise RuntimeError('Original Former caller instruction did not match the observed path')
        for address, (_, _, instruction) in WRITERS.items():
            if self.read(address - len(instruction), len(instruction)) != instruction:
                raise RuntimeError('Original Former order store did not match the verified unit field')
        hooks = (ENEMY_VEH, ENEMY_MOVE_RETURN, TERRAFORM, 0, 0, EXECUTION_WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != hooks[5]:
                raise RuntimeError('Original Former watchpoints failed hardware readback')
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.vehicle_stack = None
        self.work_stack = None
        self.move_returned = False
        # The inherited event loop uses this field as its armed flag.
        self.unit_position = True
        self.emit('ready')

    def unit(self):
        if not 0 <= self.slot < self.word(UNIT_COUNT) <= 2048 or not self.tile_base or self.word(TILE_POINTER) != self.tile_base:
            raise RuntimeError('Original Former unit slot or map tile allocation changed')
        raw = self.read(debug.UNIT_TABLE + self.offset, debug.UNIT_STRIDE)
        x, y = struct.unpack_from('<hh', raw)
        design = struct.unpack_from('<h', raw, 10)[0]
        owner = raw[debug.UNIT_OWNER_OFFSET]
        if (owner, design) != (OWNER, FORMERS) or (x, y) != WORK_TILE:
            raise RuntimeError('Original Former event lost its owner, design or observed tile')
        items = struct.unpack('<I', self.read(self.tile_base + 44 * (y * 20 + x // 2) + 8, 4))[0]
        return dict(slot=self.slot, owner=owner, design=design, x=x, y=y, order=raw[17], work=raw[37],
                    spent=raw[40], items=items, home=struct.unpack_from('<h', raw, 46)[0])

    def sample(self):
        turn, active = self.word(debug.CURRENT_TURN), self.word(debug.ACTIVE_FACTION)
        if not WATCH_START <= turn <= WATCH_END or active != OWNER:
            raise RuntimeError('Original work event escaped the declared active Hive turn')
        return dict(turn=turn, active=active, **self.unit())

    def vehicle_edge(self, ctx):
        if ctx.Eip == ENEMY_VEH:
            ret, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            if slot != self.slot:
                return
            if self.vehicle_stack is not None or ret != ENEMY_VEH_RETURN:
                raise RuntimeError('Original Former action did not belong to enemy_turn')
            self.vehicle_stack = ctx.Esp + 4
            self.move_returned = False
            ctx.Dr0 = ENEMY_VEH_RETURN
            ctx.Dr3 = ORDER_FIELD + self.offset
            ctx.Dr7 = ORDER_WRITE_WATCH
            self.emit('unit-action-entry', **self.sample())
        elif ctx.Eip == ENEMY_VEH_RETURN and self.vehicle_stack == ctx.Esp and self.work_stack is None:
            self.emit('unit-action-return', **self.sample())
            self.vehicle_stack = None
            ctx.Dr0, ctx.Dr3, ctx.Dr7 = ENEMY_VEH, 0, EXECUTION_WATCHES
        else:
            raise RuntimeError('Original Former action missed its verified stack or return edge')

    def terraform_edge(self, ctx):
        if ctx.Eip == TERRAFORM:
            ret, slot, action, mode = struct.unpack('<Iiii', self.read(ctx.Esp, 16))
            if slot != self.slot:
                return
            state = self.sample()
            if (self.vehicle_stack is None or not self.move_returned or self.work_stack is not None
                    or (ret, action, mode, state['order']) != (TERRAFORM_RETURN, WORK_ACTION, 1, ORDER)):
                raise RuntimeError('Original Former terrain work did not match the selected AI order and caller')
            self.work_stack = ctx.Esp + 4
            ctx.Dr2 = TERRAFORM_RETURN
            self.emit('terraform-entry', action=action, mode=mode, **state)
        elif ctx.Eip == TERRAFORM_RETURN and self.work_stack == ctx.Esp:
            self.emit('terraform-return', action=WORK_ACTION, result=c.c_int32(ctx.Eax).value, **self.sample())
            self.work_stack = None
            ctx.Dr2 = TERRAFORM
        else:
            raise RuntimeError('Original Former terrain work missed its matching return')

    def order_write(self, ctx):
        writer = WRITERS.get(ctx.Eip)
        if writer is None or self.vehicle_stack is None:
            raise RuntimeError('Original Former order write escaped its verified original action')
        kind, register, _ = writer
        if (getattr(ctx, register) != self.offset
                or ((kind == 'ai-assignment') != (self.work_stack is None and not self.move_returned))):
            raise RuntimeError('Original work order write missed its exact original slot or semantic phase')
        self.emit(kind, **self.sample())

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        if hit == 1:
            self.vehicle_edge(ctx)
        elif hit == 2 and ctx.Eip == ENEMY_MOVE_RETURN:
            if self.vehicle_stack is not None:
                self.move_returned = True
                self.emit('enemy-move-return', **self.sample())
        elif hit == 4:
            self.terraform_edge(ctx)
        elif hit == 8:
            self.order_write(ctx)
        else:
            raise RuntimeError('Unexpected original AI Former hardware event')
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, c.byref(ctx)))

    def restore(self):
        if self.vehicle_stack is not None or self.work_stack is not None:
            raise RuntimeError('Original Former observer stopped inside a traced action')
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
        FormerObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
