#!/usr/bin/env python3
"""Generate synthetic original repair-phase and monolith inputs."""

from itertools import product
import json
from pathlib import Path

from units_facilities.repair_original import ALGORITHM, FACILITIES, PROJECTS, UNITS


def generate():
    cases = []
    seen = set()

    def add(case_id, action="repair_phase", unit="land", reactor=1, damage=7, sentry=False, **changes):
        values = dict(action=action, unit=unit, reactor=reactor, damage=damage, sentry=sentry)
        if action == "repair_phase":
            values.update(site="open", friendly=False, facility="none", project="none",
                          host="absent", moved=False)
        else:
            values.update(prior_upgrade=False, multiplayer_active=False)
        values.update(changes)
        key = tuple(values.items())
        if key not in seen:
            cases.append(dict(id=case_id, algorithm=ALGORITHM, input=values))
            seen.add(key)

    # Every live damage value at every reactor class, with/without sentry.
    for reactor in range(1, 5):
        for damage, sentry in product(range(10 * reactor), (False, True)):
            add(f"field-r{reactor}-d{damage}-s{int(sentry)}", reactor=reactor, damage=damage, sentry=sentry)

    for unit, site, friendly, moved in product(
            ("land", "sea", "air", "worms", "isle", "locusts", "colony", "ogre1", "ogre2", "ogre3"),
            ("open", "fungus", "deep_fungus", "bunker", "airbase", "monolith", "base", "rioting_base"),
            (False, True), (False, True)):
        add(f"site-{unit}-{site}-f{int(friendly)}-m{int(moved)}", unit=unit,
            site=site, friendly=friendly, moved=moved, damage=9, sentry=True)

    for unit, facility, site, reactor in product(
            ("land", "sea", "air", "worms"), FACILITIES, ("base", "rioting_base"), (1, 4)):
        add(f"local-{unit}-{facility}-{site}-r{reactor}", unit=unit, reactor=reactor,
            damage=10 * reactor - 1, site=site, facility=facility, friendly=True)

    for unit, project, host, site in product(
            ("land", "sea", "air", "worms"), PROJECTS, ("own", "rival"),
            ("open", "fungus", "base", "rioting_base")):
        add(f"project-{unit}-{project}-{host}-{site}", unit=unit, reactor=2,
            damage=17, site=site, project=project, host=host)

    for unit, reactor, prior, damage_type in product(UNITS, (1, 4), (False, True), ("fresh", "one", "critical")):
        damage = {"fresh": 0, "one": 1, "critical": 10 * reactor - 1}[damage_type]
        add(f"monolith-{unit}-r{reactor}-up{int(prior)}-{damage_type}", action="monolith",
            unit=unit, reactor=reactor, damage=damage, prior_upgrade=prior)

    for unit, sentry, multiplayer_active in product(UNITS, (False, True), (False, True)):
        add(f"monolith-order-{unit}-s{int(sentry)}-mp{int(multiplayer_active)}", action="monolith",
            unit=unit, damage=7, sentry=sentry, multiplayer_active=multiplayer_active)

    return dict(version=1, name="Faction repair phase and monolith healing checkpoints", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "units-facilities-repair.json"
    path.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
