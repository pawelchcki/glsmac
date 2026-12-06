#!/usr/bin/env python3
"""Generate the synthetic strategic psi component inputs."""

import itertools
import json
from pathlib import Path

from combat.combat_psi_original import ALGORITHM


def suite():
    cases = []
    profiles = set()

    def add(case_id, faction, percent, ratings, ratio, twister, amplifier):
        profile = (faction, percent, ratings, ratio, twister, amplifier)
        if profile in profiles:
            return
        profiles.add(profile)
        values = {
            "faction": faction,
            "faction_psi_percent": percent,
            "enemy_best_weapon": ratings[0],
            "enemy_best_armor": ratings[1],
            "land_psi_offense": ratio[0],
            "land_psi_defense": ratio[1],
            "dream_twister_owner": twister,
            "neural_amplifier_owner": amplifier,
        }
        cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values})

    percentages = (-100, -99, -50, -25, -1, 0, 1, 25, 50, 99, 100)
    for i, percent in enumerate(percentages):
        for j, ratings in enumerate(((0, 1), (2, 3), (12, 8), (99, 13))):
            faction = 1 + (i + j) % 7
            owners = (None, faction, 1 + faction % 7)
            for twister, amplifier in itertools.product(range(3), repeat=2):
                add(f"psi-projects-{i}-{j}-{twister}-{amplifier}", faction, percent, ratings,
                    (3, 2), owners[twister], owners[amplifier])

    ratios = ((1, 1), (3, 2), (2, 3), (7, 8), (8, 7), (1, 8), (8, 1))
    ratings = ((0, 0), (0, 99), (1, 1), (2, 7), (3, 8), (8, 3), (98, 99), (99, 0))
    for i, ratio in enumerate(ratios):
        for j, rating in enumerate(ratings):
            faction = 1 + (i + j) % 7
            for percent in (-99, -25, 0, 25, 100):
                add(f"psi-ratio-{i}-ratings-{j}-pct-{percent}", faction, percent, rating,
                    ratio, faction, faction)
    return {"version": 1, "name": "SMAX strategic psi weapon and armor scores", "cases": cases}


if __name__ == "__main__":
    output = Path(__file__).with_name("cases") / "combat-psi.json"
    output.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
