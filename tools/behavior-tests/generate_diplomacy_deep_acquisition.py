#!/usr/bin/env python3
"""Build synthetic acquisition, research, preference and setup matrices."""

import argparse
from itertools import product
import json
from pathlib import Path

from diplomacy_deep.acquisition_original import ALGORITHM, validate_case


def build_suite():
    cases = []

    def add(case_id, operation, **values):
        case = {"id": case_id, "algorithm": ALGORITHM, "input": {"operation": operation, **values}}
        validate_case(case)
        cases.append(case)

    # Exhaust every player ownership mask for Secrets, with/without the Datalinks.
    for mask, project in product(range(0, 256, 2), (0, 7)):
        add(f"datalinks-{mask}-{project}", "grant", faction=1, tech=48, owners=mask, flags=1,
            source=0, project_owner=project, share_owner=6, share_threshold=0, turn=20, researching=True)

    # Isolate rule-driven sharing from project-driven sharing and exercise both together.
    for threshold, donors, project in product(range(1, 8), range(7), (0, 5, 7)):
        mask = sum(1 << slot for slot in range(2, 2 + donors))
        add(f"share-{threshold}-{donors}-{project}", "grant", faction=1, tech=25, owners=mask,
            flags=452, source=2, project_owner=project, share_owner=7, share_threshold=threshold,
            turn=20, researching=True)

    # First/late discovery, root/expansion/final table rows and five source encodings.
    for faction, tech, source, turn in product((1, 4, 7), (0, 47, 48, 78, 87, 88),
                                               (-2, -1, 0, 2, 6), (0, 20)):
        add(f"grant-{faction}-{tech}-{source}-{turn}", "grant", faction=faction, tech=tech,
            owners=0 if turn or source <= 0 else 1 << source, flags=453, source=source,
            project_owner=0, share_owner=3, share_threshold=0, turn=turn, researching=source <= 0)

    # Include the cached price exactly, one point on either side, excess credit, and
    # already-accumulated labs. Human Brain is optionally tagged as a first discovery.
    for labs, credit, secrets, owners, defer in product((0, 1, 19, 20, 21),
            (-1, 0, 1, 2, 19, 20, 21, 100), (False, True), (0, 4), (False, True)):
        add(f"labs-{labs}-{credit}-{int(secrets)}-{owners}-{int(defer)}", "research", faction=1,
            starting_labs=labs, cost=20, credit=credit, secrets=secrets, owners=owners, defer=defer)

    for priorities, rotation, human in product(range(16), range(4), (False, True)):
        for seed in (0, 1, 0xffffffff):
            add(f"pick-{priorities}-{rotation}-{int(human)}-{seed}", "pick", faction=3, known=0,
                priorities=priorities, rotation=rotation, human=human, seed=seed)
    for mask, human in product(range(1, 16), (False, True)):
        add(f"pick-known-{mask}-{int(human)}", "pick", faction=5, known=mask, priorities=15,
            rotation=0, human=human, seed=17)

    for faction, turn, expansion, alien, configured in product(
            (1, 4, 7), (0, 1), (False, True), (False, True), (False, True)):
        for existing in (0, 1 << faction):
            add(f"setup-{faction}-{turn}-{int(expansion)}-{int(alien)}-{int(configured)}-{existing}",
                "setup", faction=faction, turn=turn, expansion=expansion, alien=alien,
                configured_bonus=configured, initial_owners=existing)

    return {"version": 1, "name": "SMAX technology acquisition and research", "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("cases")
                        / "diplomacy-deep-acquisition.json")
    args = parser.parse_args()
    args.output.write_text(json.dumps(build_suite(), indent=2) + "\n", encoding="utf-8")
