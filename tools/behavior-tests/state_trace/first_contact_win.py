"""Watch the original first encounter and both directed contact writes."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as turn


ENCOUNTER = 0x0055E370
COMMUNICATE = 0x0054FFD0
STATUS_BASE = 0x0096C9F8
FACTION_STRIDE = 0x20CC
GAIAN_TO_HIVE = STATUS_BASE + FACTION_STRIDE + 2 * 4
HIVE_TO_GAIAN = STATUS_BASE + 2 * FACTION_STRIDE + 4
EXECUTE_AND_STATUS_WRITES = 0xDD000055


class ContactObserver(turn.Observer):
    def pairs(self):
        return list(struct.unpack("<I", self.read(address, 4))[0] for address in (GAIAN_TO_HIVE, HIVE_TO_GAIAN))

    def arm(self, slot):
        if (slot != 0 or self.word(turn.CURRENT_TURN) != 1 or self.read(0x00400000, 2) != b"MZ"
                or self.pairs() != [0, 0] or struct.unpack("<hh", self.read(turn.UNIT_TABLE, 4)) != (19, 67)
                or struct.unpack("<hh", self.read(turn.UNIT_TABLE + turn.UNIT_STRIDE, 4)) != (19, 71)):
            raise RuntimeError("Original encounter observer armed outside the hidden Hive fixture")
        hooks = (ENCOUNTER, COMMUNICATE, GAIAN_TO_HIVE, HIVE_TO_GAIAN, 0, EXECUTE_AND_STATUS_WRITES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != EXECUTE_AND_STATUS_WRITES:
                raise RuntimeError("Original first-contact watchpoints failed hardware readback")
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = turn.UNIT_TABLE
        self.emit("ready")

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {"turn": self.word(turn.CURRENT_TURN), "active": self.word(turn.ACTIVE_FACTION),
                  "pair_status": self.pairs()}
        if hit == 1:
            observer, peer, x, y, tower, native = struct.unpack("<6i", self.read(ctx.Esp + 4, 24))
            self.emit("encounter", observer=observer, peer=peer, x=x, y=y,
                      fungal_tower=tower, native_unit=native, **common)
        elif hit == 2:
            speaker, peer, option = struct.unpack("<3i", self.read(ctx.Esp + 4, 12))
            self.emit("communicate", speaker=speaker, peer=peer, option=option, **common)
        elif hit in (4, 8):
            direction = [1, 2] if hit == 4 else [2, 1]
            self.emit("contact-status-write", direction=direction, **common)
        else:
            raise RuntimeError("Original first-contact observer received an unexpected hardware event")
        ctx.EFlags |= turn.RESUME_FLAG
        ctx.Dr6 = 0
        ctx.flags = turn.CONTEXT_CONTROL_DEBUG
        turn.ensure(self.api.Wow64SetThreadContext(self.info.thread, turn.c.byref(ctx)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("executable", "events", "arm", "stop"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    executable = args.executable
    if (executable.stat().st_size != turn.EXECUTABLE_SIZE
            or hashlib.sha256(executable.read_bytes()).hexdigest() != turn.EXECUTABLE_SHA256):
        raise RuntimeError("Unsupported original executable fingerprint")
    with args.events.open("x", buffering=1, encoding="utf-8") as output:
        ContactObserver(output).run(executable, args.arm, args.stop)


if __name__ == "__main__":
    main()
