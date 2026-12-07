#!/usr/bin/env python3
"""Generate synthetic single-Former estimates and elevation fee inputs."""

import argparse
from itertools import product
import json
from pathlib import Path


WORK = "world.former_work_estimate.v1"
FEE = "world.elevation_fee.v1"
OUTPUT = Path(__file__).with_name("cases") / "world-terraform.json"


def suite():
    cases = []
    seen = set()
    work = dict(action=0, altitude=3, rockiness=0, items=[], rule_turns=4, advanced_rule_turns=9,
                moves_spent=0, work_done=0, super_former=False, fungicidal=False,
                weather_paradigm=False, xenoempathy_dome=False)
    fee = dict(altitude=3, bases=[], flat_map=True, fungus=False, doctrine_air_known=False,
               discount=False, pact=False)

    def add(algorithm, family, **fields):
        data = (work if algorithm == WORK else fee) | fields
        key = (algorithm, json.dumps(data, sort_keys=True))
        if key not in seen:
            cases.append(dict(id=f"{family}-{len(cases):04d}", algorithm=algorithm, input=data))
            seen.add(key)

    for action, altitude, super_former, weather, moves in product(
            range(19), (2, 3), (False, True), (False, True), (0, 3)):
        add(WORK, "order", action=action, altitude=altitude, super_former=super_former,
            weather_paradigm=weather, moves_spent=moves)

    surfaces = ([], ["river"], ["forest"], ["fungus"], ["forest", "river", "fungus"])
    for action, altitude, rocky, items, road in product((3, 5, 6), (1, 2, 3), range(3), surfaces, (False, True)):
        add(WORK, "terrain", action=action, altitude=altitude, rockiness=rocky,
            items=items + (["road"] if road else []), moves_spent=3)

    for action, rate, super_former, fungicidal, dome, weather in product(
            (10, 11), (1, 5, 12, 31), (False, True), (False, True), (False, True), (False, True)):
        add(WORK, "fungal-project", action=action, rule_turns=rate, super_former=super_former,
            fungicidal=fungicidal, xenoempathy_dome=dome, weather_paradigm=weather)
    for action, rate, done, moves in product((0, 3, 16, 17), (1, 7, 32), (0, 1, 2, 3, 7, 255), (0, 1, 2, 3)):
        add(WORK, "progress", action=action, rule_turns=rate, work_done=done, moves_spent=moves)
    for action, altitude, occupied, advanced in product((0, 5), (2, 3), (False, True), (1, 4, 17, 32)):
        items = (["farm"] if action == 0 else ["road"]) if occupied else []
        add(WORK, "advanced-rule", action=action, altitude=altitude, items=items, advanced_rule_turns=advanced)

    own = dict(x=14, y=2, owner=1, population=3)
    foreign = dict(x=4, y=2, owner=2, population=12)
    layouts = ([], [own], [foreign], [own, foreign], [foreign, own | {"x": 254}])
    for altitude, fungus, known, discount, bases in product(
            range(8), (False, True), (False, True), (False, True), layouts):
        add(FEE, "elevation", altitude=altitude, fungus=fungus, doctrine_air_known=known,
            discount=discount, bases=bases)

    for x, flat, y in product((0, 2, 4, 6, 126, 128, 130, 132, 198, 200, 202, 204, 254),
                              (False, True), (2, 4)):
        add(FEE, "distance", flat_map=flat, bases=[own | {"x": x, "y": y}])
    for altitude, near, own_pop, rival_pop, pact in product(
            (0, 2, 3, 7), (0, 1, 3), (1, 9), (1, 12, 64), (False, True)):
        add(FEE, "foreign-base", altitude=altitude, pact=pact, fungus=True, bases=[
            own | {"x": 204, "population": own_pop},
            foreign | {"x": 2 + 2 * near, "population": rival_pop},
        ])
    for first, last, flat, reverse in product((3, 21), (251, 253), (False, True), (False, True)):
        bases = [own | {"x": first, "y": 3}, foreign, own | {"x": last, "y": 1, "population": 1}]
        add(FEE, "multiple-bases", flat_map=flat, bases=bases[::-1] if reverse else bases)

    return dict(version=1, name="Former work estimates and elevation fees",
                description="Read-only Former estimates, work contributions and elevation credit quotes "
                            "for explicit synthetic human-faction fixtures.", cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    args.output.write_text(json.dumps(suite(), separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
