"""Two-base faction scoring matrices and rounding boundaries."""

import json
from itertools import product
from pathlib import Path

from ai_mapgen.score_original import ALGORITHM, PLAYER_FLAGS


def generate():
    baseline = dict(operation="score", faction=1, home_pop=7, rival_pop=11, turn=250, native_life=1, faction_difficulty=3,
                    owned_prefix=0, thoughts=0, projects=0, commerce=0, credits=17,
                    threshold=9999, objective_weight=1, cooperative=False, ironman=False,
                    scenario=False, conquest=False, marked=False, sanctions=False,
                    cheated=False, player_flags=0, relations="none", objective="marked", ascent="none")
    rows = []
    seen = set()

    def add(case_id, **changes):
        data = dict(baseline, **changes)
        encoded = tuple(data.values())
        if encoded not in seen:
            seen.add(encoded)
            rows.append(dict(id=case_id, algorithm=ALGORITHM, input=data))

    add("baseline")
    for flags, rel, coop, turn in product(PLAYER_FLAGS, ("none", "pact", "submitted"), (False, True),
                                          (0, 1, 249, 499, 500, 501, 599, 600, 849, 850, 851, 1000)):
        add(f"flags{flags}-{rel}-coop{int(coop)}-turn{turn}", player_flags=flags,
            relations=rel, cooperative=coop, turn=turn)
    for asc, rel, turn, pops in product(("home", "rival"), ("none", "pact", "submitted"),
                                        (0, 499, 849, 850, 851, 1000),
                                        ((1, 1), (1, 127), (127, 1), (6, 12), (7, 11))):
        add(f"ascent-{asc}-{rel}-t{turn}-p{pops[0]}-{pops[1]}", ascent=asc, relations=rel,
            turn=turn, home_pop=pops[0], rival_pop=pops[1])
    for life, mode, n in product(range(3), ("normal", "ironman", "cheated", "scenario"),
                                 (1, 2, 3, 4, 5, 87, 88, 89)):
        add(f"life{life}-{mode}-tech{n}", native_life=life, owned_prefix=n,
            ironman=mode in ("ironman", "cheated"), cheated=mode == "cheated", scenario=mode == "scenario")
    for diff, life, turn in product(range(6), range(3), (0, 499, 500, 501, 849, 850)):
        add(f"d{diff}-life{life}-conquest-t{turn}", faction_difficulty=diff, native_life=life,
            turn=turn, conquest=True, ironman=True, owned_prefix=29, projects=2)
    for objective, threshold, weight, marked in product(
        ("marked", "population", "technology", "credits"), (1, 6, 7, 8, 16, 17, 18, 8999, 9000),
        (0, 1, 3), (False, True),
    ):
        add(f"objective-{objective}-need{threshold}-w{weight}-mark{int(marked)}", objective=objective,
            threshold=threshold, objective_weight=weight, marked=marked, owned_prefix=6, thoughts=1)
    for t, rel, pops in product((0, 250, 499, 500, 501), ("none", "pact", "submitted"),
                                ((1, 127), (127, 1), (3, 4), (7, 11))):
        add(f"conquest-{rel}-t{t}-p{pops[0]}-{pops[1]}", conquest=True, turn=t,
            relations=rel, home_pop=pops[0], rival_pop=pops[1])
    for faction, projects, sanctions in product(range(1, 8), (0, 1, 2, 31, 32), (False, True)):
        add(f"projects{projects}-f{faction}-sanctions{int(sanctions)}", faction=faction,
            projects=projects, sanctions=sanctions, commerce=23, thoughts=3, owned_prefix=7)
    rank_defaults = dict(operation="rankings", alive=254, human=2, tech_owners=0, sort=True,
                         objective_only=True, turn=0, offense=1, population=[1] * 7, unit_counts=[0] * 7)

    def rank(case_id, **changes):
        rows.append(dict(id="rank-" + case_id, algorithm=ALGORITHM, input=dict(rank_defaults, **changes)))

    for shape, populations in (("tied", [1] * 7), ("up", list(range(1, 8))),
                               ("down", list(range(7, 0, -1))), ("mixed", [3, 5, 1, 2, 2, 0, 5])):
        for mask, label in ((254, "all"), (0b10101010, "odd"), (0b10100, "two")):
            for role, humans in (("none", 0), ("one", mask & -mask), ("all", mask)):
                for turn in (0, 999, 1000):
                    rank(f"{shape}-{label}-{role}-t{turn}", population=populations,
                         alive=mask, human=humans, turn=turn)
    for count, offense, sort in product((0, 1, 7, 249, 250, 251, 255), (-1, 0, 1, 8, 99), (False, True)):
        rank(f"force{count}-off{offense}-sort{int(sort)}", unit_counts=[count, 1, 0, 0, 0, 0, 0],
             offense=offense, objective_only=False, alive=6, sort=sort, tech_owners=4)
    for mask, sort, turn in product((0, 2, 4, 6), (False, True), (999, 1000)):
        rank(f"tech{mask}-sort{int(sort)}-t{turn}", population=[4096, 4095, 1, 1, 1, 1, 1],
             alive=6, human=6, turn=turn, tech_owners=mask, objective_only=False, sort=sort)
    return {"version": 1, "name": "Two-base faction scoring and all-faction might and rankings", "cases": rows}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "ai-mapgen-score.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
