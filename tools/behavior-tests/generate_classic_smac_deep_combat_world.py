#!/usr/bin/env python3
"""Build Classic combat and design fixtures from the synthetic cross-edition corpus."""
import json
from pathlib import Path

from world_rules.world_design_costs_original import PROTOTYPE

ROOT = Path(__file__).resolve().parent
SOURCES = ("combat-artillery", "combat-interception", "world-movement", "world-design-costs")


def suite():
    cases = []
    for source in SOURCES:
        with (ROOT / "cases" / f"{source}.json").open(encoding="utf-8") as stream:
            rows = json.load(stream)["cases"]
        for row in rows:
            if row["algorithm"] == PROTOTYPE:
                inputs = row["input"]
                parts = inputs["components"]
                if parts["weapon_id"] >= 21 or parts["armor_id"] >= 10:
                    continue
                if any(a["slot"] >= 24 for a in inputs["abilities"]):
                    # Exercise the full single/two-ability cost-code grid in a
                    # real Classic slot when the archive chose expansion slot 28.
                    if not row["id"].startswith(("single-code", "paired-codes", "missile-offense")):
                        continue
                    inputs["abilities"][-1]["slot"] = 23
                    row["id"] = "classic-slot23-" + row["id"]
            cases.append(row)
    return {"version": 1, "name": "Classic SMAC artillery, interception, movement and design costs",
            "cases": cases}


if __name__ == "__main__":
    path = ROOT / "cases/classic-smac-deep-combat-world.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
