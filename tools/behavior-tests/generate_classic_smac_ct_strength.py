"""Generate the shared strength cases using the original SMAX synthetic grid."""
import json
from pathlib import Path

from generate_combat_tactical_strength import suite as expansion_suite
from classic_smac_combat.strength_original import shared


def suite():
    data = expansion_suite()
    data["name"] = "Classic SMAC tactical strength"
    data["cases"] = [c for c in data["cases"] if shared(c["input"])]
    return data


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "cases/classic-smac-ct-strength.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
