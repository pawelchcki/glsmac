"""Generate the shared defender cases using the original SMAX synthetic grid."""
import json
from pathlib import Path

from generate_combat_tactical_defender import suite as expansion_suite


def suite():
    data = expansion_suite()
    data["name"] = "Classic SMAC tactical defender"
    return data


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "cases/classic-smac-ct-defender.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
