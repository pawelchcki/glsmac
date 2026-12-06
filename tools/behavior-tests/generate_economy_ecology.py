#!/usr/bin/env python3
"""Generate synthetic base-radius ecology and clean-mineral boundary cases."""

from itertools import product
import json
from pathlib import Path

from economy.economy_ecology_original import ALGORITHM, ITEMS, validate_input

BASE = dict(minerals=48, clean_mineral_modifier=0, planet=0, difficulty=3, native_life=1,
            tech_ranking=80, transcendent_techs=0, convoy_in=0, convoy_out=0, unit_upkeep=0,
            facilities=[], tiles=[])


def generate():
    cases = []
    seen = set()

    def add(label, **changes):
        data = dict(BASE, **changes)
        validate_input(data)
        key = json.dumps(data, sort_keys=True)
        if key not in seen:
            cases.append({"id": label, "algorithm": ALGORITHM, "input": data})
            seen.add(key)

    for index, (items, worked, facilities) in enumerate(product(
        [[item] for item in ITEMS] + [["road", "magtube", "mine"], ["farm", "soil_enricher", "solar"]],
        [False, True], [[], ["tree_farm"], ["hybrid_forest"], ["tree_farm", "hybrid_forest"]],
    )):
        tiles = [dict(slot=i, items=items, worked=worked) for i in range(1, 21)]
        add(f"ecology-radius-{index:03}", tiles=tiles, facilities=facilities)

    for slot in range(21):
        add(f"ecology-single-{slot:02}", tiles=[dict(slot=slot, items=["thermal_borehole"], worked=True)])
    for index, (modifier, delta, planet) in enumerate(product([0, 1, 8, 32, 64], [-2, -1, 0, 1, 2, 8],
                                                             [-4, -3, 0, 2, 3])):
        add(f"ecology-clean-{index:03}", clean_mineral_modifier=modifier,
            minerals=16 + modifier + delta, planet=planet)

    for index, (mask, minerals) in enumerate(product(range(16), [15, 17, 33, 99])):
        names = ["nanoreplicator", "quantum_converter", "centauri_preserve", "temple_of_planet"]
        add(f"ecology-facility-{index:03}", facilities=[n for i, n in enumerate(names) if mask & 1 << i],
            minerals=minerals, unit_upkeep=5, convoy_out=2, convoy_in=3)
    for index, (difficulty, life, planet) in enumerate(product(range(6), range(3), [-6, -2, 0, 1, 6])):
        add(f"ecology-world-{index:03}", difficulty=difficulty, native_life=life, planet=planet,
            facilities=["robotic_assembly_plant", "genejack_factory"], tech_ranking=95,
            transcendent_techs=9, tiles=[dict(slot=2, items=["forest"], worked=True)])

    for i, minerals in enumerate([0, 1, 15, 16, 17, 48, 200]):
        add(f"ecology-ledger-{i}", minerals=minerals, unit_upkeep=32, convoy_out=16, convoy_in=3)
    return {"version": 1, "name": "economy-ecology", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).parent / "cases/economy-ecology.json"
    path.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
