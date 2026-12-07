"""Generate identical native capture and climate inputs for the Classic executable."""

import json
from pathlib import Path

import generate_planet_events_climate as climate
import generate_planet_events_native as native


def generate():
    return {"version": 1, "name": "Classic SMAC native capture and planetary ecology",
            "cases": native.generate()["cases"] + climate.generate()["cases"]}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-pe-ecology.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
