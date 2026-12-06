#!/usr/bin/env python3
"""Generate full stock faction and proposed-policy coverage plus price boundaries."""
import itertools
import json
from pathlib import Path

from economy.economy_social_original import ALGORITHM, ROSTERS


def generate():
    cases = []

    def add(case_id, faction, current, proposed, human, difficulty):
        cases.append({"id": case_id, "algorithm": ALGORITHM,
                      "input": {"faction": faction, "current": list(current),
                                "proposed": list(proposed), "human": human, "difficulty": difficulty}})

    for roster in ROSTERS:
        for faction in roster:
            for index, proposed in enumerate(itertools.product(range(4), repeat=4)):
                # Non-default current choices and distinct category-change masks.
                mask = index % 16
                current = [(value + ((mask >> category) & 1)) % 4
                           for category, value in enumerate(proposed)]
                suffix = "".join(map(str, proposed))
                add(f"social-{faction}-{suffix}", faction, current, proposed,
                    index % 3 != 1, (index // 4) % 6)

    # Fixed choices permit direct comparisons of difficulty and controller for
    # both species, including no change, and every number of changed categories.
    for faction, human, difficulty, changed in itertools.product(
            ("gaians", "caretake"), (True, False), range(6), range(5)):
        current = [2] * 4
        proposed = [3] * changed + [2] * (4 - changed)
        controller = "human" if human else "ai"
        add(f"price-{faction}-{controller}-{difficulty}-{changed}", faction,
            current, proposed, human, difficulty)
    return {"version": 1, "name": "Stock faction social ratings and upheaval quotes", "cases": cases}


if __name__ == "__main__":
    output = Path(__file__).with_name("cases") / "economy-social.json"
    output.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
