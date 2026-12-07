"""Execute the Classic directed attack preference against synthetic regional caches."""

import hashlib
from pathlib import Path
import platform
import struct

from ai_strategy import diplomacy_original as shared
from classic_smac import runtime
import original

from ai_strategy.diplomacy_original import ALGORITHM, FACTION_FIELDS, SIDES, validate_case, word
from classic_smac.combat import FACILITY_BIT
from classic_smac.core import FACTIONS, FACTION_STRIDE, HUMAN_MASK
from classic_smac.tiles import BASE_STRIDE, BASE_TABLE as BASES, HALF_WIDTH, MAP_POINTER, TILE_BUFFER as TILES
from protocol import ProtocolError

ATTACK = ("wants_to_attack", 0x5728A0, 0x573069)
FUNCTIONS = (ATTACK, ("great_beelzebub", 0x54EBC0, 0x54EC3E),
             ("great_satan (small empire)", 0x54EC40, 0x54ECC0), FACILITY_BIT)
RULES = 0x95A4C8
RULE_STRIDE = 0x59C
ADDRESSES = {
    "difficulty": 0x95D1B0, "base_count": 0x95E200, "fight": 0x95D584,
    "major_atrocities": 0x95D380, "commerce_bonus": 0x95D4AC, "blemishes": 0x95D2CC,
    "morale_pending": 0x95D404, "best_weapon": 0x95D9BC, "best_armor": 0x95D9C8,
    "military_strength": 0x95E204,
}


def validate(algorithm, data):
    validate_case({"algorithm": algorithm, "input": data})
    if any(profile.get("alien", False) for profile in data["profiles"].values()):
        raise ProtocolError("Classic requires terrestrial factions")


def probe(oracle, algorithm, v):
    factions = bytearray(8 * FACTION_STRIDE)
    rules = bytearray(8 * RULE_STRIDE)
    slots = dict(zip(SIDES, v["slots"], strict=True))
    for side, slot in slots.items():
        profile = v["profiles"].get(side, {})
        offset = slot * FACTION_STRIDE - FACTIONS
        for key, address in ADDRESSES.items():
            default = FACTION_FIELDS[key][3]
            struct.pack_into("<i", factions, offset + address, profile.get(key, default))
        rule = slot * RULE_STRIDE - RULES
        struct.pack_into("<i", rules, rule + 0x95A9A0, profile.get("rule_morale", 0))
    actor, target, third = v["slots"]
    struct.pack_into("<I", factions, actor * FACTION_STRIDE, 0x800000 if v["team_up"] else 0)
    struct.pack_into("<I", factions, actor * FACTION_STRIDE + 0x38 + 4 * target,
                     0x200 if v["agenda"] else 0)
    for link, mask in v["links"].items():
        source, dest = link.split("_")
        offset = slots[source] * FACTION_STRIDE + 0x18 + 4 * slots[dest]
        struct.pack_into("<I", factions, offset, mask)
    for row in v["regions"]:
        index = row["region"]
        for side, slot in slots.items():
            offset = slot * FACTION_STRIDE - FACTIONS
            struct.pack_into("<H", factions, offset + 0x95E420 + 2 * index, row[side + "_force"])
            if side != "third":
                struct.pack_into("<H", factions, offset + 0x95E220 + 2 * index, row[side + "_combat"])
                factions[offset + 0x95E320 + index] = row[side + "_bases"]
    # One base tile per declared HQ on a synthetic single row.
    bases = bytearray(2 * BASE_STRIDE)
    tiles = bytearray(2 * 44)
    for index, (side, region) in enumerate(sorted(v["headquarters"].items())):
        struct.pack_into("<hhB", bases, BASE_STRIDE * index, index * 2, 0, slots[side])
        bases[BASE_STRIDE * index + 140] = 2
        tiles[44 * index + 3] = region
    human = 1 << slots[v["human"]] if v["human"] != "none" else 0
    fixture = ((FACTIONS, bytes(factions)), (RULES, bytes(rules)), (BASES, bytes(bases)),
               (TILES, bytes(tiles)), (MAP_POINTER, word(TILES)), (HALF_WIDTH, word(2)),
               (0x959FD4, word(len(v["headquarters"]))), (0x959FDC, word(v["turn"])),
               (HUMAN_MASK, bytes([human])), (0x95A010, word(slots.get(v["leader"], 0))),
               (0x959FA4, word(0x40 if v["intense_rivalry"] else 0)))
    result = oracle.execute(algorithm, (actor, target, third if v["support"] else 0), fixture,
                            function=ATTACK, dependencies=tuple(fn[1:] for fn in FUNCTIONS[1:]),
                            instruction_limit=18000, timeout_microseconds=1_000_000)
    if result not in (0, 1):
        raise ProtocolError("original attack preference returned a non-predicate")
    return {"wants_to_attack": bool(result)}


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    paths = map(Path, (__file__, shared.__file__, runtime.__file__, original.__file__))
    sources = {str(p.resolve().relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    raise SystemExit(runtime.run(probe, {ALGORITHM: FUNCTIONS}, validate, metadata={
        "python_version": platform.python_version(), "source_sha256": sources,
    }))
