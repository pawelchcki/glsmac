"""Measure the original AI decision on a proposed whole-fleet design upgrade."""

import struct

from ai_mapgen.runner import boolean, fields, integer
from ai_strategy.world import BASE, FACTION_STRIDE, put, words
from protocol import ProtocolError

ALGORITHM = "ai_strategy.fleet_upgrade.v1"
ENTRY = 0x4EFE80
ENTRIES = {ALGORITHM: ENTRY}
DESIGNS, VEHICLES = 0x9AB868, 0x952828
BOUNDS = {"faction": (1, 7), "credits": (0, 10000), "human_credits": (0, 10000),
          "human_rank": (0, 7), "difficulty": (0, 5), "count": (0, 4), "rows": (0, 15),
          "power": (0, 1), "tech": (0, 1), "morale": (0, 6)}
SWITCHES = ("defender", "prototyped", "source_trained", "target_trained", "nano_factory",
            "source_predefined")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported upgrade decision")
    d = case["input"]
    fields(d, (*BOUNDS, *SWITCHES))
    for key, (low, high) in BOUNDS.items():
        integer(d[key], low, high, key)
    for key in SWITCHES:
        boolean(d[key], key)
    return d


def vehicle(rt, slot):
    address = VEHICLES + 52 * slot
    unit, = struct.unpack("<h", rt.read(address + 10, 2))
    return {"owner": rt.read(address + 14, 1)[0], "design": unit,
            "morale": rt.read(address + 36, 1)[0]}


def observe(rt, algorithm, d):
    actor = d["faction"]
    rival = actor % 7 + 1
    old = 1 if d["source_predefined"] else 64 * actor + 1
    new = 64 * actor + 2
    put(rt, 0x9A64C0, 0, d["difficulty"], d["count"] + 2, 2)
    put(rt, 0x9A650C, rival, rival)
    put(rt, 0x939284, rival)
    rt.write(0x9A64E8, bytes([1 << rival]))
    put(rt, 0x9A656C, 0 if d["nano_factory"] else -1)
    put(rt, 0x96C9E4 + FACTION_STRIDE * rival, d["human_rank"])
    put(rt, 0x96CC00 + FACTION_STRIDE * rival, d["human_credits"])
    put(rt, 0x96CC00 + FACTION_STRIDE * actor, d["credits"])
    put(rt, 0x96CDC4 + FACTION_STRIDE * actor, d["tech"], 0, d["power"])
    put(rt, 0x946F58 + actor * 0x59C, 0, 0)
    # Both use the same weapon, armor and chassis. Only the submitted design's
    # stored rows, prototype status, plan and trained ability are varied.
    for design, trained, flags in ((old, d["source_trained"], 5),
                                   (new, d["target_trained"], 5 if d["prototyped"] else 1)):
        row = bytearray(52)
        struct.pack_into("<I", row, 32, 0x4000 if trained else 0)
        row[39] = 1
        row[41] = d["rows"] if design == new else 1
        row[42] = 2 if design == new and d["defender"] else 0
        struct.pack_into("<Hh", row, 48, flags, -1)
        rt.write(DESIGNS + design * 52, bytes(row))
    rt.write(0x94A378, b"\x01")
    rt.write(0x94AE6B, b"\x01")
    rt.write(0x94F282, b"\x01")
    roster = [(actor, old)] * d["count"] + [(actor, new), (rival, old)]
    for slot, (owner, design) in enumerate(roster):
        row = bytearray(52)
        struct.pack_into("<h", row, 10, design)
        row[14], row[36] = owner, d["morale"]
        rt.write(VEHICLES + slot * 52, bytes(row))
    for owner, old_count, new_count in ((actor, d["count"], 1), (rival, 1, 0)):
        counts = 0x96D238 + FACTION_STRIDE * owner
        rt.write(counts + old, bytes([old_count]))
        rt.write(counts + new, bytes([new_count]))
    for slot, owner in enumerate((actor, rival)):
        base = bytearray(308)
        base[4] = owner
        struct.pack_into("<5i", base, 76, 3, old, -3, new, old)
        rt.write(BASE + slot * 308, bytes(base))
    result = rt.cdecl(ENTRY, actor, new, old, 0)
    if result not in (0, 1):
        raise ProtocolError("unexpected upgrade_prototype return")
    flags = [struct.unpack("<H", rt.read(DESIGNS + uid * 52 + 48, 2))[0] for uid in (old, new)]
    return {"accepted": bool(result), "design_flags": flags,
            "credits": [words(rt, 0x96CC00 + FACTION_STRIDE * f, 1)[0] for f in (actor, rival)],
            "unit_counts": [[rt.read(0x96D238 + FACTION_STRIDE * f + uid, 1)[0]
                             for uid in (old, new)] for f in (actor, rival)],
            "vehicles": [vehicle(rt, slot) for slot in range(len(roster))],
            "queues": [list(words(rt, BASE + 308 * i + 80, 4)) for i in range(2)]}
