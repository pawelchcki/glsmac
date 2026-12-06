"""Generate installed-facility maintenance, rounding and shortfall fixtures."""

from itertools import product
import json
from pathlib import Path

from units_facilities.upkeep_original import ALGORITHM, PROJECT_IDS


def generate():
    cases = []

    def add(case_id, facilities, **changes):
        values = dict(owner=2, base_id=3, facilities=[
            {"id": i, "upkeep": upkeep, "cost_rows": cost} for i, upkeep, cost in facilities
        ], bonuses=[], has_prerequisite=False, best_reactor=1, difficulty=3, credits=40,
                      current_item=0, project="absent", carry=False, industry=0)
        values.update(changes)
        cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values})

    add("empty-base", [])
    for i, price, project, carry in product((1, 2, 4, 7, 8, 24, 28, 29, 32, 35, 40, 41),
                                            (0, 1, 2, 3, 8), ("absent", "ours", "foreign"),
                                            (False, True)):
        add(f"single-{i}-price{price}-{project}-carry{int(carry)}", [(i, price, 8)],
            project=project, carry=carry)
    for difficulty, reactor, price, project in product(range(6), range(1, 5), (0, 3, 8),
                                                      ("absent", "ours")):
        add(f"command-d{difficulty}-r{reactor}-price{price}-{project}", [(27, price, 6)],
            difficulty=difficulty, best_reactor=reactor, project=project)
    for kind, known, match, project, owner in product(
        ("starting_facility", "free_facility"), (False, True), (False, True), ("absent", "ours"),
        (1, 7)
    ):
        add(f"bonus-{kind}-known{int(known)}-match{int(match)}-{project}-f{owner}",
            [(7, 3, 8), (28, 5, 6)], bonuses=[
                {"kind": "free_facility", "facility": 34}, {"kind": kind, "facility": 7 if match else 29}],
            has_prerequisite=known, project=project, owner=owner, base_id=owner)
    for first, second, project, carry in product(range(1, 5), range(1, 5),
                                                  ("absent", "ours", "foreign"), (False, True)):
        add(f"mixed-{first}-{second}-{project}-carry{int(carry)}",
            [(4, first, 5), (8, second, 11), (29, 3, 13)], project=project, carry=carry)
    # Deficits at easy and regular difficulty, including the current production safeguard.
    for difficulty, stock, price, industry, producing in product(
        (0, 1, 2, 5), (0, 1, 2, 3), (2, 3), (-2, 0, 3), (False, True)
    ):
        add(f"deficit-d{difficulty}-stock{stock}-price{price}-ind{industry}-building{int(producing)}",
            [(8, price, 11)], credits=stock, difficulty=difficulty, industry=industry,
            current_item=-8 if producing else 0)
    def availability(case_id, facility, **changes):
        values = dict(query="availability", facility=facility, prerequisite="known", site="inland",
                      installed=[], queue=[], queue_count=0, project="none", host="absent",
                      expansion=True, alien=False)
        values.update(changes)
        key = json.dumps(values, sort_keys=True)
        if key not in seen:
            cases.append({"id": "avail-" + case_id, "algorithm": ALGORITHM, "input": values})
            seen.add(key)

    seen = set()
    for facility, prereq in product(range(1, 42), ("none", "unowned", "known", "disabled")):
        availability(f"facility{facility}-{prereq}", facility, prerequisite=prereq)
    for facility, site, expansion in product((28, 36, 37, 38), ("inland", "coast", "ocean", "lake"),
                                              (False, True)):
        availability(f"coastal-{facility}-{site}-x{int(expansion)}", facility, site=site, expansion=expansion)
    for facility, project, host in product((4, 5, 7, 11, 21, 27, 28, 29, 30, 41), PROJECT_IDS, ("own", "rival")):
        availability(f"grant-{facility}-{project}-{host}", facility, project=project, host=host,
                     installed=[6, 19] if facility in (11, 21) else [], site="coast")
    for facility, supporting in ((3, 26), (5, 4), (11, 6), (14, 13), (16, 15), (18, 17),
                                 (20, 19), (20, 22), (21, 19), (23, 12), (25, 24), (32, 31), (41, 29)):
        for mode, installed, queue, count in (("installed", [supporting], [], 0),
                                               ("queued", [], [2, supporting], 2),
                                               ("later", [], [2, supporting], 1),
                                               ("duplicate", [facility], [], 0),
                                               ("queued_self", [supporting], [facility], 1)):
            availability(f"needs-{facility}-{supporting}-{mode}", facility,
                         installed=installed, queue=queue, queue_count=count)
    for facility, expansion, alien in product(range(34, 42), (False, True), (False, True)):
        availability(f"edition-{facility}-x{int(expansion)}-a{int(alien)}", facility,
                     expansion=expansion, alien=alien, site="coast")
    return {"version": 1, "name": "Facility maintenance, forced liquidation and availability", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "units-facilities-upkeep.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
