"""Generate the shared Council agenda, ballot and purchase fixtures."""
import json
from pathlib import Path

from generate_diplomacy_deep_council import build_suite as shared_suite


def generate():
    return dict(shared_suite(), name="Classic SMAC Council agenda, ballots and purchase terms")


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-pe-diplomacy-council.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
