"""Observe each original starting rival unit's action and coordinate writes."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_turn_order_win as debug


ENEMY_VEHICLE = 0x00579240
ENEMY_VEHICLE_RETURN = 0x00579708
UNIT_COUNT = 0x009A64C8
HUMAN_MASK = 0x009A64E8
EXECUTION_WATCHES = 0x15
WRITES = {
    0x005C0058: ('lift-x', b'\x66\x89\x86', 0),
    0x005C005F: ('lift-y', b'\x66\x89\x86', 2),
    0x005C00BC: ('drop-x', b'\x66\x89\x9e', 0),
    0x005C00C3: ('drop-y', b'\x66\x89\xbe', 2),
}
RIVALS = range(2, 8)


class MovementObserver(debug.Observer):
    @staticmethod
    def address(slot):
        return debug.UNIT_TABLE + slot * debug.UNIT_STRIDE

    def unit(self, slot):
        if not 0 <= slot < self.word(UNIT_COUNT) == 7:
            raise RuntimeError('Original rival movement unit slot or opening inventory changed')
        raw = self.read(self.address(slot), debug.UNIT_STRIDE)
        x, y = struct.unpack_from('<hh', raw)
        return dict(slot=slot, owner=raw[debug.UNIT_OWNER_OFFSET], design=struct.unpack_from('<h', raw, 10)[0],
                    x=x, y=y, order=raw[17], spent=raw[40])

    def arm(self, request):
        if (request != 0 or self.word(debug.CURRENT_TURN) != 1 or self.word(UNIT_COUNT) != 7
                or self.read(0x00400000, 2) != b'MZ' or self.read(HUMAN_MASK, 1) != b'\x02'):
            raise RuntimeError('Original rival movement observer armed outside the declared opening')
        units = [self.unit(slot) for slot in range(7)]
        self.starting = {unit['owner']: (unit['slot'], unit['design']) for unit in units}
        if set(self.starting) != set(range(1, 8)):
            raise RuntimeError('Original rival movement requires exactly one starting unit per faction')
        call = self.read(ENEMY_VEHICLE_RETURN - 5, 5)
        if call[0] != 0xE8 or ENEMY_VEHICLE_RETURN + struct.unpack_from('<i', call, 1)[0] != ENEMY_VEHICLE:
            raise RuntimeError('Original enemy_turn call does not target enemy_veh')
        for after, (_, opcode, offset) in WRITES.items():
            instruction = opcode + struct.pack('<I', debug.UNIT_TABLE + offset)
            if self.read(after - len(instruction), len(instruction)) != instruction:
                raise RuntimeError('Original rival coordinate write missed its verified vehicle table')
        hooks = (debug.FACTION_UPKEEP, debug.ENEMY_TURN, ENEMY_VEHICLE, 0, 0, EXECUTION_WATCHES)
        debug.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            self.check_registers(hooks)
        finally:
            debug.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.watched_owner = None
        self.enemy_faction = None
        self.vehicle_call = None
        # The shared debugger loop uses this field as its armed flag.
        self.unit_position = True
        self.emit('ready')

    def check_registers(self, expected):
        actual = self.registers(self.context())
        if actual[:4] != expected[:4] or actual[5] != expected[5]:
            raise RuntimeError('Original rival movement watchpoints failed hardware readback')

    def watched_unit(self, common):
        owner = self.watched_owner
        if owner is None or (common['turn'], common['active']) != (1, owner):
            raise RuntimeError('Original coordinate or action event escaped its watched faction turn')
        slot, design = self.starting[owner]
        unit = self.unit(slot)
        if (unit['owner'], unit['design']) != (owner, design):
            raise RuntimeError('Original rival movement lost the tracked vehicle owner or design')
        return unit

    def phase(self, ctx, hit, common):
        faction = self.word(ctx.Esp + 4)
        if self.vehicle_call is not None or faction != common['active']:
            raise RuntimeError('Original phase argument or pending action differed from the active faction')
        if hit == 1 and ctx.Eip == debug.FACTION_UPKEEP:
            self.watched_owner = faction if faction in RIVALS else None
            self.enemy_faction = None
            if self.watched_owner is None:
                ctx.Dr3, ctx.Dr7 = 0, EXECUTION_WATCHES
            else:
                unit = self.watched_unit(common)
                ctx.Dr3, ctx.Dr7 = self.address(unit['slot']), debug.EXEC_AND_WRITE_WATCHES
            self.emit('faction-upkeep', faction=faction, **common)
        elif hit == 2 and ctx.Eip == debug.ENEMY_TURN:
            self.enemy_faction = faction
            self.emit('enemy-turn', faction=faction, **common)
        else:
            raise RuntimeError('Unexpected original rival phase instruction')

    def vehicle_edge(self, ctx, common):
        unit = self.watched_unit(common)
        if self.enemy_faction != unit['owner']:
            raise RuntimeError('Original unit action did not belong to its enemy_turn invocation')
        if ctx.Eip == ENEMY_VEHICLE:
            caller, slot = struct.unpack('<Ii', self.read(ctx.Esp, 8))
            if self.vehicle_call is not None or (caller, slot) != (ENEMY_VEHICLE_RETURN, unit['slot']):
                raise RuntimeError('Original enemy_veh caller or vehicle argument changed')
            self.vehicle_call = (slot, ctx.Esp + 4)
            ctx.Dr2 = ENEMY_VEHICLE_RETURN
            self.emit('unit-action-entry', **common, **unit)
        elif ctx.Eip == ENEMY_VEHICLE_RETURN:
            if self.vehicle_call != (unit['slot'], ctx.Esp):
                raise RuntimeError('Original enemy_veh return missed its saved stack or tracked unit')
            self.vehicle_call = None
            ctx.Dr2 = ENEMY_VEHICLE
            self.emit('unit-action-return', **common, **unit)
        else:
            raise RuntimeError('Unexpected original unit action instruction')

    def position_write(self, ctx, common):
        unit = self.watched_unit(common)
        writer = WRITES.get(ctx.Eip)
        if (writer is None or self.vehicle_call is None or self.vehicle_call[0] != unit['slot']
                or ctx.Esi != debug.UNIT_STRIDE * unit['slot']):
            raise RuntimeError('Original rival positioning write missed its routine, action or vehicle slot')
        self.emit('position-write', write=writer[0], **common, **unit)

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {'turn': self.word(debug.CURRENT_TURN), 'active': self.word(debug.ACTIVE_FACTION)}
        if hit in (1, 2):
            self.phase(ctx, hit, common)
        elif hit == 4:
            self.vehicle_edge(ctx, common)
        elif hit == 8:
            self.position_write(ctx, common)
        else:
            raise RuntimeError('Unexpected original rival movement hardware event')
        ctx.Dr6 = 0
        ctx.EFlags |= debug.RESUME_FLAG
        ctx.flags = debug.CONTEXT_CONTROL_DEBUG
        debug.ensure(self.api.Wow64SetThreadContext(self.info.thread, debug.c.byref(ctx)))
        if hit in (1, 4):
            self.check_registers(self.registers(ctx))

    def restore(self):
        if self.vehicle_call is not None:
            raise RuntimeError('Original rival movement trace ended inside a watched action')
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
        MovementObserver(output).run(exe, args.arm, args.stop)


if __name__ == '__main__':
    main()
