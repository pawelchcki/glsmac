#!/usr/bin/env python3
"""Regenerate the two synthetic unit matrices using their shared input contracts."""
import json
from pathlib import Path

from classic_smac_units_base.units import expansion_only
from generate_units_facilities_mobility import generate as mobility
from generate_units_facilities_repair import generate as repair


def generate():
    cases = [case for suite in (repair(), mobility()) for case in suite["cases"]
             if expansion_only(case["input"]) is None]
    return {"version": 1, "name": "Classic SMAC unit repair, monoliths and mobility", "cases": cases}


if __name__ == "__main__":
    destination = Path(__file__).with_name("cases") / "classic-smac-ub-units.json"
    destination.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
