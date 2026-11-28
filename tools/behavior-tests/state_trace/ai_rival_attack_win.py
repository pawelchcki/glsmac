"""Observe the original Hive's ordinary attack round with hardware breakpoints."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as turn


BATTLE_FIGHT_2 = 0x00506AF0
BATTLE_COMPUTE = 0x00501DA0
VEH_KILL = 0x005C08C0
UNIT_COUNT = 0x009A64C8
BASE_COUNT = 0x009A64CC
EXECUTE_WATCHES = 0x55


class AttackObserver(turn.Observer):
    def unit(self, slot):
        if not 0 <= slot < self.word(UNIT_COUNT):
            return {"slot": slot}
        row = self.read(turn.UNIT_TABLE + slot * turn.UNIT_STRIDE, turn.UNIT_STRIDE)
        x, y = struct.unpack_from("<hh", row)
        return {"slot": slot, "x": x, "y": y, "owner": row[14], "damage": row[16],
                "order": row[17], "prototype_id": struct.unpack_from("<h", row, 10)[0], "morale": row[36]}

    def arm(self, slot):
        attacker, defender = self.unit(slot), self.unit(0)
        if (self.word(turn.CURRENT_TURN) != 1 or self.word(UNIT_COUNT) != 7 or self.word(BASE_COUNT) != 7
                or self.read(0x00400000, 2) != b"MZ"
                or (attacker["owner"], attacker["prototype_id"], attacker["x"], attacker["y"]) != (2, 2, 1, 5)
                or (defender["owner"], defender["prototype_id"], defender["x"], defender["y"], defender["damage"])
                != (1, 2, 2, 6, 6)):
            raise RuntimeError("Original attack observer armed outside the staged Scout Patrol encounter")
        hooks = (turn.ENEMY_TURN, BATTLE_FIGHT_2, BATTLE_COMPUTE, VEH_KILL, 0, EXECUTE_WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != EXECUTE_WATCHES:
                raise RuntimeError("Original attack watchpoints failed hardware register readback")
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = turn.UNIT_TABLE + slot * turn.UNIT_STRIDE
        self.emit("ready")

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {"turn": self.word(turn.CURRENT_TURN), "active": self.word(turn.ACTIVE_FACTION),
                  "unit_count": self.word(UNIT_COUNT), "base_count": self.word(BASE_COUNT)}
        if hit == 1:
            self.emit("enemy-turn", faction=self.word(ctx.Esp + 4), **common)
        elif hit == 2:
            slot, offset, x, y, table_offset, option = struct.unpack("<6i", self.read(ctx.Esp + 4, 24))
            self.emit("battle-fight", attacker=self.unit(slot), target=[x, y], offset=offset,
                      table_offset=table_offset, option=option, **common)
        elif hit == 4:
            attacker, defender = struct.unpack("<ii", self.read(ctx.Esp + 4, 8))
            self.emit("battle-compute", attacker=self.unit(attacker), defender=self.unit(defender),
                      combat_type=self.word(ctx.Esp + 20), **common)
        elif hit == 8:
            self.emit("vehicle-remove", unit=self.unit(self.word(ctx.Esp + 4)), **common)
        else:
            raise RuntimeError("Original attack observer received an unexpected hardware event")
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
        AttackObserver(output).run(executable, args.arm, args.stop)


if __name__ == "__main__":
    main()
