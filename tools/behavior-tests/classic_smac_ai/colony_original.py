"""Observe Classic settlement values, former orders and offered design upgrades."""

import struct

from ai_strategy import colony_original as contract
from ai_strategy import upgrade as upgrade_contract
from ai_strategy.colony_original import (
    BASE_OFFSETS, BONUS, FORMER, NEIGHBORS, SITE, TECH_GROUPS, validate_case,
)
from classic_smac import tiles as classic_tiles
from classic_smac.tiles import BASE_STRIDE
from classic_smac_ai import colony_upgrade
from classic_smac_ai.world import BASE, FACTION_STRIDE, HEIGHT, TILES, WIDTH, place, put, run, tile

ENTRIES = {SITE: 0x5DCF80, FORMER: 0x57B8F0, colony_upgrade.ALGORITHM: colony_upgrade.ENTRY}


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
            rt.write(BASE + BASE_STRIDE * base_count, struct.pack("<hhBBB", *xy, 2, 2, 1))
            base_count += 1
    regions = tiles[3::44]
    for region in (1, 65):
        put(rt, 0x9B95A0 + 28 * region, regions.count(region))
    put(rt, 0x959FD4, base_count)
    put(rt, 0x9B8B14, int(not d["wrapped"]))
    put(rt, 0x9B8B00, d["seed"])
    rt.write(TILES, bytes(tiles))
    # Classic takes only the location. The paired input labels SMAX's optional water mode.
    return {"site_value": rt.cdecl(ENTRIES[SITE], x, y)}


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
    put(rt, BASE + 204, d["surplus"])
    put(rt, 0x95D4BC + faction * FACTION_STRIDE, d["fungus_food"], 0, 0)
    # Land and sea variants share a synthetic tech ID. Unlisted tasks are disabled.
    for slot in range(19):
        tech = TECH_GROUPS.get(slot, -2)
        put(rt, 0x6AFD08 + 32 * slot, tech, tech)
    for i in range(8):
        put(rt, 0x9B7BCC + 44 * i, -1, -1)
    rt.write(0x95A0FC, bytes(1 << faction if d["known_mask"] & (1 << i) else 0
                              for i in range(8)))
    return {"order": rt.cdecl(ENTRIES[FORMER], faction, 14, 8, int(d["land_option"]),
                              0 if d["base_context"] else -1)}


def observe(rt, algorithm, d):
    if algorithm == colony_upgrade.ALGORITHM:
        return colony_upgrade.observe(rt, d)
    put(rt, 0x959FDC, d["turn"])
    return site(rt, d) if algorithm == SITE else former(rt, d)


if __name__ == "__main__":
    run(__file__, ENTRIES, validate_case, observe,
        extra_sources=(colony_upgrade.__file__, contract.__file__, upgrade_contract.__file__,
                       classic_tiles.__file__))
