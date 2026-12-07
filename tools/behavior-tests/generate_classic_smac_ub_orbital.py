"""Generate shared orbital inventory and specialist inputs for Classic SMAC."""

import json
from pathlib import Path

import generate_base_lifecycle_satellites as satellites
import generate_base_lifecycle_specialists as specialists


def generate():
    cases = [case for case in satellites.suite()["cases"] if case["input"]["cloudbase_academy"] == "unbuilt"]
    cases.extend(specialists.generate()["cases"])
    return dict(version=1, name="classic-smac-ub-orbital", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-ub-orbital.json"
    path.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
