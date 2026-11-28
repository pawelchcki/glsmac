"""Observe the original rival Colony Pod's founding round with hardware breakpoints."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as turn


ACTION_BUILD = 0x004C96E0
BASE_INIT = 0x004E4B80
VEH_KILL = 0x005C08C0
BASE_COUNT = 0x009A64CC
UNIT_COUNT = 0x009A64C8
EXECUTE_WATCHES = 0x55


class FoundingObserver(turn.Observer):
    def unit(self, slot):
        if not 0 <= slot < self.word(UNIT_COUNT):
            raise RuntimeError("Original founding call addressed an invalid vehicle slot")
        raw = self.read(turn.UNIT_TABLE + slot * turn.UNIT_STRIDE, turn.UNIT_STRIDE)
        x, y = struct.unpack_from("<hh", raw)
        return {"slot": slot, "x": x, "y": y, "owner": raw[turn.UNIT_OWNER_OFFSET],
                "prototype_id": struct.unpack_from("<h", raw, 10)[0],
                "home_native_slot": struct.unpack_from("<h", raw, 46)[0]}

    def arm(self, slot):
        unit = self.unit(slot)
        if (self.word(turn.CURRENT_TURN) != 3 or self.word(BASE_COUNT) != 7
                or self.read(0x00400000, 2) != b"MZ"
                or (unit["owner"], unit["prototype_id"], unit["x"], unit["y"]) != (2, 0, 8, 68)):
            raise RuntimeError("Original founding watcher armed outside the declared Hive Pod fixture")
        hooks = (turn.ENEMY_TURN, ACTION_BUILD, BASE_INIT, VEH_KILL, 0, EXECUTE_WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != EXECUTE_WATCHES:
                raise RuntimeError("Original founding hardware watchpoint readback differed")
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        self.emit("ready")

    def observe_hit(self):
        ctx = self.context()
        hits = ctx.Dr6 & 15
        common = {"turn": self.word(turn.CURRENT_TURN), "active": self.word(turn.ACTIVE_FACTION),
                  "base_count": self.word(BASE_COUNT), "unit_count": self.word(UNIT_COUNT)}
        if hits == 1:
            self.emit("enemy-turn", faction=self.word(ctx.Esp + 4), **common)
        elif hits in (2, 8):
            kind = "colony-build" if hits == 2 else "vehicle-remove"
            self.emit(kind, **self.unit(self.word(ctx.Esp + 4)), **common)
        elif hits == 4:
            owner, x, y = struct.unpack("<iii", self.read(ctx.Esp + 4, 12))
            self.emit("base-create", x=x, y=y, owner=owner, **common)
        else:
            raise RuntimeError("Original founding observer received an unexpected hardware event")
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
        FoundingObserver(output).run(executable, args.arm, args.stop)


if __name__ == "__main__":
    main()
