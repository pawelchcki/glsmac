"""Generate the crossed economy chain inputs without reference assets."""
import itertools
import json
from pathlib import Path

from chained_scenarios.economy_original import ALGORITHM, FACILITIES, GARRISONS, POLICIES


def generate():
    cases = []
    for policy, level, payment, facilities, budget, units in itertools.product(
            POLICIES, (2, 4), ("full", 32), FACILITIES, ((18, 1), (54, 4)), GARRISONS):
        models = "".join(map(str, policy))
        intake, psych = budget
        case_id = f"econ-{models}-d{level}-{payment}-{facilities}-e{intake}-u{len(units)}"
        cases.append({"id": case_id, "algorithm": ALGORITHM, "input": {
            "models": list(policy), "difficulty": level, "payment": payment, "facilities": facilities,
            "intake": intake, "psych_tenths": psych, "units": list(units),
        }})
    return {"version": 1, "name": "Chained policy, treasury and base economy", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).parent / "cases/chained-scenarios-economy.json"
    path.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
