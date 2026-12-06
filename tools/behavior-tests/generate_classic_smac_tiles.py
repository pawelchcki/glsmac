"""Generate Classic base, worker and Former fixtures without original assets."""

import argparse
from itertools import product
import json
from pathlib import Path

from economy.generate_cases import suite as base_suite
from economy.generate_worker_resources import suite as land_worker_suite
from classic_smac.tiles import BONUSES, FORMER, LAND, SEA, WORKER


def suite():
    cases = base_suite()["cases"] + land_worker_suite()["cases"]

    def add(algorithm, case_id, data):
        cases.append({"id": case_id, "algorithm": algorithm, "input": data})

    default = dict(altitude=3, rainfall=0, rockiness=0, surface="bare", bonus="none", river=False,
                   planet=0, fungus_potential=[0, 0, 0], lift_caps=False)
    seen = set()

    def worker(**changes):
        data = default | changes
        key = json.dumps(data, sort_keys=True)
        if key not in seen:
            add(WORKER, f"worker-{data['surface']}-{len(seen):04d}", data)
            seen.add(key)

    for altitude, rain, rocks, surface in product((3, 5, 7), range(3), range(3), LAND):
        worker(altitude=altitude, rainfall=rain, rockiness=rocks, surface=surface)
    for surface, bonus, river, caps in product(LAND, BONUSES, (False, True), (False, True)):
        worker(altitude=6, rainfall=2, rockiness=1, surface=surface, bonus=bonus, river=river, lift_caps=caps)
    for altitude, surface, bonus, caps in product(range(3), SEA, BONUSES, (False, True)):
        worker(altitude=altitude, surface=surface, bonus=bonus, lift_caps=caps)
    for altitude, planet, potential in product((1, 2, 3), range(-4, 5), ([0, 0, 0], [1, 2, 3], [4, 5, 6])):
        worker(altitude=altitude, planet=planet, fungus_potential=potential, surface="fungus")

    default_work = dict(action=0, altitude=3, rockiness=0, items=[], rule_turns=4, advanced_rule_turns=9,
                        moves_spent=0, work_done=0, super_former=False, fungicidal=False,
                        weather_paradigm=False, xenoempathy_dome=False)
    work_inputs = set()

    def former(**changes):
        data = default_work | changes
        key = json.dumps(data, sort_keys=True)
        if key not in work_inputs:
            add(FORMER, f"former-{data['action']:02d}-{len(work_inputs):04d}", data)
            work_inputs.add(key)

    for action, altitude, super_former, weather, moves in product(range(19), (2, 3), (False, True),
                                                                 (False, True), (0, 3)):
        former(action=action, altitude=altitude, super_former=super_former, weather_paradigm=weather,
               moves_spent=moves)
    for action, terrain, rocks, items in product((0, 3, 5, 6), (2, 3), range(3),
                                                ([], ["farm"], ["road"], ["forest", "river", "fungus"])):
        former(action=action, altitude=terrain, rockiness=rocks, items=items, moves_spent=3)
    for action, rate, done, moves in product((0, 3, 16, 17), (1, 7, 32), (0, 1, 3, 255), (0, 1, 3)):
        former(action=action, rule_turns=rate, work_done=done, moves_spent=moves)
    for action, rate, fungicidal, dome in product((10, 11), (1, 5, 12, 31), (False, True), (False, True)):
        former(action=action, rule_turns=rate, fungicidal=fungicidal, xenoempathy_dome=dome)
    return {"version": 1, "name": "Classic tile resources and Former work", "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("cases") / "classic-smac-tiles.json")
    args = parser.parse_args()
    args.output.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
