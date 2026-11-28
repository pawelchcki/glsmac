"""Watch native writes to the original starting tiles during a map reply."""

import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_turn_order_win as turn


MAP_TILE_POINTER = 0x0094A30C
MAP_RECORD_BYTES = 44
CELL_VISIBILITY = 4
TRADED_MAPS = 0x0096CBAC
FACTION_STRIDE = 0x20CC
TRADE_WATCHES = 0x00110005
KNOWN_TILES = ((19, 67), (1, 3))


class MapTradeObserver(turn.Observer):
    def __init__(self, output):
        super().__init__(output)
        self.visibility = []

    def masks(self):
        return [self.read(address, 1)[0] for address in self.visibility]

    def arm(self, slot):
        base = struct.unpack("<I", self.read(MAP_TILE_POINTER, 4))[0]
        self.visibility = [base + MAP_RECORD_BYTES * (20 * y + x // 2) + CELL_VISIBILITY for x, y in KNOWN_TILES]
        if (not base or slot != 0 or self.word(turn.CURRENT_TURN) != 1 or self.read(0x00400000, 2) != b"MZ"
                or self.masks() != [2, 4]):
            raise RuntimeError("Original map trade watcher armed outside its declared visibility fixture")
        hooks = (*self.visibility, 0, 0, 0, TRADE_WATCHES)
        turn.ensure(self.api.SuspendThread(self.info.thread) != 0xFFFFFFFF)
        try:
            self.previous_registers = self.registers(self.context())
            self.replace_registers(hooks)
            actual = self.registers(self.context())
            if actual[:4] != hooks[:4] or actual[5] != TRADE_WATCHES:
                raise RuntimeError("Original map trade hardware watchpoint readback differs")
        finally:
            turn.ensure(self.api.ResumeThread(self.info.thread) != 0xFFFFFFFF)
        self.unit_position = turn.UNIT_TABLE
        self.emit("ready")

    def observe_hit(self):
        ctx = self.context()
        hit = ctx.Dr6 & 15
        common = {"turn": self.word(turn.CURRENT_TURN), "active": self.word(turn.ACTIVE_FACTION),
                  "tile_masks": self.masks(),
                  "traded_maps": [self.word(TRADED_MAPS + owner * FACTION_STRIDE) for owner in (1, 2)]}
        if hit not in (1, 2):
            raise RuntimeError("Original map trade observer received an unexpected hardware event")
        tile = KNOWN_TILES[0 if hit == 1 else 1]
        self.emit("tile-visibility-write", tile=list(tile), **common)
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
        MapTradeObserver(output).run(args.executable, args.arm, args.stop)


if __name__ == "__main__":
    main()
