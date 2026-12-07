"""Observe the cost of one adjacent step on a synthetic staggered map."""

import struct

from original import ABS, FACTION_STRIDE, OriginalOracle, _integer
from protocol import ProtocolError, _fields
from world_rules.trace_runner import run

ALGORITHM = "world.movement_step_cost.v1"
FUNCTIONS = {ALGORITHM: ("hex_cost", 0x593510, 0x59382F)}
DEPENDENCIES = ((ABS, 0x644F45), (0x5BF1F0, 0x5BF310), (0x5C13B0, 0x5C1532))
ITEMS = {"base": 1, "road": 4, "tube": 8, "fungus": 32, "river": 128, "forest": 0x200000}
STEPS = {"east": ((2, 2), (4, 2)), "diagonal": ((2, 2), (3, 3)),
         "seam": ((0, 2), (7, 3)), "north": ((2, 2), (2, 0))}
TRIADS = (0, 0, 0, 1, 1, 2, 2, 2, 2)


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported movement algorithm")
    data = case["input"]
    _fields(data, {"source", "destination", "chassis", "chassis_speed", "unit_slot",
                   "faction", "offense", "plan", "planet", "xeno_owner", "antigrav",
                   "toggle", "step", "road_rate"})
    for key, low, high in (("chassis", 0, 8), ("chassis_speed", 1, 8), ("unit_slot", 0, 63),
                           ("faction", 0, 7), ("offense", -1, 127), ("plan", 0, 12),
                           ("planet", -4, 4), ("xeno_owner", -1, 7), ("road_rate", 1, 12)):
        _integer(data[key], low, high, key)
    if type(data["step"]) is not str or data["step"] not in STEPS:
        raise ProtocolError("unknown step")
    for key in ("antigrav", "toggle"):
        if type(data[key]) is not bool:
            raise ProtocolError(f"{key} must be boolean")
    for tile in (data["source"], data["destination"]):
        _fields(tile, {"altitude", "rockiness", "items"})
        _integer(tile["altitude"], 0, 7, "altitude")
        _integer(tile["rockiness"], 0, 2, "rockiness")
        items = tile["items"]
        if (not isinstance(items, list) or not all(type(x) is str and x in ITEMS for x in items)
                or len(set(items)) != len(items)):
            raise ProtocolError("expected distinct supported tile items")


def observe(oracle, case):
    d = case["input"]
    src, dst = STEPS[d["step"]]
    chassis, slot = d["chassis"], d["unit_slot"]
    tiles = bytearray(44 * 16)
    for (x, y), tile in ((src, d["source"]), (dst, d["destination"])):
        offset = 44 * (4 * y + x // 2)
        tiles[offset] = tile["altitude"] << 5
        tiles[offset + 5] = tile["rockiness"] << 6
        struct.pack_into("<I", tiles, offset + 8, sum(ITEMS[item] for item in tile["items"]))
    unit = bytearray(11)
    struct.pack_into("<I", unit, 0, 0x400 if d["antigrav"] else 0)
    unit[4:8] = bytes([chassis, 0, 0, 1])
    unit[10] = d["plan"]
    fixture = OriginalOracle.map_fixture({"width": 8}) + (
        (0x94A30C, struct.pack("<I", 0x9F0000)), (0x9F0000, bytes(tiles)),
        (0x9AB888 + 52 * slot, bytes(unit)),
        (0x94A378 + 144 * chassis, bytes((d["chassis_speed"], TRIADS[chassis]))),
        (0x94AE68, bytes((d["offense"] & 255, 0, 0))),
        (0x949738, struct.pack("<i", d["road_rate"])),
        (0x96CC74 + FACTION_STRIDE * d["faction"], struct.pack("<i", d["planet"])),
        (0x9A6534, struct.pack("<i", -1 if d["xeno_owner"] == -1 else 0)),
        (0x97D044, bytes((max(0, d["xeno_owner"]),))),
    )
    cost = oracle.execute(ALGORITHM, (slot, d["faction"], *src, *dst, int(d["toggle"])), fixture,
                          function=FUNCTIONS[ALGORITHM], dependencies=DEPENDENCIES)
    return {"movement_subunits": cost}


if __name__ == "__main__":
    raise SystemExit(run(__file__, FUNCTIONS, validate_case, observe))
