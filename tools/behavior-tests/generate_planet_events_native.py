"""Generate controlled native capture, agitation, stack and movement fixtures."""

from itertools import product
import json
from pathlib import Path

from planet_events.native_original import ALGORITHM, NATIVE_TYPES


def generate():
    baseline = dict(faction=1, target_owner=0, triad=0, attack_flags=2,
                    planet=1, base_planet=0, active=1, morale=2, moves_spent=0,
                    faction_flags=0, target_flags=0, agitation_owner=0, eco_damage=0,
                    near_pop=3, near_owner=1, installations=0, turn=45, seed=1,
                    stack=[8], target_slot=1)
    cases = []
    seen = set()

    def add(case_id, **changes):
        values = baseline | changes
        key = json.dumps(values, sort_keys=True)
        if key not in seen:
            cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values})
            seen.add(key)

    # Same seed under every population pressure and effective PLANET value.
    for seed, planet, active in product(range(16), (1, 2, 3, 4), (0, 1, 5, 10, 11, 255)):
        add(f"odds-s{seed}-p{planet}-n{active}", seed=seed, planet=planet, active=active)
    for seed in range(16, 144):
        add(f"crowded-s{seed}", seed=seed, planet=4, active=255)
    for turn, seed, active in product((0, 4, 5, 9, 10, 99, 100, 499, 500, 999, 1000),
                                      (1, 8, 41, 96, 0xFFFFFFFF), (1, 10, 11)):
        add(f"turn-{turn}-s{seed}-n{active}", turn=turn, active=active, seed=seed, planet=4)
    for proto, owner, triad, planet, mode in product((7, 8, 9, 10, 14, 15, 19),
                                                      (0, 4), range(3), (-1, 0, 1), (0, 2)):
        add(f"gate-unit{proto}-o{owner}-tr{triad}-p{planet}-m{mode}",
            stack=[proto], target_owner=owner, triad=triad, planet=planet, attack_flags=mode)
    for base_planet, active, spent, morale, triad in product((-1, 0, 1), (0, 1),
                                                              (0, 1, 2, 3, 4, 255),
                                                              (0, 5, 6), (0, 1)):
        add(f"movement-p{base_planet}-n{active}-spent{spent}-m{morale}-tr{triad}",
            base_planet=base_planet, active=active, moves_spent=spent, morale=morale, triad=triad)
    for faction in range(1, 8):
        other = 1 if faction == 7 else faction + 1
        for owner, eco, agitation, flags in product((faction, other), (0, 1, 255),
                                                    (0, faction, other), (0, 0x2000)):
            add(f"agitation-f{faction}-o{owner}-eco{eco}-a{agitation}-flags{flags}",
                faction=faction, near_owner=owner, eco_damage=eco,
                agitation_owner=agitation, target_flags=flags, active=0, base_planet=1)
    # Position the attacked unit at each possible link in mixed-length stacks.
    for length in (1, 2, 3, 5, 8):
        stack = [NATIVE_TYPES[index % len(NATIVE_TYPES)] for index in range(length)]
        for slot, owner, pop, turn in product(range(1, length + 1), (1, 6), (2, 3, 4), (44, 250)):
            add(f"stack-l{length}-slot{slot}-o{owner}-pop{pop}-t{turn}",
                stack=stack, target_slot=slot, near_owner=owner, near_pop=pop,
                turn=turn, base_planet=1, active=0)
    # Independent ownership/installation bits under identical random inputs.
    for mask, seed, flags in product(range(16), (0, 8, 14), (0, 0x8000)):
        add(f"project-mask{mask}-s{seed}-flags{flags}", installations=mask,
            seed=seed, faction_flags=flags, target_flags=24, stack=[10, 9], target_slot=2)
    return {"version": 1, "name": "SMAX native capture decision and stack transfer", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "planet-events-native.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
