"""Observe original Probe entry, Hive mineral writes, and vehicle removal."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import probe_infiltration_win as probe


turn = probe.turn
TARGET_BASE = 1
HIVE_BASE = 0x0097D040 + 308 * TARGET_BASE
MINERALS = HIVE_BASE + 64
MIRROR = HIVE_BASE + 156
EXECUTE_AND_STOCK_WRITES = 0x0DD00055


class SabotageObserver(probe.ProbeObserver):
    def stocks(self):
        return [self.word(address) for address in (MINERALS, MIRROR)]

    def arm(self, slot):
        unit = self.unit(slot)
        if (self.word(turn.CURRENT_TURN) != 1 or self.read(0x00400000, 2) != b"MZ" or self.status() != [0, 0]
                or self.stocks()[0] != 5 or struct.unpack("<hhB", self.read(HIVE_BASE, 5)) != (1, 3, 2)
                or (slot, unit["owner"], unit["prototype_id"], unit["x"], unit["y"]) != (1, 1, 6, 1, 5)):
            raise RuntimeError("Original sabotage observer armed outside the declared encounter")
        hooks = (probe.PROBE, MINERALS, MIRROR, probe.VEH_KILL, 0, EXECUTE_AND_STOCK_WRITES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            context = self.context()
            self.previous_registers = self.registers(context)
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != EXECUTE_AND_STOCK_WRITES:
                raise RuntimeError("Original sabotage watchpoints failed hardware readback")
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        self.emit("ready")

    def active_agent(self, slot):
        unit = self.unit(slot)
        address = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE + 45
        return {**unit, "sabotage_target_id": self.read(address, 1)[0]}

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {"turn": self.word(turn.CURRENT_TURN), "active": self.word(turn.ACTIVE_FACTION),
                  "unit_count": self.word(probe.UNIT_COUNT), "stocks": self.stocks()}
        if hit == 1:
            slot, base, target, toggle = struct.unpack("<4i", self.read(ctx.Esp + 4, 16))
            self.emit("probe", unit=self.active_agent(slot), target_base=base, target_vehicle=target, toggle=toggle,
                      **common)
        elif hit in (2, 4):
            self.emit("stock-write", field="minerals" if hit == 2 else "mineral_mirror",
                      unit=self.active_agent(1), **common)
        elif hit == 8:
            self.emit("vehicle-remove", unit=self.active_agent(self.word(ctx.Esp + 4)), **common)
        else:
            raise RuntimeError("Original sabotage observer received an unexpected hardware event")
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
        SabotageObserver(output).run(args.executable, args.arm, args.stop)


if __name__ == "__main__":
    main()
