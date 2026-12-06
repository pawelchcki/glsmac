"""Generate deterministic upkeep probes on both sides of population and resource transitions."""

from itertools import product
import json
from pathlib import Path

from base_lifecycle.growth_original import ALGORITHM, HOSTS


def suite():
    cases = []
    seen = set()

    def add(label, **data):
        key = tuple(sorted(data.items()))
        if key not in seen:
            cases.append(dict(id=label, algorithm=ALGORITHM, input=data))
            seen.add(key)

    ordinary = dict(operation="growth", social_growth=0, creche=False, golden_age=False,
                    hab_complex=False, hab_dome=False, objective=False, cloning_vats="unbuilt")
    for pop, rating, food in product((1, 3, 7), (-3, -2, 0, 5, 6), (0, 1, 2, 3)):
        for stock in (0, 1, 9, 10, 11, 19, 20, 21, 39, 40, 41, 79, 80, 81, 110):
            add(f"storage-{pop}-{rating}-{food}-{stock}", **(ordinary | dict(population=pop,
                social_growth=rating, nutrient_storage=stock, nutrient_intake=2 * pop + food)))
    for rate, creche, age, host, surplus in product((-3, 0, 1, 2, 3, 4, 5, 6, 7),
            (False, True), (False, True), HOSTS, (0, 1, 2, 3)):
        add(f"boom-{rate}-{int(creche)}-{int(age)}-{host}-{surplus}", **(ordinary | dict(
            population=4, social_growth=rate, creche=creche, golden_age=age, cloning_vats=host,
            nutrient_storage=7, nutrient_intake=8 + surplus)))
    for pop, complex_, dome, rating, stock in product((6, 7, 8, 13, 14, 15, 126), (False, True),
                                                       (False, True), (0, 6), (1, 1024)):
        add(f"hab-{pop}-{int(complex_)}-{int(dome)}-{rating}-{stock}", **(ordinary | dict(
            population=pop, social_growth=rating, hab_complex=complex_, hab_dome=dome,
            nutrient_storage=stock, nutrient_intake=2 * pop + 2)))
    for pop, stock, objective in product((1, 2, 3, 7), (-3, -1, 0, 1, 2, 4, 9), (False, True)):
        for intake in sorted({0, 2 * pop - 2, 2 * pop - 1, 2 * pop, 2 * pop + 1}):
            add(f"food-{pop}-{stock}-{int(objective)}-{intake}", **(ordinary | dict(
                population=pop, objective=objective, nutrient_storage=stock, nutrient_intake=intake)))

    for pop in (1, 2, 3, 4, 5, 6, 7, 8, 15, 16, 63, 127):
        talents = {0, 1, pop // 2, (pop+1) // 2, min(pop, (pop+1)//2+1), pop}
        for t in sorted(talents):
            drones = {v for v in (0, 1, t-1, t, t+1, pop-t) if 0 <= v <= pop-t}
            for dr, flags in product(sorted(drones), range(4)):
                add(f"mood-{pop}-{t}-{dr}-{flags}", operation="happiness", population=pop,
                    talents=t, drones=dr, prior_age=bool(flags & 1), prior_riot=bool(flags & 2),
                    staple_turns=0, telepathic_matrix="unbuilt")
    for drones, flags, staple, host in product((0, 1, 2, 3, 5), range(4), (0, 1, 8), HOSTS):
        add(f"pacify-{drones}-{flags}-{staple}-{host}", operation="happiness", population=7,
            talents=2, drones=drones, prior_age=bool(flags & 1), prior_riot=bool(flags & 2),
            staple_turns=staple, telepathic_matrix=host)

    for surplus, queued, last, host in product((*range(-2, 18), 30, 31, 32, 63, 1024),
                                                (False, True), (False, True), HOSTS):
        add(f"stockpile-{surplus}-{int(queued)}-{int(last)}-{host}", operation="stockpile",
            mineral_surplus=surplus, prior_economy=17, queued=queued, was_queued=last, energy_grid=host)
    for pop, difficulty, stock, objective, pod in product((1, 2, 4, 15), range(6), (-1, 0, 1, 57),
                                                      (False, True), (False, True)):
        add(f"pod-{pop}-{difficulty}-{stock}-{int(objective)}-{int(pod)}", operation="colony",
            population=pop, difficulty=difficulty, nutrient_storage=stock, objective=objective, colony_plan=pod)

    return dict(version=1, name="Base growth, happiness, Stockpile Energy and colony population", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "base-lifecycle-growth.json"
    path.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
