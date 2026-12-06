"""Read the three energy checkpoints from a fresh Classic base fixture."""

import struct

from economy.blocks import Blocks
from economy.economy_energy_original import FACILITIES, word
from classic_smac.economy_social import FACTION_STRIDE, PROFILE_STRIDE

BASE = 0x96F1B0
BASE_SIZE = 304
ENTRY, SPLIT, FACILITIES_DONE, BEFORE_MOOD = 0x500880, 0x500C97, 0x501363, 0x501555
FUNCTIONS = (("base_energy through mood entry", ENTRY, BEFORE_MOOD),
             ("black_market", 0x4FF6B0, 0x4FF96B),
             ("facility bitfield", 0x51FC50, 0x51FC76))
STACK = 0x1000000
COMMERCE = (0x918618, 0x9185F8)


def observe(oracle, data):
    owner = data["faction_id"]
    coords = [data["base_xy"]]
    if data["hq_xy"] is not None and data["hq_xy"] != coords[0]:
        coords.append(data["hq_xy"])
    bases = bytearray(BASE_SIZE * len(coords))
    for index, (x, y) in enumerate(coords):
        offset = BASE_SIZE * index
        struct.pack_into("<hhBBB", bases, offset, x, y, owner, owner, 1)
        if [x, y] == data["hq_xy"]:
            bases[offset + 140] |= 2
    for name in data["facilities"]:
        facility = FACILITIES[name]
        bases[140 + facility // 8] |= 1 << (facility % 8)
    for offset in (0xB4, 0xC4):
        struct.pack_into("<i", bases, offset, data["intake"])
    faction_start = 0x95D1A8
    factions = bytearray(8 * FACTION_STRIDE)
    for address, key in ((0x95D3F8, "efficiency"), (0x95D4CC, "psych_tenths"), (0x95D4D0, "labs_tenths")):
        struct.pack_into("<i", factions, address - faction_start + owner * FACTION_STRIDE, data[key])
    fixture = [
        (BASE, bases), (STACK, bytes(512)), (faction_start, factions),
        (0x918720, word(BASE) + word(0)), (0x6AAE18, word(0)), (0x959FD4, word(len(coords))),
        (0x9B8AF8, word(data["width"])), (0x6AEF44, word(data["width"] // 2)),
        (0x9B8B14, word(int(data["flat"]))), (0x918688, word(data["convoy_in"])),
        (0x918698, word(data["convoy_out"])), (0x95A9A4 + PROFILE_STRIDE * owner, word(0)),
    ]
    fixture.extend((address, word(-1)) for address in
                   (0x95A034, 0x95A04C, 0x95A054, 0x95A064, 0x95A070, 0x95A088))
    fixture.extend((address, bytes(7 * 4)) for address in COMMERCE)
    mutable = [(STACK, STACK + 512)] + [(address, address + 7 * 4) for address in COMMERCE]
    mutable.extend((BASE + offset, BASE + offset + size) for offset, size in
                   ((0xC4, 4), (0xD4, 4), (0xE4, 4), (0xF4, 4), (0xFC, 16)))
    cpu = Blocks(oracle.image, [f[1:] for f in FUNCTIONS], fixture, mutable)

    def totals():
        return {name: cpu.i32(BASE + offset) for name, offset in
                (("economy", 0xFC), ("psych", 0x100), ("labs", 0x104))}

    cpu.run(ENTRY, SPLIT, {"esp": STACK + 508})
    result = {"intake": cpu.i32(BASE + 0xC4), "consumption": cpu.i32(BASE + 0xF4),
              "inefficiency": cpu.i32(BASE + 0xE4), "surplus": cpu.i32(BASE + 0xD4),
              "allocation": totals()}
    cpu.run(SPLIT, FACILITIES_DONE)
    result["with_facilities"] = totals()
    cpu.run(FACILITIES_DONE, BEFORE_MOOD)
    result["final"] = totals()
    return result
