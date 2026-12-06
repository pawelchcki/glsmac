#!/usr/bin/env python3
"""Generate synthetic garrison rosters and base psych boundary cases."""

from itertools import product
import json
from pathlib import Path

from economy.economy_garrison_original import ALGORITHM, FACILITIES, validate_input


def generate():
    cases = []
    seen = set()

    def add(identity, **changes):
        data = dict(population=8, support=0, police=0, talent=0, difficulty=3,
                    psych=0, faction_base_count=1, facilities=[], units=[])
        data.update(changes)
        validate_input(data)
        key = json.dumps(data, sort_keys=True)
        if key not in seen:
            cases.append({"id": identity, "algorithm": ALGORITHM, "input": data})
            seen.add(key)

    for rating, population in product(range(-6, 7), (1, 4, 9, 15)):
        counts = {0, 1, 2, 3, 4, 5, population - 1, population, population + 1}
        for n in sorted(counts):
            add(f"support.{rating}.{population}.{n}", support=rating, population=population,
                units=["infantry"] * n)
    for rating, position in product((-6, -4, -3, -2, -1, 0, 1, 2, 3, 6), range(6)):
        stack = ["infantry"] * 5
        stack.insert(position, "clean_infantry")
        add(f"clean.{rating}.{position}", support=rating, units=stack)

    # Mixed order exposes which vehicle incurred support and pacifism, and
    # whether the location of special police units changes the citizen rows.
    stacks = (
        ["aircraft"], ["aircraft"] * 3, ["police_infantry"],
        ["police_infantry", "infantry", "infantry", "aircraft", "aircraft"],
        ["infantry", "infantry", "aircraft", "aircraft", "police_infantry"],
        ["aircraft", "police_infantry", "clean_infantry", "police_infantry", "infantry"],
    )
    for police, i, pit in product(range(-6, 7), range(len(stacks)), (False, True)):
        add(f"police.{police}.{i}.{int(pit)}", police=police, units=stacks[i],
            facilities=["brood_pit"] if pit else [], difficulty=5)
    for difficulty, population, amount in product(range(6), (1, 5, 16),
                                                   (0, 1, 2, 3, 4, 7, 8, 15, 16, 31, 32, 80)):
        add(f"psych.{difficulty}.{population}.{amount}", difficulty=difficulty,
            population=population, psych=amount)
    for rating, psych in product(range(-4, 5), (0, 2, 6, 12)):
        add(f"talent.{rating}.{psych}", talent=rating, psych=psych, population=10,
            difficulty=5, units=["infantry", "police_infantry"])
    for count, difficulty, psych in product((1, 2, 8, 16, 32, 64, 96), (0, 3, 5), (0, 4, 16)):
        add(f"empire.{count}.{difficulty}.{psych}", faction_base_count=count, difficulty=difficulty,
            population=12, talent=-2, police=-4, units=["aircraft"] * 4, psych=psych)
    names = tuple(FACILITIES)
    for mask, amount in product(range(1 << len(names)), (0, 8)):
        facilities = [name for i, name in enumerate(names) if mask & (1 << i)]
        add(f"facility.{mask}.{amount}", facilities=facilities, population=12, talent=-1,
            police=-3, psych=amount, difficulty=5, units=stacks[3])
    return {"version": 1, "name": "economy-garrison", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "cases/economy-garrison.json"
    path.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
