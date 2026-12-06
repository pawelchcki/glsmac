"""Build random-event fixtures for the combined planetary rules suite."""

from itertools import product


def cases():
    rows = []
    def add(key, data):
        rows.append({"id": key, "algorithm": "planet_events.game_rules.v1", "input": data})

    clock = dict(operation="event_clock", start_year=2100, turn=0, perihelion=False,
                 sunspots=-1, dust_cloud=0, solar_flares=0, base_events=[])
    for active, turn, start in product((False, True), (49, 50, 51, 59, 60, 69, 89, 90, 91,
                                                       109, 110, 111, 169, 170, 190),
                                       (2100, 2110)):
        add(f"event-calendar-{int(active)}-{turn}-{start}",
            clock | dict(turn=turn, start_year=start, perihelion=active))
    for sun, dust, flares in product((-1001, -1000, -999, 0, 1, 2), (-1, 0, 1, 2), (0, 1, 2, 3)):
        add(f"event-global-{sun}-{dust}-{flares}", clock | dict(turn=5, sunspots=sun,
            dust_cloud=dust, solar_flares=flares, base_events=[{"flags": 512, "turns": 1}]))
    for bit, turns in product((0, 0x100, 0x200, 0x400, 0x800, 0x1000, 0x2000, 0x4000,
                               0x8000, 0x7e00, 0xffffffff), (-1, 0, 1, 2, 10)):
        add(f"event-base-bit{bit}-t{turns}", clock | dict(base_events=[
            {"flags": bit, "turns": turns}, {"flags": 0x8100, "turns": 5},
            {"flags": 0x400, "turns": 2}]))
    draw = dict(operation="event_draw", turn=100, difficulty=3, base_count=100, population=4,
                owners=1, flags=0, seed=0, map_seed=42, bell_curve=False, upkeep=False)
    for seed in range(128):
        add(f"event-index-seed{seed}", draw | {"seed": seed})
    for difficulty, offset, bell in product(range(6), (-1, 0, 1), (False, True)):
        add(f"event-age-d{difficulty}-offset{offset}-bell{int(bell)}",
            draw | dict(difficulty=difficulty, turn=75 - 10 * difficulty + offset, bell_curve=bell))
    for count, pop, owners, flags in product((0, 1, 7, 8, 99, 101), (3, 4), (1, 7), (0, 0x200)):
        add(f"event-bases-{count}-p{pop}-owners{owners}-flags{flags}",
            draw | dict(seed=108, base_count=count, population=pop, owners=owners, flags=flags))
    for map_seed, seed, turn in product((0, 19, 65535), (0, 73), (80, 81, 82)):
        add(f"event-reseed-m{map_seed}-s{seed}-t{turn}",
            draw | dict(upkeep=True, map_seed=map_seed, seed=seed, turn=turn))
    return rows
