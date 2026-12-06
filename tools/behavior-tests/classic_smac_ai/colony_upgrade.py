"""Initialize and observe the Classic fleet upgrade decision and its side effects."""

import struct

from ai_strategy.upgrade import ALGORITHM
from classic_smac.tiles import BASE_STRIDE
from classic_smac_ai.world import BASE, FACTION_STRIDE, put, words
from protocol import ProtocolError

ENTRY = 0x504FE0
DESIGNS, VEHICLES = 0x9B01E8, 0x9951B0


def vehicle(rt, slot):
    address = VEHICLES + 52 * slot
    unit, = struct.unpack("<h", rt.read(address + 10, 2))
    return {"owner": rt.read(address + 14, 1)[0], "design": unit,
            "morale": rt.read(address + 36, 1)[0]}


def observe(rt, d):
    actor = d["faction"]
    rival = actor % 7 + 1
    old = 1 if d["source_predefined"] else 64 * actor + 1
    new = 64 * actor + 2
    put(rt, 0x959FC8, 0, d["difficulty"], d["count"] + 2, 2)
    put(rt, 0x95A014, rival, rival)
    put(rt, 0x9430D4, rival)
    rt.write(0x959FF0, bytes([1 << rival]))
    put(rt, 0x95A074, 0 if d["nano_factory"] else -1)
    put(rt, 0x95D1AC + FACTION_STRIDE * rival, d["human_rank"])
    put(rt, 0x95D3C8 + FACTION_STRIDE * rival, d["human_credits"])
    put(rt, 0x95D3C8 + FACTION_STRIDE * actor, d["credits"])
    put(rt, 0x95D58C + FACTION_STRIDE * actor, d["tech"], 0, d["power"])
    put(rt, 0x95A9D0 + actor * 0x59C, 0, 0)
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
    rt.write(0x9B7140, b"\x01")
    rt.write(0x9B6FB3, b"\x01")
    rt.write(0x9B6F12, b"\x01")
    roster = [(actor, old)] * d["count"] + [(actor, new), (rival, old)]
    for slot, (owner, design) in enumerate(roster):
        row = bytearray(52)
        struct.pack_into("<h", row, 10, design)
        row[14], row[36] = owner, d["morale"]
        rt.write(VEHICLES + slot * 52, bytes(row))
    for owner, old_count, new_count in ((actor, d["count"], 1), (rival, 1, 0)):
        counts = 0x95D9FC + FACTION_STRIDE * owner
        rt.write(counts + old, bytes([old_count]))
        rt.write(counts + new, bytes([new_count]))
    for slot, owner in enumerate((actor, rival)):
        base = bytearray(BASE_STRIDE)
        base[4] = owner
        struct.pack_into("<5i", base, 76, 3, old, -3, new, old)
        rt.write(BASE + slot * BASE_STRIDE, bytes(base))
    result = rt.cdecl(ENTRY, actor, new, old, 0)
    if result not in (0, 1):
        raise ProtocolError("unexpected upgrade_prototype return")
    flags = [struct.unpack("<H", rt.read(DESIGNS + uid * 52 + 48, 2))[0] for uid in (old, new)]
    return {"accepted": bool(result), "design_flags": flags,
            "credits": [words(rt, 0x95D3C8 + FACTION_STRIDE * f, 1)[0] for f in (actor, rival)],
            "unit_counts": [[rt.read(0x95D9FC + FACTION_STRIDE * f + uid, 1)[0]
                             for uid in (old, new)] for f in (actor, rival)],
            "vehicles": [vehicle(rt, slot) for slot in range(len(roster))],
            "queues": [list(words(rt, BASE + BASE_STRIDE * i + 80, 4)) for i in range(2)]}
