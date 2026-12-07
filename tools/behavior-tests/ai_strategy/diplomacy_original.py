"""Observe the SMAX directed attack preference on synthetic faction and region caches."""

import struct

from ai_mapgen.runner import fields, integer, run
from original import FACTION_STRIDE
from protocol import ProtocolError

ALGORITHM = "ai_strategy.wants_to_attack.v1"
ATTACK = ("wants_to_attack", 0x55BC80, 0x55C42B)
FUNCTIONS = (ATTACK, ("great_beelzebub", 0x539B70, 0x539BF2),
             ("great_satan (small empire)", 0x539C00, 0x539C83),
             ("facility bitfield", 0x50BA00, 0x50BA27))
FACTIONS = 0x96C9E0
RULES = 0x946A50
RULE_STRIDE = 0x59C
BASES = 0x97D040
TILES = 0x9F0000
# Public optional faction fields and their synthetic cache defaults.
FACTION_FIELDS = {
    "difficulty": (0x96C9E8, 0, 5, 3),
    "base_count": (0x96DA3C, 0, 128, 3),
    "fight": (0x96CDBC, -1, 1, 0),
    "major_atrocities": (0x96CBB8, 0, 12, 0),
    "commerce_bonus": (0x96CCE4, 0, 30, 0),
    "blemishes": (0x96CB04, 0, 32, 0),
    "morale_pending": (0x96CC3C, -8, 8, 0),
    "best_weapon": (0x96D1F8, 0, 99, 2),
    "best_armor": (0x96D204, 0, 99, 2),
    "military_strength": (0x96DA40, 0, 2000, 0),
}
SIDES = ("actor", "target", "third")
LINKS = ("actor_target", "actor_third", "target_third", "third_target")
REGION_FIELDS = ("actor_combat", "target_combat", "actor_bases", "target_bases",
                 "actor_force", "target_force", "third_force")


def validate_case(case):
    if case["algorithm"] != ALGORITHM:
        raise ProtocolError("unsupported diplomacy algorithm")
    v = case["input"]
    fields(v, ("slots", "human", "leader", "support", "team_up", "agenda", "intense_rivalry",
               "links", "profiles", "regions", "headquarters", "turn"))
    slots = v["slots"]
    if not isinstance(slots, list) or len(slots) != 3:
        raise ProtocolError("expected three faction slots")
    for slot in slots:
        integer(slot, 1, 7, "slot")
    if len(set(slots)) != len(slots):
        raise ProtocolError("slots must be distinct")
    for key in ("human", "leader"):
        if v[key] not in ("none", "target", "third"):
            raise ProtocolError(f"invalid {key}")
    for key in ("support", "team_up", "agenda", "intense_rivalry"):
        if type(v[key]) is not bool:
            raise ProtocolError(f"invalid {key}")
    integer(v["turn"], 0, 1200, "turn")
    links = v["links"]
    if not isinstance(links, dict) or set(links) - set(LINKS):
        raise ProtocolError("invalid directed relationships")
    for mask in links.values():
        integer(mask, 0, 0xFFFFFFFF, "relationship mask")
    profiles = v["profiles"]
    if not isinstance(profiles, dict) or set(profiles) - set(SIDES):
        raise ProtocolError("invalid faction profiles")
    for profile in profiles.values():
        if not isinstance(profile, dict) or set(profile) - (FACTION_FIELDS.keys() | {"alien", "rule_morale"}):
            raise ProtocolError("invalid faction profile fields")
        for key, value in profile.items():
            if key == "alien":
                if type(value) is not bool:
                    raise ProtocolError("invalid alien flag")
            elif key == "rule_morale":
                integer(value, -4, 4, key)
            else:
                _, low, high, _ = FACTION_FIELDS[key]
                integer(value, low, high, key)
    # This fixture admits only the small-empire branch for a human supporter.
    if (v["support"] and v["human"] == v["leader"] == "third"
            and profiles.get("third", {}).get("base_count", 3) > 4):
        raise ProtocolError("top-ranked human supporter must have at most four bases")
    regions = v["regions"]
    if not isinstance(regions, list) or len(regions) > 3:
        raise ProtocolError("at most three regional cache rows")
    seen = set()
    for row in regions:
        fields(row, ("region", *REGION_FIELDS))
        integer(row["region"], 0, 127, "region")
        if row["region"] in seen:
            raise ProtocolError("duplicate region")
        seen.add(row["region"])
        for key in REGION_FIELDS:
            integer(row[key], 0, 255 if key.endswith("_bases") else 65535, key)
    hq = v["headquarters"]
    if not isinstance(hq, dict) or set(hq) - {"actor", "target"}:
        raise ProtocolError("invalid headquarters")
    for region in hq.values():
        integer(region, 0, 127, "headquarters region")
    return v


def word(value):
    return struct.pack("<I", value)


def probe(oracle, algorithm, v):
    factions = bytearray(8 * FACTION_STRIDE)
    rules = bytearray(8 * RULE_STRIDE)
    slots = dict(zip(SIDES, v["slots"], strict=True))
    for side, slot in slots.items():
        profile = v["profiles"].get(side, {})
        offset = slot * FACTION_STRIDE - FACTIONS
        for key, (address, _, _, default) in FACTION_FIELDS.items():
            struct.pack_into("<i", factions, offset + address, profile.get(key, default))
        rule = slot * RULE_STRIDE - RULES
        struct.pack_into("<i", rules, rule + 0x946F28, profile.get("rule_morale", 0))
        rules[rule + 0x946F58] = 0x80 if profile.get("alien", False) else 0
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
            struct.pack_into("<H", factions, offset + 0x96DC5C + 2 * index, row[side + "_force"])
            if side != "third":
                struct.pack_into("<H", factions, offset + 0x96DA5C + 2 * index, row[side + "_combat"])
                factions[offset + 0x96DB5C + index] = row[side + "_bases"]
    # One base tile per declared HQ on a synthetic single row.
    bases = bytearray(2 * 308)
    tiles = bytearray(2 * 44)
    for index, (side, region) in enumerate(sorted(v["headquarters"].items())):
        struct.pack_into("<hhB", bases, 308 * index, index * 2, 0, slots[side])
        bases[308 * index + 140] = 2
        tiles[44 * index + 3] = region
    human = 1 << slots[v["human"]] if v["human"] != "none" else 0
    fixture = ((FACTIONS, bytes(factions)), (RULES, bytes(rules)), (BASES, bytes(bases)),
               (TILES, bytes(tiles)), (0x94A30C, word(TILES)), (0x68FAF0, word(2)),
               (0x9A64CC, word(len(v["headquarters"]))), (0x9A64D4, word(v["turn"])),
               (0x9A64E8, bytes([human])), (0x9A6508, word(slots.get(v["leader"], 0))),
               (0x9A649C, word(0x40 if v["intense_rivalry"] else 0)))
    result = oracle.execute(algorithm, (actor, target, third if v["support"] else 0), fixture,
                            function=ATTACK, dependencies=tuple(fn[1:] for fn in FUNCTIONS[1:]),
                            instruction_limit=18000, timeout_microseconds=1_000_000)
    if result not in (0, 1):
        raise ProtocolError("original attack preference returned a non-predicate")
    return {"wants_to_attack": bool(result)}


if __name__ == "__main__":
    run(__file__, FUNCTIONS, validate_case, probe)
