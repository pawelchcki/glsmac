"""Observe Classic worker assignment and specialist selection in an isolated base."""

import struct

from ai_strategy import governor_original as contract
from ai_strategy.governor_original import MODE_FLAGS, MODES, POSITIONS, SPECIALIST, WORKERS, validate_case
from classic_smac_ai.world import BASE, FACTION_STRIDE, HEIGHT, TILES, WIDTH, place, put, run, tile, words
from unicorn_runtime import ProbeError

ENTRIES = {SPECIALIST: 0x4F98E0, WORKERS: 0x4FD650}


def setup_specialists(rt, rows, known_mask, faction):
    for i, (prereq, econ, psych, labs) in enumerate(rows):
        put(rt, 0x96E2B0 + i * 28, prereq, -2, econ, psych, labs)
        put(rt, 0x9B7BCC + 44 * i, -1, -1)
    rt.write(0x95A0FC, bytes(1 << faction if known_mask & (1 << i) else 0 for i in range(7)))


def observe(rt, algorithm, d):
    faction = d["faction"]
    rt.write(BASE, struct.pack("<hhBBB", 12, 8, faction, faction, d["population"]))
    if algorithm == SPECIALIST:
        setup_specialists(rt, d["specialists"], d["known_mask"], faction)
        put(rt, 0x9BA454, d["minimum_size"])
        return {"slot": rt.cdecl(ENTRIES[SPECIALIST])}

    setup_specialists(rt, [(-1, 0, 2, 0), (-1, 3, 0, 0), (-1, 0, 0, 3),
                           *((-2, 0, 0, 0),) * 4], 0, faction)
    tiles = tile(d["background"]) * (WIDTH * HEIGHT // 2)
    for (x, y), terrain in zip(POSITIONS, d["tiles"]):
        place(tiles, x, y, terrain)
    place(tiles, 12, 8, "moist", occupant=faction, owner=faction, extra=1)
    rt.write(TILES, bytes(tiles))
    mode = MODES.index(d["mode"])
    put(rt, 0x959FF0, 1 << faction if mode else 0)
    put(rt, BASE + 56, 0x80000040 | (MODE_FLAGS[mode] << 24) if mode else 0)
    put(rt, BASE + 80, -71 if d["project"] else 0)
    put(rt, BASE + 120, 1, d["doctors"], 0, 0, 0)
    put(rt, 0x9BA42C, d["food_per_citizen"])
    put(rt, 0x91867C, d["support"])
    put(rt, 0x95D9AC + FACTION_STRIDE * faction, *d["satellites"])
    rt.cdecl(ENTRIES[WORKERS], instruction_limit=1_000_000)
    worked, total, adjust, first, second = words(rt, BASE + 120, 5)
    if not 0 <= total <= 16:
        raise ProbeError(f"unrepresentable specialist count {total}")
    slots = [((first, second)[i // 8] >> (4 * (i % 8))) & 15 for i in range(total)]
    dx = words(rt, 0x690D14, 21)
    dy = words(rt, 0x691198, 21)
    squares = [[12 + dx[i], 8 + dy[i]] for i in range(21) if worked & (1 << i)]
    return dict(worked_mask=worked, worked_tiles=squares, specialist_count=total, specialist_slots=slots,
                specialist_adjust=adjust, intake=list(words(rt, BASE + 172, 3)),
                eco_damage=words(rt, BASE + 72, 1)[0], state_flags=words(rt, BASE + 48, 1)[0])


if __name__ == "__main__":
    run(__file__, ENTRIES, validate_case, observe, extra_sources=(contract.__file__,))
