"""Generate the shared colony, former and fleet inputs for Classic SMAC."""

import json
from pathlib import Path

from generate_ai_strategy_colony import generate as generate_shared


def generate():
    suite = generate_shared()
    suite["name"] = "Classic SMAC colony-site, terraforming and fleet upgrade decisions"
    return suite


if __name__ == "__main__":
    path = Path(__file__).parent / "cases/classic-smac-ai-colony.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n")
