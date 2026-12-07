"""Generate deterministic inputs for the original planetary-climate checkpoints."""

from itertools import product
import json
from pathlib import Path

from planet_events.climate_original import ALGORITHM


def generate():
    cases = []

    def add(operation, label, **values):
        cases.append({"id": f"{operation}-{label}", "algorithm": ALGORITHM,
                      "input": {"operation": operation, **values}})

    for pending, step, threshold, difference in product((-6, -1, 0, 1, 8), (0, 1, 5, 20, 33),
                                                        (5, 20, 49), (-2, -1, 0, 1, 2)):
        progress = threshold - step + difference
        if progress >= 0:
            add("schedule", f"p{pending}-s{step}-t{threshold}-d{difference}", pending=pending,
                step=step, threshold=threshold, progress=progress, sea_level=pending - 2)

    for action, magnitude, pending in product((5, 6, 7), (1, 2, 5, 15, 50, 100),
                                               (-101, -5, -1, 0, 1, 5, 101)):
        add("council", f"a{action}-m{magnitude}-p{pending}", action=action, magnitude=magnitude,
            pending=pending, step=4, threshold=23, progress=7, council_level=pending,
            turn=61, prior_count=action, previous_turn=12)

    warming = dict(step=3, threshold=20, progress=12, pending=-3, sea_level=0, council_level=1,
                   warming_level=5, magnitude=5, clean_mineral_modifier=23, numerator=1,
                   denominator=1, slot=2, human_mask=4, difficulty=3)
    for sea, level, magnitude, ratio in product((-1, 0, 1, 10, 99, 100, 101),
                                                (0, 4, 5, 6, 11, 67, 309), (1, 5, 100),
                                                ((0, 1), (1, 2), (1, 1), (3, 2))):
        add("warming", f"s{sea}-l{level}-m{magnitude}-r{ratio[0]}-{ratio[1]}",
            **(warming | dict(sea_level=sea, warming_level=level, magnitude=magnitude,
                              numerator=ratio[0], denominator=ratio[1])))
    for slot, difficulty, human, modifier in product(range(1, 8), range(6), (False, True), (11, 17, 18, 23, 24)):
        add("warming", f"f{slot}-d{difficulty}-h{int(human)}-c{modifier}",
            **(warming | dict(slot=slot, difficulty=difficulty, human_mask=1 << slot if human else 0,
                              clean_mineral_modifier=modifier, warming_level=12)))

    for damage, planet, draw, state in product((0, 1, 2, 49, 50, 99, 100, 101, 200),
                                               (-4, 0, 3, 4), (0, 1, 24, 49, 50, 99, 32767),
                                               (0, 0x100000)):
        add("bloom_gate", f"e{damage}-p{planet}-r{draw}-g{state}", slot=3, pending_planet=planet,
            eco_damage=damage, accumulator=23, random_draw=draw, game_state=state, scenario_rules=0)
    for slot, state, rule in product(range(1, 8), (0, 1, 8, 9), (0, 0x200000)):
        add("bloom_gate", f"f{slot}-g{state}-s{rule}", slot=slot, pending_planet=-1,
            eco_damage=90, accumulator=7, random_draw=0, game_state=state, scenario_rules=rule)

    spawn = dict(x=3, y=3, slot=2, region=1, region_bases=1, occupant_flags=0, occupant_slot=0,
                 clean_mineral_modifier=12, prior_spawns=0, population=3, random_draw=0,
                 expansion=1, vehicle_count=2047)
    for region, bases, flags, owner in product((1, 62, 65, 126), (0, 1), range(4), (0, 2, 7)):
        add("spawn", f"r{region}-b{bases}-f{flags}-o{owner}", **(spawn | dict(
            region=region, region_bases=bases, occupant_flags=flags, occupant_slot=owner)))
    for prior, modifier, population in product(range(5), (0, 2, 3, 5, 6, 8, 9, 11, 12, 14), (1, 3, 5)):
        add("spawn", f"n{prior}-c{modifier}-p{population}", **(spawn | dict(
            prior_spawns=prior, clean_mineral_modifier=modifier, population=population, x=6, y=0)))
    for draw, expansion, count, region in product((0, 1, 4, 5, 32767), (0, 1), (0, 2047, 2048), (2, 66)):
        add("spawn", f"d{draw}-e{expansion}-n{count}-r{region}", **(spawn | dict(
            random_draw=draw, expansion=expansion, vehicle_count=count, region=region, x=7, y=7)))

    for band, contour, sea in product((2, 3), (0, 14, 15, 16, 31, 32, 33, 44, 45, 46, 59, 60,
                                              61, 74, 75, 76, 79, 80, 81, 255), (-5, -1, 0, 1, 5)):
        add("shoreline", f"band{band}-c{contour}-s{sea}", old_band=band, climate_low_bits=29,
            contour=contour, sea_level=sea, items=0x218014)
    for mask, band, sea in product([0, 0xFFFFFFFC] + [1 << bit for bit in range(2, 32)],
                                   (2, 3), (-1, 1)):
        add("shoreline", f"item{mask:x}-band{band}-s{sea}", old_band=band, climate_low_bits=6,
            contour=45, sea_level=sea, items=mask)

    pearls = dict(recipient=3, defeated_owner=0, killer_owner=3, apply_credit=1, credits=17,
                  prior_tally=0, life_state_bit=0, life_flags=0, planet=0, prototype=8, turn=45)
    for prototype, turn, flags, state in product((8, 9, 10, 14, 15),
                                                (0, 44, 45, 89, 90, 169, 170, 249, 250, 329, 330),
                                                range(4), range(2)):
        add("pearls", f"unit{prototype}-t{turn}-flag{flags}-s{state}",
            **(pearls | dict(prototype=prototype, turn=turn, life_flags=flags, life_state_bit=state)))
    for slot, defeated, killer, planet, prior, apply in product((1, 7), (0, 2), (False, True),
                                                               (-4, 0, 4), (0, 30), (0, 1)):
        add("pearls", f"f{slot}-v{defeated}-k{int(killer)}-p{planet}-sum{prior}-apply{apply}",
            **(pearls | dict(recipient=slot, defeated_owner=defeated, killer_owner=slot if killer else 0,
                              planet=planet, prior_tally=prior, apply_credit=apply, turn=80)))
    return {"version": 1, "name": "SMAX planetary climate and native husks", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "planet-events-climate.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
