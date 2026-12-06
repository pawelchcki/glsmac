"""Measure veh_avail for a supplied design, faction, rules and base shoreline."""

import struct

from original import _integer
from protocol import ProtocolError, _fields
from unicorn_runtime import ProbeError


VEH_AVAIL, IS_COAST = 0x5BA910, 0x4E49D0
TILES, BASE = 0x700000, 0x97D040
BOUNDS = {"slot": (0, 511), "faction": (0, 7), "obsolete": (0, 255), "tech": (-2, 88),
          "tech_owners": (0, 255), "prereq_a": (-2, 87), "prereq_b": (-2, 87),
          "weapon": (0, 25), "armor": (0, 13), "ability_bits": (0, 0xFFFFFFFF),
          "plan": (0, 15), "triad": (0, 2), "sea_tiles": (0, 0xFFFFFFFF),
          "base_x": (0, 7), "base_y": (0, 7)}
BOOLS = ("active", "expansion", "no_colonies", "use_base", "flat")


def validate(d):
    _fields(d, {*BOUNDS, *BOOLS, "operation"})
    if d["operation"] != "design":
        raise ProtocolError("expected design availability")
    for key, (low, high) in BOUNDS.items():
        _integer(d[key], low, high, key)
    if any(type(d[key]) is not bool for key in BOOLS):
        raise ProtocolError("expected boolean design controls")
    if (d["base_x"] + d["base_y"]) % 2:
        raise ProtocolError("base requires a staggered-grid coordinate")
    return d


def observe(rt, d):
    design = bytearray(52)
    chassis = 3
    struct.pack_into("<IBBB", design, 32, d["ability_bits"], chassis, d["weapon"], d["armor"])
    design[42], design[44], design[48] = d["plan"], d["obsolete"], int(d["active"])
    struct.pack_into("<h", design, 50, d["tech"])
    rt.write(0x9AB868 + 52 * d["slot"], bytes(design))
    rt.write(0x94A379 + 144 * chassis, bytes([d["triad"]]))
    rt.write(0x9A6488, struct.pack("<I", d["expansion"]))
    rt.write(0x9A649C, struct.pack("<I", 0x400000 if d["no_colonies"] else 0))
    if 0 <= d["tech"] <= 87:
        rt.write(0x94F37C + 44 * d["tech"], struct.pack("<ii", d["prereq_a"], d["prereq_b"]))
        rt.write(0x9A6670 + d["tech"], bytes([d["tech_owners"]]))

    coast = None
    if d["use_base"]:
        rt.write(0x949870, struct.pack("<ii", 8, 8))
        rt.write(0x68FAF0, struct.pack("<i", 4))
        rt.write(0x94988C, struct.pack("<i", d["flat"]))
        rt.write(0x94A30C, struct.pack("<I", TILES))
        tiles = bytearray(32 * 44)
        for i in range(32):
            tiles[44 * i] = 0x40 if d["sea_tiles"] & (1 << i) else 0x60
        rt.write(TILES, bytes(tiles))
        rt.write(BASE, struct.pack("<hhB", d["base_x"], d["base_y"], d["faction"]))
        coast = rt.cdecl(IS_COAST, d["base_x"], d["base_y"], 0)
    available = rt.cdecl(VEH_AVAIL, d["slot"], d["faction"], 0 if d["use_base"] else -1)
    if available not in (0, 1):
        raise ProbeError("veh_avail returned a non-predicate value")
    return {"available": bool(available), "coast_index": coast}
