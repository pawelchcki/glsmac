"""Generate the shared governor and specialist grid for the Classic executable."""

import json
from pathlib import Path

from generate_ai_strategy_governor import generate as paired_suite


def generate():
    return dict(paired_suite(), name="Classic SMAC specialist and worker allocation")


if __name__ == "__main__":
    path = Path(__file__).parent / "cases/classic-smac-ai-governor.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n")
