"""Pair Classic pods and rules with the deterministic Alien Crossfire case generators."""

from copy import deepcopy
import json
from pathlib import Path

import generate_planet_events_pods as pods
import generate_planet_events_rules as rules


def generate():
    cases = pods.generate()["cases"] + rules.generate()["cases"]
    # Preserve the shared raw-ID case and add the same roster with Classic's Ascent ID.
    classic = deepcopy(next(case for case in cases if case["id"] == "transcending-active-7-item102"))
    classic["id"] = "classic-transcending-active-7-item71"
    classic["input"]["bases"][0]["production"] = 71
    return {"version": 1, "name": "Classic SMAC pods, artifacts, scoring, events and victory",
            "cases": [*cases, classic]}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-pe-pods-rules.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
