#!/usr/bin/env python3
"""Generate factorial city lifecycle inputs. Each profile is crossed with every land type."""

import itertools
from pathlib import Path

from compare import write_json
from chained_scenarios.base_lifecycle_original import ALGORITHM, LAND


def suite():
    cases = []
    profiles = (
        # Population, starting food, assigned doctors, psych tenths, social TALENT.
        (3, -3, 0, 0, -3), (3, 64, 1, 8, 4), (5, 0, 2, 0, 0), (5, 96, 3, 6, 3),
        (7, -3, 1, 2, 0), (8, 128, 2, 4, 2),
    )
    for p, background, land, satellites, aerospace, stockpile, probe in itertools.product(
            range(len(profiles)), ("arid", "rainy"), LAND, (0, 5), (False, True), (False, True), (False, True)):
        pop, food, doctors, psych, talent = profiles[p]
        data = dict(background=background, land=land, population=pop, food_store=food, saved_specialists=doctors,
                    psych_tenths=psych, social_talent=talent, orbitals=satellites,
                    aerospace_complex=aerospace, stockpile=stockpile, probe_capture=probe,
                    seed=(0, 1, 42, 9001, 65535, 1234567)[p])
        case_id = f"life-{p}-{background}-{land}-{satellites}-{int(aerospace)}{int(stockpile)}{int(probe)}"
        cases.append(dict(id=case_id, algorithm=ALGORITHM, input=data))
    return dict(version=1, name="Chained base lifecycle and capture", cases=cases)


if __name__ == "__main__":
    write_json(Path(__file__).parent / "cases/chained-scenarios-base-lifecycle.json", suite(), overwrite=True)
