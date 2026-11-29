"""Observe two original Probe action entries, actor slots and the Centauri Ecology ownership write."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import probe_infiltration_win as probe

turn = probe.turn
OWNERSHIP_BYTE = 0x009A6670 + 6
WATCHES = 0x01D00055


class TheftObserver(probe.ProbeObserver):
    def arm(self, slot):
        unit = self.unit(slot)
        if (self.word(turn.CURRENT_TURN) != 1 or self.read(0x00400000, 2) != b'MZ'
                or self.word(probe.UNIT_COUNT) != 8 or self.status() != [24, 24]
                or self.read(OWNERSHIP_BYTE, 1) != b'\x02'
                or (slot, unit['owner'], unit['prototype_id'], unit['x'], unit['y']) != (2, 2, 6, 19, 69)):
            raise RuntimeError('Original theft observer armed outside the declared Hive Probe context')
        position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        hooks = (probe.PROBE, position, OWNERSHIP_BYTE, probe.VEH_KILL, 0, WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != WATCHES:
                raise RuntimeError('Original theft watchpoints failed hardware readback')
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = position
        self.slot = slot
        self.emit('ready')

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {
            'turn': self.word(turn.CURRENT_TURN),
            'active': self.word(turn.ACTIVE_FACTION),
            'unit_count': self.word(probe.UNIT_COUNT),
            'centauri_ecology_owner_mask': self.read(OWNERSHIP_BYTE, 1)[0],
        }
        if hit == 1 and ctx.Eip == probe.PROBE:
            slot, city, actor, flag = struct.unpack('<4i', self.read(ctx.Esp + 4, 16))
            self.emit('probe-entry', actor=self.unit(slot), base_slot=city, target_vehicle_slot=actor,
                      call_flag=flag, **common)
        elif hit == 2:
            self.emit('tracked-slot-coordinate-write', actor=self.unit(self.slot), **common)
        elif hit == 4:
            self.emit('centauri-ecology-ownership-write', **common)
        elif hit == 8 and ctx.Eip == probe.VEH_KILL:
            self.emit('vehicle-removal-entry', actor=self.unit(self.word(ctx.Esp + 4)), **common)
        else:
            raise RuntimeError('Original theft observer received an unexpected hardware event')
        ctx.EFlags |= turn.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = turn.CONTEXT_CONTROL_DEBUG
        turn.ensure(self.api.Wow64SetThreadContext(self.info.thread, turn.c.byref(ctx)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('executable', 'events', 'arm', 'stop'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if (args.executable.stat().st_size != turn.EXECUTABLE_SIZE
            or hashlib.sha256(args.executable.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256):
        raise RuntimeError('Unsupported original executable fingerprint')
    with args.events.open('x', buffering=1, encoding='utf-8') as log:
        TheftObserver(log).run(args.executable, args.arm, args.stop)


if __name__ == '__main__':
    main()
