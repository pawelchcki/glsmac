"""Observe original Probe Team mission entry, infiltration and removal."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as turn


PROBE = 0x0059F120
REPORT_INTEL = 0x004ACBD0
VEH_KILL = 0x005C08C0
UNIT_COUNT = 0x009A64C8
STATUS = 0x0096C9F8
STRIDE = 0x20CC
GAIAN_TO_HIVE = STATUS + STRIDE + 8
HIVE_TO_GAIAN = STATUS + 2 * STRIDE + 4
EXECUTE_AND_STATUS_WRITE = 0x0D000055


class ProbeObserver(turn.Observer):
    def status(self):
        return [struct.unpack("<I", self.read(address, 4))[0] for address in (GAIAN_TO_HIVE, HIVE_TO_GAIAN)]

    def unit(self, slot):
        if not 0 <= slot < self.word(UNIT_COUNT):
            raise RuntimeError("Original probe observer encountered an invalid vehicle slot")
        record = self.read(turn.UNIT_TABLE + slot * turn.UNIT_STRIDE, turn.UNIT_STRIDE)
        x, y = struct.unpack_from("<hh", record)
        return {"slot": slot, "owner": record[14], "x": x, "y": y,
                "prototype_id": struct.unpack_from("<h", record, 10)[0], "mission_id": record[44]}

    def arm(self, slot):
        probe = self.unit(slot)
        if (self.word(turn.CURRENT_TURN) != 1 or self.read(0x00400000, 2) != b"MZ" or self.status() != [0, 0]
                or (slot, probe["owner"], probe["prototype_id"], probe["x"], probe["y"]) != (1, 1, 6, 1, 5)):
            raise RuntimeError("Original probe observer armed outside the declared encounter")
        hooks = (PROBE, REPORT_INTEL, GAIAN_TO_HIVE, VEH_KILL, 0, EXECUTE_AND_STATUS_WRITE)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != EXECUTE_AND_STATUS_WRITE:
                raise RuntimeError("Original probe watchpoint hardware readback differed")
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        self.emit("ready")

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {"turn": self.word(turn.CURRENT_TURN), "active": self.word(turn.ACTIVE_FACTION),
                  "unit_count": self.word(UNIT_COUNT), "pair_status": self.status()}
        if hit == 1:
            slot, base, target, toggle = struct.unpack("<4i", self.read(ctx.Esp + 4, 16))
            self.emit("probe", unit=self.unit(slot), target_base=base, target_vehicle=target, toggle=toggle, **common)
        elif hit == 2:
            self.emit("intelligence-report", peer=self.word(ctx.Esp + 4), **common)
        elif hit == 4:
            self.emit("infiltration-status-write", direction=[1, 2], **common)
        elif hit == 8:
            self.emit("vehicle-remove", unit=self.unit(self.word(ctx.Esp + 4)), **common)
        else:
            raise RuntimeError("Original probe observer received an unexpected hardware event")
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
        ProbeObserver(output).run(args.executable, args.arm, args.stop)


if __name__ == "__main__":
    main()
