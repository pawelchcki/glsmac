#!/usr/bin/env python3
"""Generate synthetic probe morale, defense and formatted rate fixtures."""

from itertools import product
import json
from pathlib import Path

from diplomacy_probe.morale_original import ALGORITHM


def tech(slot, owners, improves=True, prereqs=(-1, -1)):
    return dict(id=slot, owners=owners, improves_probe=improves, prerequisites=list(prereqs))


def suite():
    cases = []
    baseline = dict(actor=1, target=7, unit_morale=0, actor_probe=0, target_probe=0,
                    telepathic_matrix="absent", technologies=[], target_base="none",
                    algorithmic_enhancement=False, hunter_seeker=False, risk=1)

    def add(label, **fields):
        cases.append(dict(id=label, algorithm=ALGORITHM, input=baseline | fields))

    for morale, rating, host, ntech in product(range(7), range(-4, 5),
                                                ("absent", "rival", "own"), (0, 1, 3)):
        add(f"training-m{morale}-p{rating}-{host}-t{ntech}", unit_morale=morale,
            actor_probe=rating, telepathic_matrix=host,
            technologies=[tech(slot, 2) for slot in (0, 43, 87)[:ntech]])

    for morale, rating, base, mode, risk in product(
        range(2, 7), (-4, -2, -1, 0, 1, 3, 4), ("none", "ordinary", "covert_ops"),
        ("standard", "enhanced", "bypass"), (-1, 0, 1, 2),
    ):
        add(f"rates-m{morale}-p{rating}-{base}-{mode}-r{risk}", actor=2,
            unit_morale=morale, target_probe=rating, target_base=base,
            algorithmic_enhancement=mode != "standard", hunter_seeker=mode == "bypass", risk=risk)

    for slot, owner, flag, prereq in product(
        (0, 1, 43, 87, 88), (0, 8, 128, 136), (False, True),
        ((-1, -1), (-2, -1), (-1, -2), (0, -2), (0, 1)),
    ):
        add(f"tech-{slot}-{owner}-{int(flag)}-{prereq[0]}-{prereq[1]}", actor=3,
            unit_morale=2, technologies=[tech(slot, owner, flag, prereq)])

    for actor, target in product(range(1, 8), repeat=2):
        if actor != target:
            add(f"factions-{actor}-{target}", actor=actor, target=target, unit_morale=1,
                actor_probe=1, target_probe=-2, risk=2, telepathic_matrix="own",
                technologies=[tech(87, 1 << actor)], target_base="covert_ops")

    return dict(version=1, name="Probe team morale and published mission rates", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "diplomacy-probe-morale.json"
    document = suite()
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(document['cases'])} probe morale and mission-rate cases")
