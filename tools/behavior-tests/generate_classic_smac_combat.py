#!/usr/bin/env python3
"""Build the common-edition combat matrix from the published synthetic inputs."""

import json
from pathlib import Path

from classic_smac.combat import BASIC, FACILITIES, MORALE, PROJECT_SLOTS


ROOT = Path(__file__).resolve().parent
SOURCES = ("combat/basic-strengths-cases.json", "cases/combat-terrain.json",
           "cases/combat-psi.json", "cases/combat-morale.json")


def suite():
    cases = []
    for path in SOURCES:
        for case in json.loads((ROOT / path).read_text(encoding="utf-8"))["cases"]:
            values = case["input"]
            if case["algorithm"] == BASIC and any(unit["abilities"] for unit in values["units"]):
                continue
            if case["algorithm"] == MORALE:
                if set(values["facilities"]) - FACILITIES.keys() or values["projects"].keys() - PROJECT_SLOTS.keys():
                    continue
            cases.append(case)
    return {"version": 1, "name": "Classic SMAC combat strengths, terrain, psi and base morale", "cases": cases}


if __name__ == "__main__":
    path = ROOT / "cases/classic-smac-combat.json"
    path.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
