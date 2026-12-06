"""Generate synthetic council worlds varying population, vote bonuses and rank ties."""

import json
from itertools import product
from pathlib import Path

from diplomacy_probe.council_original import ALGORITHM


def generate():
    cases = []
    factions = list(range(1, 8))

    def add(case_id, bases, *, guild=-1, clinical=-1, expansion=True,
            aliens=(), living=factions, vote_rules=()):
        cases.append({
            "id": case_id, "algorithm": ALGORITHM,
            "input": {
                "bases": bases, "empath_guild_base": guild, "clinical_immortality_base": clinical,
                "expansion": expansion, "aliens": list(aliens), "living": list(living),
                "vote_rules": [{"faction": owner, "multipliers": multipliers}
                               for owner, multipliers in vote_rules],
            },
        })

    # Projects can belong to the same city, a different faction, or no city.
    # An additional base belonging to faction 1 distinguishes city and faction totals.
    rule_sets = ([], [-1], [0], [1], [2], [3], [2, 3])
    for pop, guild, clinical, rule in product((1, 2, 3, 5, 6, 15, 16, 63, 127),
                                              (-1, 0, 1), (-1, 0, 1), range(len(rule_sets))):
        add(f"projects-pop{pop}-guild{guild}-clinical{clinical}-rule{rule}",
            [[1, pop], [2, 6], [1, 4], [3, 9]], guild=guild, clinical=clinical,
            vote_rules=[(1, rule_sets[rule])] if rule_sets[rule] else [])

    # Every active-slot mask, including an empty council. An alien with the
    # highest population separates expansion-enabled and disabled treatment.
    roster = [[owner, population] for owner, population in zip(factions, [1, 2, 3, 4, 5, 5, 7])]
    for mask, mode in product(range(128), ("human", "alien", "expansion-off")):
        add(f"living-{mask:02x}-{mode}", roster, expansion=mode != "expansion-off",
            aliens=[] if mode == "human" else [7],
            living=[owner for owner in factions if mask & (1 << (owner - 1))])

    # Two rivals independently move across the candidate's population. Rotate
    # the whole contest through all seven slots to exercise both scan endpoints.
    for owner, left, right in product(factions, range(3, 8), range(3, 8)):
        add(f"rank-f{owner}-left{left}-right{right}",
            [[owner, 5], [owner % 7 + 1, left], [(owner + 1) % 7 + 1, right]])

    add("no-bases", [])
    add("both-projects-in-final-base", [[owner, 5] for owner in factions] + [[7, 1]],
        guild=7, clinical=7)
    add("sixteen-bases-alternating-owners", [[index % 7 + 1, 127] for index in range(16)],
        guild=0, clinical=15)
    add("multiple-rule-owners", [[owner, 7] for owner in factions],
        vote_rules=[(1, [1] * 8), (2, [4, -1]), (3, [0, 4]), (7, [2, 2])])
    add("all-aliens", [[owner, 1] for owner in factions], aliens=factions)
    return {"version": 1, "name": "Council vote weights and candidate eligibility", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "diplomacy-probe-council.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
