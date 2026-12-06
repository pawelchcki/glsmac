"""Generate Classic planetary fixtures using the shared synthetic archive grid."""

import json
from pathlib import Path

from classic_smac_combat.planetary_original import algorithm_for
from generate_combat_tactical_planetary import build as shared_grid


def build():
    cases = []
    for case in shared_grid()["cases"]:
        v = case["input"]
        if v["stage"] == "interception" and v["flechette"] != "absent":
            continue
        cases.append(dict(case, algorithm=algorithm_for(v)))
    return dict(version=1, name="Classic Planet Buster defense and blast", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).parent / "cases/classic-smac-ct-planetary.json"
    path.write_text(json.dumps(build(), indent=2) + "\n", encoding="utf-8")
