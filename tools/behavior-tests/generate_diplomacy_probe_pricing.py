"""Generate deterministic base pricing witnesses and interacting fixture matrices."""

import json
from itertools import product
from pathlib import Path

from diplomacy_probe.pricing_original import ALGORITHM


def generate():
    base = dict(population=5, hq=None, flat_map=False, facilities=[], stapled=False,
                state="normal", former_buyer=False, relations="none", grievance="none",
                humans="buyer", target_difficulty=3, target_credits=0, target_market_cost=0,
                buyer_mind_control_total=0, buyer_commerce_bonus=0, target_commerce_bonus=0,
                garrison=[])
    cases = []
    seen = set()

    def add(case_id, **changes):
        data = dict(base, **changes)
        encoded = json.dumps(data, sort_keys=True)
        if encoded not in seen:
            cases.append(dict(id=case_id, algorithm=ALGORITHM, input=data))
            seen.add(encoded)

    add("baseline")
    locations = [None, [0, 0], [1, 1], [2, 0], [7, 7], [12, 4], [30, 0],
                 [32, 0], [34, 0], [60, 2], [62, 0], [63, 31]]
    for i, hq in enumerate(locations):
        for flat, mask, stapled in product((False, True), range(8), (False, True)):
            facilities = [name for n, name in enumerate(("genejack", "creche", "punishment"))
                          if mask & (1 << n)]
            add(f"hq{i}-flat{int(flat)}-fac{mask}-staple{int(stapled)}", hq=hq, flat_map=flat,
                facilities=facilities, stapled=stapled)
    for rel, gr, state, former, bonus in product(
        ("none", "pact", "treaty", "pact_treaty"), ("none", "revenge", "atrocity", "both"),
        ("normal", "riots", "golden_age"), (False, True), ((0, 0), (3, 0), (0, 3), (2, 4)),
    ):
        add(f"{rel}-{gr}-{state}-former{int(former)}-comm{bonus[0]}-{bonus[1]}",
            relations=rel, grievance=gr, state=state, former_buyer=former,
            buyer_commerce_bonus=bonus[0], target_commerce_bonus=bonus[1])
    for humans, diff, pop in product(("neither", "buyer", "target", "both"), range(6),
                                     (1, 2, 5, 33, 127)):
        add(f"{humans}-diff{diff}-pop{pop}", humans=humans, target_difficulty=diff, population=pop)
    for count, amount, reserve in product((0, 1, 3, 4, 5, 7, 8, 31, 127),
                                          (0, 1, 15, 16, 17, 127, 4095), (0, 1, 16, 4095)):
        add(f"history{count}-credit{amount}-market{reserve}", buyer_mind_control_total=count,
            target_credits=amount, target_market_cost=reserve)
    for count, plan, pattern, pop in product(range(1, 5), ("combat", "offense", "defense", "mixed"),
                                             ("none", "first", "last", "all"), (1, 5)):
        units = [{"plan": ("defense", "offense", "combat")[i % 3] if plan == "mixed" else plan,
                  "encrypted": pattern == "all" or (pattern == "first" and i == 0)
                  or (pattern == "last" and i == count - 1)} for i in range(count)]
        add(f"stack{count}-{plan}-{pattern}-pop{pop}", garrison=units, population=pop)
    return {"version": 1, "name": "Base mind-control quote and per-base corner-market price", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "diplomacy-probe-pricing.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
