#!/usr/bin/env python3
"""Generate synthetic Workshop row and upgrade quote inputs."""

from itertools import combinations, product
import json
from pathlib import Path


PROTOTYPE = "unit.prototype_ability_cost.v1"
UPGRADE = "unit.upgrade_energy_quote.v1"
COMPONENTS = dict(chassis_id=2, weapon_id=8, armor_id=6, triad=0, missile=False,
                  chassis_cost=4, weapon_cost=7, armor_cost=3, reactor=1,
                  offense=4, weapon_mode=0)


def ability(slot, code, land=False):
    return {"slot": slot, "cost_code": code, "land_surcharge": land}


def prototypes():
    def case(name, abilities, **components):
        return {"id": name, "algorithm": PROTOTYPE,
                "input": {"components": COMPONENTS | components, "abilities": abilities}}

    for code, triad, reactor, land in product(range(-7, 9), range(3), range(1, 5), (False, True)):
        yield case(f"single-code{code}-triad{triad}-r{reactor}-land{int(land)}",
                   [ability(28, code, land)], triad=triad, reactor=reactor)
    for slot in range(29):
        yield case(f"single-slot{slot}", [ability(slot, 3, True)], chassis_id=0)
    for index, (first, second) in enumerate(combinations(range(29), 2)):
        yield case(f"paired-slot{first}-{second}",
                   [ability(first, first % 16 - 7, bool(first % 2)),
                    ability(second, second % 16 - 7, bool(second % 2))],
                   chassis_id=index % 9, weapon_id=index % 26, armor_id=index % 14,
                   triad=index % 3, reactor=1 + (index // 3) % 4,
                   weapon_mode=index % 15, chassis_cost=1 + index % 32,
                   weapon_cost=1 + (5 * index) % 32, armor_cost=1 + (7 * index) % 32)
    for first, second in product((-7, -4, -1, 0, 1, 8), repeat=2):
        yield case(f"paired-codes{first}-{second}", [ability(0, first), ability(28, second)])
    for offense, mode, reactor in product((-1, 98, 99, 100, 127), (0, 2, 11, 14), (1, 4)):
        yield case(f"missile-offense{offense}-mode{mode}-r{reactor}",
                   [ability(0, -1), ability(28, 1, True)], missile=True, offense=offense,
                   triad=2, weapon_mode=mode, reactor=reactor)
    for (chassis, weapon, armor), code in product(
            ((1, 1, 1), (32, 1, 1), (1, 32, 1), (1, 1, 32), (32, 32, 32),
             (3, 5, 3), (3, 6, 3), (3, 7, 3)), range(-7, 0)):
        yield case(f"component-c{chassis}-w{weapon}-a{armor}-code{code}",
                   [ability(12, code)], chassis_cost=chassis, weapon_cost=weapon, armor_cost=armor)


def upgrades():
    def case(name, source_id=1, target_id=64, rows=7, prototyped=True, faction=1, project=None,
             source_components=(4, 4, 4), target_components=(4, 4, 4)):
        keys = ("chassis_speed", "weapon_cost", "armor_cost")
        source = dict(zip(keys, source_components, strict=True), design_id=source_id)
        target = dict(zip(keys, target_components, strict=True), design_id=target_id,
                      stored_rows=rows, prototyped=prototyped)
        return {"id": name, "algorithm": UPGRADE, "input": {
            "faction_id": faction, "source": source, "target": target, "nano_factory": project}}

    projects = (("absent", None), ("owned", {"base_id": 7, "owner": 1}),
                ("rival", {"base_id": 0, "owner": 7}))
    for target, rows, prototyped, (label, project) in product(
            (0, 63, 64, 65, 511), (0, 1, 2, 3, 7, 8, 15, 16, 127, 254, 255),
            (False, True), projects):
        yield case(f"quote-slot{target}-rows{rows}-built{int(prototyped)}-{label}",
                   target_id=target, rows=rows, prototyped=prototyped, project=project)
    for speed, weapon, armor, (label, project) in product(
            (1, 3, 4, 5, 32), (1, 3, 4, 5, 32), (1, 3, 4, 5, 32), projects):
        yield case(f"quote-speed{speed}-weapon{weapon}-armor{armor}-{label}",
                   target_components=(speed, weapon, armor), source_id=2, project=project)
    for faction, base in product(range(1, 8), range(8)):
        yield case(f"quote-player{faction}-base{base}", source_id=0, target_id=511,
                   faction=faction, project={"base_id": base, "owner": faction},
                   source_components=(32, 1, 16), target_components=(1, 32, 16))


def suite():
    return {"version": 1, "name": "Workshop prototype and unit upgrade costs",
            "cases": [*prototypes(), *upgrades()]}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "world-design-costs.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
