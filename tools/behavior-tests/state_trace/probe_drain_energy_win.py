"""Observe original Probe Team entry, both energy writes and unit removal."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import probe_infiltration_win as probe


turn = probe.turn
ENERGY = 0x0096CC00
GAIAN_ENERGY, HIVE_ENERGY = (ENERGY + slot * probe.STRIDE for slot in (1, 2))
EXECUTE_AND_ENERGY_WRITES = 0x0DD00055


class DrainObserver(probe.ProbeObserver):
    def energy(self):
        return [self.word(address) for address in (GAIAN_ENERGY, HIVE_ENERGY)]

    def arm(self, slot):
        unit = self.unit(slot)
        if (self.word(turn.CURRENT_TURN) != 1 or self.read(0x00400000, 2) != b"MZ" or self.energy() != [11, 10]
                or (slot, unit["owner"], unit["prototype_id"], unit["x"], unit["y"]) != (1, 1, 6, 1, 5)):
            raise RuntimeError("Original energy observer armed outside its declared Probe Team fixture")
        hooks = (probe.PROBE, GAIAN_ENERGY, HIVE_ENERGY, probe.VEH_KILL, 0, EXECUTE_AND_ENERGY_WRITES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != EXECUTE_AND_ENERGY_WRITES:
                raise RuntimeError("Original Probe Team credit watchpoints could not be read back")
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        self.emit("ready")

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {"turn": self.word(turn.CURRENT_TURN), "active": self.word(turn.ACTIVE_FACTION),
                  "unit_count": self.word(probe.UNIT_COUNT), "energy": self.energy()}
        if hit == 1:
            slot, base, target, toggle = struct.unpack("<4i", self.read(ctx.Esp + 4, 16))
            self.emit("probe", unit=self.unit(slot), target_base=base, target_vehicle=target, toggle=toggle, **common)
        elif hit in (2, 4):
            self.emit("energy-write", owner=1 if hit == 2 else 2, unit=self.unit(1), **common)
        elif hit == 8:
            self.emit("vehicle-remove", unit=self.unit(self.word(ctx.Esp + 4)), **common)
        else:
            raise RuntimeError("Original energy observer received an unexpected hardware event")
        ctx.EFlags |= turn.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = turn.CONTEXT_CONTROL_DEBUG
        turn.ensure(self.api.Wow64SetThreadContext(self.info.thread, turn.c.byref(ctx)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("executable", "events", "arm", "stop"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if (args.executable.stat().st_size != turn.EXECUTABLE_SIZE
            or hashlib.sha256(args.executable.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256):
        raise RuntimeError("Unsupported original executable fingerprint")
    with args.events.open("x", buffering=1, encoding="utf-8") as output:
        DrainObserver(output).run(args.executable, args.arm, args.stop)


if __name__ == "__main__":
    main()
