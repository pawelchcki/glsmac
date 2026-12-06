"""Generate calendar, victory and score fixtures without executable assets."""

from itertools import product
import json
from pathlib import Path

import generate_planet_events_random_events as random_events
from planet_events.rules_original import ALGORITHM, RULE_FLAGS, SLOTS


def generate():
    cases = []

    def add(identity, operation, **fixture):
        cases.append({"id": identity, "algorithm": ALGORITHM, "input": {"operation": operation, **fixture}})

    for difficulty, years, turn in product(range(6), ((2100, 2500, 2400), (0, 399, 300),
                                                       (2113, 2115, 2114), (2199, 2233, 2299)),
                                            (-1, 0, 1, 2, 299, 300, 301, 399, 400, 401)):
        add(f"calendar-d{difficulty}-start{years[0]}-t{turn}", "calendar", difficulty=difficulty,
            start=years[0], early_end=years[1], late_end=years[2], turn=turn)

    for difficulty, flags, points in product(range(6), range(32), (1, 159, 160, 161, 1337)):
        add(f"rating-d{difficulty}-flags{flags}-p{points}", "rating", faction=1 + difficulty,
            points=points, difficulty=difficulty,
            **{name: bool(flags & (1 << index)) for index, name in enumerate(RULE_FLAGS)})

    for flags, settings, abundance in product(range(32), range(4), range(3)):
        add(f"score-flags{flags}-settings{settings}-life{abundance}", "score",
            faction=7, points=1337, difficulty=5, native_life=abundance,
            scenario=bool(settings & 1), cheated=bool(settings & 2),
            **{name: bool(flags & (1 << index)) for index, name in enumerate(RULE_FLAGS)})
    for points, difficulty, abundance in product((0, 1, 3, 4, 5, 159, 160, 161), range(6), range(3)):
        add(f"score-round-p{points}-d{difficulty}-life{abundance}", "score",
            faction=1, points=points, difficulty=difficulty, native_life=abundance,
            scenario=False, cheated=False, **{name: name == "iron_man" for name in RULE_FLAGS})

    # Move the ballot immediately below, onto and above each quarter boundary.
    for total in range(1, 81):
        boundary = 3 * total // 4
        for yes in sorted({max(0, min(total, boundary + offset)) for offset in (-1, 0, 1)}):
            add(f"ballot-total{total}-yes{yes}", "ballot", weights=[yes, total - yes, 0, 0, 0, 0, 0],
                ballots=["yes", "no", *(["absent"] * 5)], living=254, aliens=0)
    for mask, family in product(range(0, 255, 2), ("ballots", "living", "aliens")):
        if mask == 254 and family == "living":
            continue  # same full roster as aliens=0
        add(f"ballot-{family}-{mask}", "ballot", weights=[1, 3, 7, 15, 31, 63, 127],
            ballots=["yes" if mask & (1 << s) else "no" for s in SLOTS] if family == "ballots"
                    else ["no", "yes", "absent", "no", "yes", "absent", "yes"],
            living=mask if family == "living" else 254, aliens=mask if family == "aliens" else 0)

    for buyer in SLOTS:
        owners = [1, 2, 3, 4, 5, 6, 7, 1, 3, 7]
        sites = [{"owner": s, "population": (2, 11, 40, 4, 7, 23, 80, 16, 5, 51)[i], "hq": i in (0, 2, 6)}
                 for i, s in enumerate(owners)]
        credits = [200, 201, 202, 2000, 1999, 0, 7999]
        for target, relation in product(SLOTS, ("pact", "surrender", "both")):
            relations = ["none"] * 7
            relations[target - 1] = relation
            add(f"market-buyer{buyer}-owner{target}-{relation}", "market",
                buyer=buyer, bases=sites, relations=relations, credits=credits, flat=False)
        for mask in range(0, 255, 2):
            relations = ["both" if mask & (1 << slot) else "none" for slot in SLOTS]
            add(f"market-buyer{buyer}-roster{mask}", "market", buyer=buyer, bases=sites[:7],
                relations=relations, credits=credits, flat=True)
    for i, n in enumerate((0, 1, 2, 5, 14, 24)):
        add(f"market-size{n}", "market", buyer=7, bases=[
            {"owner": j % 7 + 1, "hq": j < 7, "population": 3 + j} for j in range(n)],
            credits=[0, 10, 100, 1000, 10000, 20000, i], relations=["none"] * 7, flat=False)
    for population, cash in product((1, 5, 10, 20, 40, 80, 127),
                                    (0, 1, 199, 200, 201, 599, 600, 601, 999, 1000, 1001, 20000)):
        add(f"market-single-pop{population}-cash{cash}", "market", buyer=1,
            bases=[{"owner": 2, "population": population, "hq": False}],
            relations=["none"] * 7, credits=[0, cash, 0, 0, 0, 0, 0], flat=True)

    for slot, year, scheduled, cash, cooperative in product(
            SLOTS, (2399, 2400, 2401), (0, 99, 100, 101), (0, 1000), (False, True)):
        if slot != 1 and not (scheduled or cash):
            continue  # the empty schedule is one common control
        turns = [0] * 7
        turns[slot - 1] = scheduled
        amounts = [0] * 7
        amounts[slot - 1] = cash
        add(f"victory-f{slot}-y{year}-t{scheduled}-energy{cash}-coop{int(cooperative)}", "victory",
            turn=100, year=year, end=2400, player=4, living=254, pacts=0b10101010, cooperative=cooperative,
            market_turns=turns, investments=amounts)
    for winners in range(0, 255, 2):
        add(f"victory-simultaneous-{winners}", "victory", turn=200, year=2300, end=2400, player=5,
            living=246, pacts=0b10101010, cooperative=True, market_turns=[200] * 7,
            investments=[4000 if winners & (1 << slot) else 0 for slot in SLOTS])

    for mask, voice in product(range(0, 255, 2), (-1, 0, 6)):
        add(f"transcending-mask{mask}-voice{voice}", "transcending", voice_site=voice,
            bases=[{"owner": s, "production": 102 if mask & (1 << s) else -102} for s in SLOTS])
    for value, slot in product((-102, -101, 0, 1, 101, 102, 103, 127), SLOTS):
        add(f"transcending-active-{slot}-item{value}", "transcending", voice_site=1,
            bases=[{"owner": slot, "production": value}, {"owner": slot % 7 + 1, "production": 0}])
    add("transcending-no-bases", "transcending", voice_site=-1, bases=[])
    cases.extend(random_events.cases())
    return {"version": 1, "name": "Planetary calendar, market, Council and victory helpers", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "planet-events-rules.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
