#!/usr/bin/env python3
"""Generate the original unit speed, transport, cargo and drop range matrices."""

import itertools
import json
from pathlib import Path

from units_facilities.mobility_original import ALGORITHM


def generate():
    cases = []
    profiles = set()

    def add(case_id, query, **fields):
        values = {"query": query, **fields}
        profile = json.dumps(values, sort_keys=True)
        if profile not in profiles:
            cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values})
            profiles.add(profile)

    base_speed = {"design": 64, "faction": 1, "chassis": 1, "chassis_speed": 5,
                  "reactor": 1, "damage": 0, "morale": 3, "road_rate": 3,
                  "abilities": [], "transport_mode": False, "psi_offense": False,
                  "cloudbase_owner": None, "maritime_owner": None}

    def speed(case_id, **changes):
        add(case_id, "speed", **(base_speed | changes))

    for chassis, reactor in itertools.product(range(9), range(1, 5)):
        hp = 10 * reactor
        for damage in sorted({0, 1, hp // 2 - 1, hp // 2, hp // 2 + 1, hp - 1, hp, 255}):
            speed(f"speed-damage-{chassis}-r{reactor}-d{damage}",
                  chassis=chassis, reactor=reactor, damage=damage)

    flags = ("air_superiority", "antigrav", "fuel_nanocells", "slow")
    for chassis, reactor, transport in itertools.product(range(5, 9), (1, 4), (False, True)):
        for mask in range(16):
            abilities = [name for bit, name in enumerate(flags) if mask & (1 << bit)]
            speed(f"speed-air-{chassis}-r{reactor}-transport{int(transport)}-mask{mask}",
                  chassis=chassis, chassis_speed=8, reactor=reactor,
                  transport_mode=transport, abilities=abilities)

    for chassis, design, faction, owner in itertools.product((0, 3, 5), (1, 64, 128, 511),
                                                            (1, 7), (None, 1, 2, 7)):
        speed(f"speed-project-{chassis}-d{design}-f{faction}-o{owner}", chassis=chassis,
              design=design, faction=faction, cloudbase_owner=owner, maritime_owner=owner)

    for chassis, cloudbase, maritime in itertools.product((1, 3, 5), (None, 1, 7), (None, 1, 7)):
        speed(f"speed-independent-{chassis}-cloud{cloudbase}-sea{maritime}", chassis=chassis,
              design=64, faction=7, cloudbase_owner=cloudbase, maritime_owner=maritime)

    for design, psi, morale, rate in itertools.product((9, 15, 19, 63, 64), (False, True), (5, 6), (1, 3, 12)):
        speed(f"speed-elite-d{design}-psi{int(psi)}-m{morale}-rate{rate}", design=design,
              psi_offense=psi, morale=morale, road_rate=rate)

    for chassis, rule_speed, flag in itertools.product((1, 3, 5), (1, 2, 98, 99, 100, 127),
                                                      ("antigrav", "slow", "heavy_transport")):
        speed(f"speed-limit-{chassis}-{rule_speed}-{flag}", chassis=chassis, chassis_speed=rule_speed,
              abilities=[flag])

    ability_sets = ([], ["slow"], ["heavy_transport"], ["heavy_transport", "slow"])
    for chassis, capacity, reactor, abilities in itertools.product(
            range(9), (0, 1, 2, 3, 4, 7, 8, 255), range(1, 5), ability_sets):
        add(f"transport-{chassis}-c{capacity}-r{reactor}-{'-'.join(abilities) or 'plain'}",
            "transport", chassis=chassis, chassis_cargo=capacity, reactor=reactor, abilities=abilities)

    for design, capacity, psi, morale in itertools.product(
            (9, 14, 15, 16, 63, 64, 511), (0, 1, 4, 255), (False, True), range(7)):
        add(f"cargo-d{design}-c{capacity}-psi{int(psi)}-m{morale}", "cargo", design=design,
            stored_capacity=capacity, psi_offense=psi, morale=morale)

    for faction in range(1, 8):
        rival = faction % 7 + 1
        for width, height in ((4, 2), (64, 32), (40, 80), (64, 64)):
            for tech in (-2, -1, 0, 42, 87, 88):
                for owners in (0, 1 << rival, 1 << faction):
                    for elevator in (None, faction, rival):
                        add(f"drop-f{faction}-{width}x{height}-t{tech}-o{owners}-e{elevator}", "drop",
                            faction=faction, width=width, height=height, ordinary_range=8, orbital_tech=tech,
                            tech_owners=owners, elevator_owner=elevator)
    for ordinary_range in (1, 9, 64, 65, 500):
        for elevator in (None, 7):
            add(f"drop-rule-{ordinary_range}-e{elevator}", "drop", faction=7, width=64, height=40,
                ordinary_range=ordinary_range, orbital_tech=-2, tech_owners=0, elevator_owner=elevator)

    sites = ("open", "base", "airbase", "escort", "carrier")
    for (chassis, endurance), turns, spent, site in itertools.product(
            ((5, 2), (5, 4), (6, 1), (7, 0), (8, 1)),
            (0, 1, 2, 3, 255), (0, 29, 30, 31, 255), sites):
        add(f"fuel-ch{chassis}-range{endurance}-turn{turns}-spent{spent}-{site}", "fuel",
            chassis=chassis, range_turns=endurance, movement_turns=turns, moves_spent=spent,
            site=site, reactor=1, damage=0)
    for chassis, reactor in itertools.product((5, 6), range(1, 5)):
        for damage in (0, 7 * reactor - 1, 7 * reactor, 10 * reactor - 1):
            add(f"fuel-damage-ch{chassis}-r{reactor}-d{damage}", "fuel", chassis=chassis,
                range_turns=1, movement_turns=0, moves_spent=0, site="open",
                reactor=reactor, damage=damage)
    for turns in (0, 253, 254, 255):
        add(f"fuel-range255-turn{turns}", "fuel", chassis=5, range_turns=255,
            movement_turns=turns, moves_spent=0, site="open", reactor=1, damage=0)

    return {"version": 1, "name": "SMAX unit movement, cargo capacity and orbital range", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "units-facilities-mobility.json"
    path.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
