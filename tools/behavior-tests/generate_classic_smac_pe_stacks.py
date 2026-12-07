"""Generate the shared design, Former, stack transfer and sensor fixtures."""
import json
from pathlib import Path

from generate_planet_events_stacks import generate as shared_suite


def generate():
    return dict(shared_suite(), name="Classic SMAC stack, design, Former and sensor decisions")


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "classic-smac-pe-stacks.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
