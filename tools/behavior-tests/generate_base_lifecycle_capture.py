"""Generate capture economy, population, project, facility and tech decision matrices."""

from itertools import product
import json
from pathlib import Path

from base_lifecycle.capture_original import ALGORITHM, OBJECTIVES


def generate():
    baseline = dict(population=4, other_base_pops=[3, 12], defender_credits=100, captor_credits=23,
                    follow_acquisition=False, market_deadline=0, market_reserve=0, rng_seed=17, probe=False, recapture=False,
                    visible=True, protected_home=False, host_project=True, objective="none",
                    spoils_of_war=False, faction_techsteal=False, defender_only_techs=3, shared_techs=2,
                    facilities=[2, 3, 4, 6, 8, 22, 26, 29, 33, 41])
    cases, seen = [], set()

    def add(case_id, **changes):
        data = dict(baseline, **changes)
        encoded = json.dumps(data, sort_keys=True)
        if encoded not in seen:
            cases.append(dict(id=case_id, algorithm=ALGORITHM, input=data))
            seen.add(encoded)

    add("baseline")
    for pop, credit, extras in product((1, 2, 3, 8, 16, 63, 127),
                                      (-1, 0, 1, 2, 7, 9, 10, 11, 99, 999, 1000, 1001, 8191),
                                      ([], [1], [1, 7], [31, 127])):
        add(f"plunder-{pop}-{credit}-{'x'.join(map(str, extras)) or 'last'}",
            population=pop, defender_credits=credit, other_base_pops=extras)

    for credit, extras, reserve, deadline in product((999, 1000, 1001, 1200, 5000),
                                                    ([], [1], [5, 5], [2, 12], [12, 2]),
                                                    (0, 1, 7, 200), (49, 50, 51)):
        add(f"hq-{credit}-{'x'.join(map(str, extras)) or 'last'}-{reserve}-{deadline}",
            defender_credits=credit, other_base_pops=extras, facilities=[1, 3, 26],
            market_reserve=reserve, market_deadline=deadline)

    for pop, obj, project, seen_base, probe, recapture, home in product(
        (1, 2, 7), OBJECTIVES, (False, True), (False, True), (False, True), (False, True), (False, True)
    ):
        add(f"population-{pop}-{obj}-{int(project)}{int(seen_base)}{int(probe)}{int(recapture)}{int(home)}",
            population=pop, objective=obj, host_project=project, visible=seen_base,
            protected_home=home, probe=probe, recapture=recapture)

    for seed, facilities in product((*range(32), 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF),
                                   ([], [1, 3, 6], [26], list(range(1, 42)))):
        add(f"facilities-{len(facilities)}-seed-{seed}", rng_seed=seed, facilities=facilities)

    for pop, shared, extra, spoils, trait in product((1, 2, 4, 15, 127), (0, 1, 7, 32),
                                                    (0, 1, 2, 7, 32), (False, True), (False, True)):
        add(f"technology-{pop}-{shared}-{extra}-{int(spoils)}{int(trait)}", population=pop,
            defender_only_techs=extra, shared_techs=shared, spoils_of_war=spoils,
            faction_techsteal=trait)

    for pop, shared, extra, flags in product((1, 2, 15, 127), (0, 1, 7), (0, 1),
                                            ("spoils", "trait", "both")):
        add(f"award-{pop}-{shared}-{extra}-{flags}", population=pop, shared_techs=shared,
            defender_only_techs=extra, follow_acquisition=True, spoils_of_war=flags != "trait",
            faction_techsteal=flags != "spoils")

    return dict(version=1, name="Base capture through its technology decision", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "base-lifecycle-capture.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
