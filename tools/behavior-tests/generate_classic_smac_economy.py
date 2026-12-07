#!/usr/bin/env python3
"""Generate the shared economy inputs supported by the Classic GOG edition."""

import json
from pathlib import Path

from classic_smac.economy_hurry import ITEMS
from classic_smac.economy_social import FACTIONS
from generate_economy_energy import generate as energy_cases
from generate_economy_hurry import suite as hurry_cases
from generate_economy_social import generate as social_cases


def generate():
    cases = [case for case in social_cases()["cases"] if case["input"]["faction"] in FACTIONS]
    cases.extend(case for case in hurry_cases()["cases"] if case["input"]["item"] in ITEMS)
    cases.extend(energy_cases()["cases"])
    return {"version": 1, "name": "Classic SMAC stock social ratings, human hurry and base energy", "cases": cases}


if __name__ == "__main__":
    output = Path(__file__).with_name("cases") / "classic-smac-economy.json"
    output.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
