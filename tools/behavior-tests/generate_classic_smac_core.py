"""Assemble the comparable core fixtures without opening any observation files."""

import json
from pathlib import Path

from classic_smac import core
from protocol import probe_request

CASES = Path(__file__).resolve().parent / "cases"
SOURCES = (
    "map-vector", "technology", "prototype-base-cost",
    "human-growth-nutrient-factor-v2", "human-industry-mineral-factor-v2",
    "custom-map-human-factors-v2", "human-research-cost", "human-research-cost-held-out",
    "human-research-cost-normalization", "human-research-cost-time-ranking",
    "human-research-cost-targeted-normalization", "human-research-cost-blind-validation",
    "human-research-cost-final-blind-validation",
)


def generate():
    cases = []
    for source in SOURCES:
        for case in json.loads((CASES / (source + ".json")).read_text())["cases"]:
            if case["algorithm"] not in core.FUNCTIONS:
                continue
            values = case["input"]
            if case["algorithm"] == core.original.PROTOTYPE_BASE_COST:
                if values["weapon_id"] >= 21 or values["armor_id"] >= 10:
                    continue
            core.validate(case["algorithm"], values)
            cases.append({key: case[key] for key in ("id", "algorithm", "input")})
    suite = {"version": 1, "name": "Classic SMAC core map, technology and costs", "cases": cases}
    probe_request(suite)
    return suite


if __name__ == "__main__":
    (CASES / "classic-smac-core.json").write_text(json.dumps(generate(), indent=2) + "\n")
