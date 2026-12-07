"""Generate Classic battle fixtures from the shared nine-stage synthetic grid."""
import json
from pathlib import Path

from generate_combat_tactical_resolution import build as expansion_suite


def build():
    suite = expansion_suite()
    suite["name"] = "Classic SMAC tactical battle resolution"
    return suite


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "cases/classic-smac-ct-resolution.json"
    path.write_text(json.dumps(build(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
