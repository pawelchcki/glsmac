"""Generate paired Classic production cases with representable facilities and equipment."""

import json
from pathlib import Path

from ai_strategy.production_original import MAINT, MAKING
from generate_ai_strategy_production import generate as paired_inputs


def generate():
    suite = paired_inputs()
    suite["name"] = "Classic base production and prototype decision helpers"
    suite["cases"] = [
        c for c in suite["cases"]
        if not (c["algorithm"] == MAKING and any(slot > 33 for slot in c["input"]["installed"]))
        and not (c["algorithm"] == MAINT and c["input"]["facility"] > 33)
    ]
    return suite


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-ai-production.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
