"""Generate vehicle production quotes for predefined and faction design slots."""

from itertools import product
import json
from pathlib import Path

from units_facilities.production_original import ALGORITHM


def generate():
    cases = []

    def add(case_id, **values):
        cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values})

    # Stored production rows are independent fixture data, including byte endpoints.
    for unit, rows, pit in product((0, 2, 5, 7, 8, 9, 10, 14, 15, 16, 63),
                                   (0, 1, 2, 3, 4, 5, 15, 16, 254, 255), (False, True)):
        plan = {0: 8, 5: 10, 7: 12}.get(unit, 0)
        offense = -1 if unit in (8, 9, 10, 14) else 1
        add(f"fixed-{unit}-rows{rows}-pit{int(pit)}", unit_id=unit, stored_rows=rows,
            base_id=2, plan=plan, offense=offense, brood_pit=pit)

    # Matched ability/facility/difficulty switches for each chassis and reactor.
    for triad, reactor, difficulty, built, free, works in product(
        range(3), range(1, 5), range(6), (False, True), (False, True), (False, True)
    ):
        add(f"custom-{triad}-r{reactor}-d{difficulty}-p{int(built)}-f{int(free)}-w{int(works)}",
            unit_id=67, base_id=3, plan=0, offense=4, brood_pit=False, stored_rows=9,
            difficulty=difficulty, prototyped=built, free_prototypes=free, skunkworks=works,
            reactor=reactor, triad=triad, component_cost=7, surcharge_percent=50)

    # Isolate row rounding as the selected triad rule crosses a percentage boundary.
    for triad, cost, rate in product(range(3), (1, 2, 3, 7, 16, 31, 32),
                                     (0, 1, 24, 25, 26, 49, 50, 51, 99, 100, 101, 200)):
        add(f"rule-{triad}-cost{cost}-pct{rate}", unit_id=511, base_id=7, plan=0,
            offense=2, brood_pit=False, stored_rows=17, difficulty=5, prototyped=False,
            free_prototypes=False, skunkworks=False, reactor=2, triad=triad,
            component_cost=cost, surcharge_percent=rate)

    # ID 63/64 boundary and a corresponding custom slot for every playable faction.
    for owner, rows, plan in product(range(1, 8), (0, 1, 7, 255), (0, 8)):
        add(f"slot-{owner}-rows{rows}-plan{plan}", unit_id=64 * owner, base_id=owner, plan=plan,
            offense=-1, brood_pit=True, stored_rows=rows, difficulty=2, prototyped=False,
            free_prototypes=False, skunkworks=False, reactor=1, triad=0, component_cost=3,
            surcharge_percent=50)
    return {"version": 1, "name": "Base vehicle production quotes", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "units-facilities-production.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
