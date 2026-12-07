"""Pair Classic with the exact IDs, contracts and synthetic inputs in the SMAX suites."""

import json
from pathlib import Path

from compare import read_json

ROOT = Path(__file__).resolve().parent
PAIRS = {
    "economy": "economy", "combat": "combat",
    "diplomacy": "diplomacy-council", "lifecycle": "base-lifecycle",
}


def generate(topic):
    suite = read_json(ROOT / "cases" / f"chained-scenarios-{PAIRS[topic]}.json")
    return {**suite, "name": f"Classic SMAC — {suite['name']}"}


if __name__ == "__main__":
    for topic in PAIRS:
        destination = ROOT / "cases" / f"classic-smac-chain-{topic}.json"
        destination.write_text(json.dumps(generate(topic), indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
