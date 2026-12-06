"""Observe original base worker allocation and specialist choice."""

import struct

from ai_mapgen.runner import fields, integer
from ai_strategy.world import (BASE, FACTION_STRIDE, HEIGHT, TERRAIN, TILES, WIDTH,
                               place, put, run, tile, words)
from protocol import ProtocolError
from unicorn_runtime import ProbeError

SPECIALIST = "ai.strategy_best_specialist.v1"
WORKERS = "ai.strategy_base_yield.v1"
ENTRIES = {SPECIALIST: 0x4E4020, WORKERS: 0x4E80B0}
# Four competing worked squares around (12,8), in clockwise order.
POSITIONS = ((14, 8), (12, 10), (10, 8), (12, 6))
MODES = ("computer", "explore", "discover", "build", "conquer", "all")
MODE_FLAGS = (0, 1, 2, 4, 8, 15)


def validate_case(case):
    a, d = case["algorithm"], case["input"]
    if a == SPECIALIST:
        fields(d, ("faction", "population", "minimum_size", "specialists", "known_mask"))
        integer(d["minimum_size"], 1, 16, "minimum_size")
        integer(d["known_mask"], 0, 127, "known_mask")
        rows = d["specialists"]
        if not isinstance(rows, list) or len(rows) != 7:
            raise ProtocolError("expected seven specialist rows")
        for row in rows:
            if not isinstance(row, list) or len(row) != 4:
                raise ProtocolError("expected prerequisite, economy, psych, labs")
            integer(row[0], -2, 6, "prerequisite")
            for bonus in row[1:]:
                integer(bonus, -4, 12, "specialist bonus")
    elif a == WORKERS:
        fields(d, ("faction", "population", "mode", "background", "tiles", "support",
                   "food_per_citizen", "satellites", "project", "doctors"))
        if d["mode"] not in MODES or d["background"] not in ("arid", "moist", "shelf"):
            raise ProtocolError("unknown mode or background terrain")
        if (not isinstance(d["tiles"], list) or len(d["tiles"]) != 4 or
                any(not isinstance(t, str) or t not in TERRAIN for t in d["tiles"])):
            raise ProtocolError("expected four terrain names")
        integer(d["support"], 0, 12, "support")
        integer(d["food_per_citizen"], 1, 4, "food_per_citizen")
        if (not isinstance(d["satellites"], list) or len(d["satellites"]) != 3):
            raise ProtocolError("expected three satellite counts")
        for n in d["satellites"]:
            integer(n, 0, 12, "satellites")
        if type(d["project"]) is not bool:
            raise ProtocolError("project must be boolean")
        integer(d["doctors"], 0, 3, "doctors")
    else:
        raise ProtocolError("unknown governor algorithm")
    integer(d["population"], 1, 16, "population")
    integer(d["faction"], 1, 7, "faction")
    if a == WORKERS and d["doctors"] > d["population"]:
        raise ProtocolError("doctors exceed the population")


def setup_specialists(rt, rows, known_mask, faction):
    for i, (prereq, econ, psych, labs) in enumerate(rows):
        put(rt, 0x946028 + i * 28, prereq, -2, econ, psych, labs)
        put(rt, 0x94F358 + 44 * i + 36, -1, -1)
    rt.write(0x9A6670, bytes(1 << faction if known_mask & (1 << i) else 0 for i in range(7)))


def observe(rt, algorithm, d):
    faction = d["faction"]
    rt.write(BASE, struct.pack("<hhBBB", 12, 8, faction, faction, d["population"]))
    if algorithm == SPECIALIST:
        setup_specialists(rt, d["specialists"], d["known_mask"], faction)
        put(rt, 0x949764, d["minimum_size"])
        return {"slot": rt.cdecl(ENTRIES[SPECIALIST])}

    setup_specialists(rt, [(-1, 0, 2, 0), (-1, 3, 0, 0), (-1, 0, 0, 3),
                           *((-2, 0, 0, 0),) * 4], 0, faction)
    tiles = tile(d["background"]) * (WIDTH * HEIGHT // 2)
    for (x, y), terrain in zip(POSITIONS, d["tiles"]):
        place(tiles, x, y, terrain)
    place(tiles, 12, 8, "moist", occupant=faction, owner=faction, extra=1)
    rt.write(TILES, bytes(tiles))
    mode = MODES.index(d["mode"])
    put(rt, 0x9A64E8, 1 << faction if mode else 0)
    put(rt, BASE + 56, 0x80000040 | (MODE_FLAGS[mode] << 24) if mode else 0)
    put(rt, BASE + 80, -71 if d["project"] else 0)
    put(rt, BASE + 120, 1, d["doctors"], 0, 0, 0)
    put(rt, 0x94973C, d["food_per_citizen"])
    put(rt, 0x90E91C, d["support"])
    put(rt, 0x96D1E8 + FACTION_STRIDE * faction, *d["satellites"])
    rt.cdecl(ENTRIES[WORKERS], instruction_limit=1_000_000)
    worked, total, adjust, first, second = words(rt, BASE + 120, 5)
    if not 0 <= total <= 16:
        raise ProbeError(f"unrepresentable specialist count {total}")
    slots = [((first, second)[i // 8] >> (4 * (i % 8))) & 15 for i in range(total)]
    dx = words(rt, 0x66EFBC, 21)
    dy = words(rt, 0x66F440, 21)
    squares = [[12 + dx[i], 8 + dy[i]] for i in range(21) if worked & (1 << i)]
    return dict(worked_mask=worked, worked_tiles=squares, specialist_count=total, specialist_slots=slots,
                specialist_adjust=adjust, intake=list(words(rt, BASE + 176, 3)),
                eco_damage=words(rt, BASE + 72, 1)[0], state_flags=words(rt, BASE + 48, 1)[0])


if __name__ == "__main__":
    run(__file__, ENTRIES, validate_case, observe)
