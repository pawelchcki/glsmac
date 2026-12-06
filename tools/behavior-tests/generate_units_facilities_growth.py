"""Generate population threshold, project ownership and nutrient decision matrices."""

from itertools import product
import json
from pathlib import Path

from units_facilities.growth_original import ALGORITHM


def generate():
    cases = []
    seen = set()

    def add(case_id, **changes):
        values = dict(population=4, growth=0, population_rule=0, intake=10, stock=0,
                      hab_limit=7, dome_limit=14, hab_complex=False, habitation_dome=False,
                      creche=False, state="ordinary", ascetic_virtues="absent", cloning_vats="absent")
        values.update(changes)
        key = tuple(values.items())
        if key not in seen:
            cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values})
            seen.add(key)

    # Every facility combination, including editor-like Dome without Complex.
    # High stock makes the ordinary growth path compete with the same goal checks.
    for pop, complex_, dome, rule, ascetic in product(
        (5, 6, 7, 8, 9, 12, 13, 14, 15, 16), (False, True), (False, True),
        (-2, 0, 3), ("absent", "own_elsewhere", "foreign"),
    ):
        add(f"hab-p{pop}-c{int(complex_)}d{int(dome)}-rule{rule}-{ascetic}",
            population=pop, intake=2 * pop, stock=200, hab_complex=complex_,
            habitation_dome=dome, population_rule=rule, ascetic_virtues=ascetic)

    # Include one nutrient below, at and above both balance and the boom surplus.
    for growth, creche, state, surplus, vats in product(
        (-3, -2, 1, 2, 3, 4, 5, 6), (False, True), ("ordinary", "riot", "golden_age"),
        (-1, 0, 1, 2, 3), ("absent", "own_elsewhere", "foreign"),
    ):
        add(f"rating{growth}-c{int(creche)}-{state}-surplus{surplus}-{vats}",
            growth=growth, creche=creche, state=state, intake=8 + surplus, cloning_vats=vats)

    # Full/empty storage boundaries with zero, positive and negative net production.
    for pop, threshold in ((1, 20), (4, 50), (7, 80), (14, 150)):
        for stock, surplus in product((-2, -1, 0, 1, threshold-1, threshold, threshold+1),
                                      (-2, -1, 0, 1, 2, 3)):
            add(f"storage-p{pop}-stock{stock}-surplus{surplus}", population=pop,
                stock=stock, intake=2 * pop + surplus, hab_complex=True, habitation_dome=True)

    # Stock-full stagnation and custom rules at crossed thresholds, plus the
    # local-project case where project site and active base are the same record.
    for growth, stock in product((-5, -4, -3, -2, -1), (0, 59, 60, 61, 100)):
        add(f"stagnation-{growth}-stock{stock}", growth=growth, stock=stock)
    for lower, upper in ((3, 6), (10, 11)):
        for pop, ascetic, vats, complex_, dome in product(
            range(lower - 1, upper + 3), ("absent", "local"),
            ("foreign", "local"), (False, True), (False, True),
        ):
            add(f"custom-{lower}-{upper}-p{pop}-{ascetic}-{vats}-c{int(complex_)}d{int(dome)}",
                population=pop, hab_limit=lower, dome_limit=upper, intake=2 * pop + 2,
                stock=240, ascetic_virtues=ascetic, cloning_vats=vats,
                hab_complex=complex_, habitation_dome=dome)

    for pop, stock, vats in product((126, 127), (0, 2000), ("absent", "local")):
        add(f"population-byte-{pop}-stock{stock}-{vats}", population=pop, intake=2 * pop + 2,
            stock=stock, hab_complex=True, habitation_dome=True, cloning_vats=vats)

    return {"version": 1, "name": "Original base population and nutrient growth decisions", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "units-facilities-growth.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
