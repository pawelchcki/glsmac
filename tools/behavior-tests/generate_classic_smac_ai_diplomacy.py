"""Generate paired Classic diplomacy cases using the shared synthetic input grid."""

import json
from pathlib import Path

from generate_ai_strategy_diplomacy import generate as paired_grid


def generate():
    suite = paired_grid()
    suite["name"] = "Classic SMAC diplomacy decisions"
    suite["cases"] = [
        row for row in suite["cases"]
        if not any(profile.get("alien", False) for profile in row["input"]["profiles"].values())
    ]
    return suite


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-ai-diplomacy.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
