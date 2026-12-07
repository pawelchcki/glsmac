"""Reproduce the shared growth, upkeep and production grids plus Classic bonus controls."""
import json
from pathlib import Path

import generate_units_facilities_growth as growth
import generate_units_facilities_production as production
import generate_units_facilities_upkeep as upkeep
from classic_smac_units_base.facilities import exclusion


def generate():
    cases = [case for grid in (growth, upkeep, production) for case in grid.generate()["cases"]
             if exclusion(case["algorithm"], case["input"]) is None]
    # The archived bonus cases all include a second-edition free-facility rule.
    # Isolate starting-facility maintenance in a Classic-only set.
    template = next(case for case in cases if case["id"] == "single-7-price3-ours-carry0")
    for facility in (7, 8):
        for project in ("absent", "ours", "foreign"):
            cases.append({
                "id": f"classic-starting-{facility}-{project}", "algorithm": template["algorithm"],
                "input": dict(template["input"], project=project,
                              bonuses=[{"kind": "starting_facility", "facility": facility}]),
            })
    # The SMAX faction-slot boundary grid is entirely paired with Brood Pits.
    # Record the same slot/plan controls without a Brood Pit as Classic-only inputs.
    for case in production.generate()["cases"]:
        if case["id"].startswith("slot-"):
            cases.append(dict(case, id="classic-" + case["id"], input=dict(case["input"], brood_pit=False)))
    return {"version": 1, "name": "classic-smac-ub-facilities", "cases": cases}


if __name__ == "__main__":
    suite = generate()
    path = Path(__file__).parent / "cases" / (suite["name"] + ".json")
    path.write_text(json.dumps(suite, indent=2, sort_keys=True) + "\n", encoding="utf-8")
