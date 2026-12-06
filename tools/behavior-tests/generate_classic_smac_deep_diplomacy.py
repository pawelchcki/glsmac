#!/usr/bin/env python3
"""Generate edition-compatible diplomacy fixtures from shared synthetic definitions."""

import json
from pathlib import Path

import generate_diplomacy_probe_atrocity as atrocity
import generate_diplomacy_probe_council as council
import generate_diplomacy_probe_friction as friction
import generate_diplomacy_probe_morale as morale
import generate_diplomacy_probe_pricing as pricing
from classic_smac_deep.diplomacy_atrocity import ALGORITHM as CLASSIC_ATROCITY


def suite():
    cases = []
    for case in pricing.generate()["cases"] + friction.generate()["cases"]:
        cases.append(case)
    cases.extend(case for case in council.generate()["cases"] if not case["input"]["aliens"])
    for case in morale.suite()["cases"]:
        data = case["input"]
        if not data["algorithmic_enhancement"] and data["target_base"] != "covert_ops":
            cases.append(case)
    for case in atrocity.generate()["cases"]:
        if case["input"]["skip_species_check"]:
            cases.append(dict(case, algorithm=CLASSIC_ATROCITY))
    return {"version": 1, "name": "Classic SMAC diplomacy, probe and council", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-deep-diplomacy.json"
    path.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
