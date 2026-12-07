#!/usr/bin/env python3
"""Generate synthetic base morale and lifecycle fixtures."""

from itertools import product
import json
from pathlib import Path

from combat.combat_morale_original import ALGORITHM, FACILITIES


TRAINING = ("command_nexus", "maritime_control_center", "cloudbase_academy", "cyborg_factory")
NATIVE = ("xenoempathy_dome", "pholus_mutagen", "voice_of_planet", "cyborg_factory",
          "dream_twister", "neural_amplifier")


def project_matrix(projects):
    for states in product((None, "rival", "own"), repeat=len(projects)):
        yield {name: state for name, state in zip(projects, states) if state}


def suite():
    cases = []

    def add(case_id, base_slot=0, faction_id=1, pending_morale=0, faction_psi=0,
            facilities=(), projects=None):
        values = dict(base_slot=base_slot, faction_id=faction_id, pending_morale=pending_morale,
                      faction_psi=faction_psi, facilities=list(facilities), projects=projects or {})
        cases.append(dict(id=case_id, algorithm=ALGORITHM, input=values))

    for mask in range(1 << len(FACILITIES)):
        selected = [name for i, name in enumerate(FACILITIES) if mask & (1 << i)]
        add(f"facilities-{mask:03x}", facilities=selected)

    for index, projects in enumerate(project_matrix(TRAINING)):
        for rating in (-2, -1):
            add(f"training-{index:02d}-rating{rating}", base_slot=1, faction_id=2,
                pending_morale=rating, projects=projects)

    for index, projects in enumerate(project_matrix(NATIVE)):
        add(f"native-{index:03d}", base_slot=2, faction_id=3, projects=projects)

    # Matched factor pairs supplement the exhaustive single-domain matrices.
    for index, (rating, psi) in enumerate(product(range(-4, 5), (-50, -1, 0, 1, 50))):
        for overlap in (False, True):
            add(f"combined-{index:02d}-{int(overlap)}", base_slot=1, faction_id=7,
                pending_morale=rating, faction_psi=psi, facilities=FACILITIES,
                projects={name: "own" for name in (*TRAINING, *NATIVE)} if overlap else {})

    return dict(version=1, name="Base morale and lifecycle modifiers", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "combat-morale.json"
    document = suite()
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(document['cases'])} synthetic base morale cases")
