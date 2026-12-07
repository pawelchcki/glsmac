"""Generate paired Classic promotion, monolith, stack and withdrawal fixtures."""
import json
from pathlib import Path

from generate_combat_tactical_promotion import suite as expansion_suite


def suite():
    shared = expansion_suite()
    cases = [case for case in shared["cases"] if not case["input"].get("wave")]
    return {"version": 1, "name": "Classic promotion, monoliths and withdrawal", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-ct-promotion.json"
    path.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
