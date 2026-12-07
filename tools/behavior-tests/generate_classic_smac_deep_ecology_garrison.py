"""Generate shared Classic ecology and garrison fixtures from the synthetic grids."""

import json
from pathlib import Path

import generate_economy_ecology as ecology
import generate_economy_garrison as garrison


def generate():
    cases = ecology.generate()["cases"]
    cases.extend(case for case in garrison.generate()["cases"] if "brood_pit" not in case["input"]["facilities"])
    return {"version": 1, "name": "classic-smac-deep-ecology-garrison", "cases": cases}


if __name__ == "__main__":
    suite = generate()
    path = Path(__file__).parent / "cases" / (suite["name"] + ".json")
    path.write_text(json.dumps(suite, indent=2) + "\n", encoding="utf-8")
