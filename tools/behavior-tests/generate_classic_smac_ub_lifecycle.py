"""Generate shared commerce, capture and growth inputs plus Classic capture counterparts."""

from pathlib import Path
import json

import generate_base_lifecycle_capture as capture
import generate_base_lifecycle_commerce as commerce
import generate_base_lifecycle_growth as growth
from classic_smac_units_base.lifecycle import supported
from protocol import canonical


def capture_inputs(data):
    """Use only the ordinary facilities and technology-theft rule available in Classic."""
    return dict(data, facilities=[n for n in data["facilities"] if n <= 33],
                faction_techsteal=False)


def suite():
    cases = []
    for group in (commerce.generate(), capture.generate(), growth.suite()):
        cases.extend(c for c in group["cases"] if supported(c["algorithm"], c["input"]))
    seen = {canonical(c["input"]) for c in cases if c["algorithm"] == capture.ALGORITHM}
    for case in capture.generate()["cases"]:
        data = capture_inputs(case["input"])
        key = canonical(data)
        if key in seen or (data["follow_acquisition"] and not data["spoils_of_war"]):
            continue
        cases.append(dict(case, id="classic-" + case["id"], input=data))
        seen.add(key)
    return dict(version=1, name="Classic base commerce, capture and growth", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-ub-lifecycle.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
