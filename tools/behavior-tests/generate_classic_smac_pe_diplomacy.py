"""Generate the shared treaty, trade, probe and acquisition inputs for Classic SMAC."""
import json
from pathlib import Path

import generate_diplomacy_deep_acquisition as acquisition
import generate_diplomacy_deep_probe as probe
import generate_diplomacy_deep_trade as trade
import generate_diplomacy_deep_treaty as treaty


def generate():
    cases = []
    for source in (treaty, trade, probe, acquisition):
        cases.extend(source.build_suite()["cases"])
    return {"version": 1, "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-pe-diplomacy.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
