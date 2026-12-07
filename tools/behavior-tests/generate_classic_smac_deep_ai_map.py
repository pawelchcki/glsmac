"""Generate every synthetic climate, elevation and bonus/pod fixture for Classic."""

import json
from pathlib import Path

from generate_ai_mapgen_map import generate as map_suite


def generate():
    return map_suite() | {"name": "Classic tile climate edits, elevation and seeded map classifiers"}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-deep-ai-map.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
