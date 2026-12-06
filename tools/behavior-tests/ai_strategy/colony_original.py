"""Call the original site valuation and former order selector on synthetic maps."""

import struct

from ai_strategy import upgrade
from ai_mapgen.runner import boolean, fields, integer
from ai_strategy.world import (BASE, FACTION_STRIDE, HEIGHT, TERRAIN, TILES, WIDTH,
                               place, put, run, tile)
from protocol import ProtocolError

SITE = "ai.strategy_colony_site.v1"
FORMER = "ai.strategy_former_order.v1"
ENTRIES = {SITE: 0x5C4FD0, FORMER: 0x565320, **upgrade.ENTRIES}
# Exact tile edits relative to the query. Horizontal wrap follows fixture topology.
NEIGHBORS = ((2, 0), (1, 1), (0, 2), (-1, 1), (-2, 0), (-1, -1), (0, -2), (1, -1))
BASE_OFFSETS = {"none": (), "near": ((2, 0),), "outer": ((4, 2),),
                "two": ((2, 0), (4, 2)), "far": ((8, 0),)}
BONUS = {"none": 0, "nutrient": 0x20000400, "mineral": 0x20400, "energy": 0x10400}
# The public fixture groups land/sea prerequisites by former action.
TECH_GROUPS = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 10: 5, 11: 6, 16: 7}


def validate_case(case):
    a, d = case["algorithm"], case["input"]
    if a == upgrade.ALGORITHM:
        return upgrade.validate_case(case)
    if a == SITE:
        fields(d, ("x", "y", "terrain", "background", "ring", "bases", "seed", "turn",
                   "wrapped", "water_mode", "bonus", "ring_bonus"))
        integer(d["x"], 0, WIDTH - 1, "x")
        integer(d["y"], 0, HEIGHT - 1, "y")
        if (d["x"] + d["y"]) % 2:
            raise ProtocolError("invalid staggered tile coordinate")
        for key in ("background", "ring"):
            if not isinstance(d[key], str) or d[key] not in TERRAIN:
                raise ProtocolError("unknown site terrain")
        if d["bases"] not in tuple(BASE_OFFSETS):
            raise ProtocolError("unknown base layout")
        if d["ring_bonus"] not in tuple(BONUS):
            raise ProtocolError("unknown ring bonus")
        boolean(d["wrapped"], "wrapped")
        boolean(d["water_mode"], "water_mode")
        integer(d["seed"], 0, 65535, "seed")
    elif a == FORMER:
        fields(d, ("terrain", "known_mask", "faction", "turn", "base_flags", "surplus",
                   "base_context", "fungus_food", "land_option", "bonus", "nearby_sea"))
        integer(d["known_mask"], 0, 255, "known_mask")
        integer(d["faction"], 1, 7, "faction")
        integer(d["base_flags"], 0, 7, "base_flags")
        integer(d["surplus"], -8, 8, "surplus")
        integer(d["fungus_food"], 0, 6, "fungus_food")
        if (not isinstance(d["nearby_sea"], list) or len(d["nearby_sea"]) > 4 or
                any(t not in ("platform", "tidal", "shelf") for t in d["nearby_sea"])):
            raise ProtocolError("invalid nearby sea squares")
        boolean(d["base_context"], "base_context")
        boolean(d["land_option"], "land_option")
    else:
        raise ProtocolError("unknown colony algorithm")
    if not isinstance(d["terrain"], str) or d["terrain"] not in TERRAIN or d["bonus"] not in tuple(BONUS):
        raise ProtocolError("unknown terrain or bonus")
    integer(d["turn"], 0, 1000, "turn")


def site(rt, d):
    x, y = d["x"], d["y"]
    tiles = tile(d["background"]) * (WIDTH * HEIGHT // 2)

    def coordinates(dx, dy):
        nx, ny = x + dx, y + dy
        if d["wrapped"]:
            nx %= WIDTH
        if 0 <= nx < WIDTH and 0 <= ny < HEIGHT:
            return nx, ny
        return None

    for dx, dy in NEIGHBORS:
        if xy := coordinates(dx, dy):
            place(tiles, *xy, d["ring"], extra=BONUS[d["ring_bonus"]])
    place(tiles, x, y, d["terrain"], extra=BONUS[d["bonus"]])
    base_count = 0
    for dx, dy in BASE_OFFSETS[d["bases"]]:
        if xy := coordinates(dx, dy):
            place(tiles, *xy, d["ring"], occupant=2, owner=2, extra=1)
            rt.write(BASE + 308 * base_count, struct.pack("<hhBBB", *xy, 2, 2, 1))
            base_count += 1
    regions = tiles[3::44]
    for region in (1, 65):
        put(rt, 0x9AA730 + 28 * region, regions.count(region))
    put(rt, 0x9A64CC, base_count)
    put(rt, 0x94988C, int(not d["wrapped"]))
    put(rt, 0x949878, d["seed"])
    rt.write(TILES, bytes(tiles))
    return {"site_value": rt.cdecl(ENTRIES[SITE], x, y, int(d["water_mode"]))}


def former(rt, d):
    faction = d["faction"]
    tiles = tile("moist") * (WIDTH * HEIGHT // 2)
    for (dx, dy), kind in zip(NEIGHBORS[1:], d["nearby_sea"]):
        place(tiles, 12 + dx, 8 + dy, kind)
    place(tiles, 12, 8, "moist", occupant=faction, owner=faction, extra=1)
    place(tiles, 14, 8, d["terrain"], owner=faction, extra=BONUS[d["bonus"]])
    rt.write(TILES, bytes(tiles))
    rt.write(BASE, struct.pack("<hhBBB", 12, 8, faction, faction, 4))
    put(rt, BASE + 48, d["base_flags"] << 12)
    put(rt, BASE + 208, d["surplus"])
    put(rt, 0x96CCF4 + faction * FACTION_STRIDE, d["fungus_food"], 0, 0)
    # Land and sea variants share a synthetic tech ID. Unlisted tasks are disabled.
    for slot in range(20):
        tech = TECH_GROUPS.get(slot, -2)
        put(rt, 0x691880 + 32 * slot, tech, tech)
    for i in range(8):
        put(rt, 0x94F358 + 44 * i + 36, -1, -1)
    rt.write(0x9A6670, bytes(1 << faction if d["known_mask"] & (1 << i) else 0
                              for i in range(8)))
    return {"order": rt.cdecl(ENTRIES[FORMER], faction, 14, 8, int(d["land_option"]),
                              0 if d["base_context"] else -1)}


def observe(rt, algorithm, d):
    if algorithm == upgrade.ALGORITHM:
        return upgrade.observe(rt, algorithm, d)
    put(rt, 0x9A64D4, d["turn"])
    return site(rt, d) if algorithm == SITE else former(rt, d)


if __name__ == "__main__":
    run(__file__, ENTRIES, validate_case, observe, extra_sources=(upgrade.__file__,))
