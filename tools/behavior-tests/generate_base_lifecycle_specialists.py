"""Generate role, ownership, population, mood and packed-slot specialist fixtures."""

from itertools import product
import json
from pathlib import Path

from base_lifecycle.specialists_original import ALGORITHM, NAMES, TECHS, validate_input


def generate():
    cases = []
    seen = set()

    def add(identity, **changes):
        data = dict(known_techs=[], population=5, minimum_size=5, jobs=[], overflow=0,
                    difficulty=3, social_talent=0, edited_slot=None)
        data.update(changes)
        validate_input(data)
        key = json.dumps(data, sort_keys=True)
        if key not in seen:
            cases.append(dict(id=identity, algorithm=ALGORITHM, input=data))
            seen.add(key)

    for mask, role, pop in product(range(32), NAMES, (4, 5, 6)):
        techs = [tech for i, tech in enumerate(TECHS) if mask & (1 << i)]
        for selected in (False, True):
            add(f"menu.{mask}.{role}.{pop}.{int(selected)}", jobs=[role], known_techs=techs,
                population=pop, edited_slot=0 if selected else None)

    for name, pop, difficulty in product(NAMES, (2, 3, 5, 8), (0, 3, 5)):
        for count in sorted({0, 1, pop // 2, pop - 1, pop}):
            add(f"mood.{name}.{pop}.{difficulty}.{count}", jobs=[name] * count, population=pop,
                difficulty=difficulty, known_techs=[ROLES_TECH[name]] if name in ROLES_TECH else [])

    for count, mask in product((7, 8, 9, 15, 16, 17, 18, 24, 32, 64), (0, 1, 3, 7, 15, 31)):
        jobs = [NAMES[i % len(NAMES)] for i in range(min(count, 16))]
        techs = [tech for i, tech in enumerate(TECHS) if mask & (1 << i)]
        add(f"packed.{count}.{mask}", jobs=jobs, population=count, overflow=max(count - 16, 0),
            known_techs=techs, edited_slot=count - 1)

    for threshold, role, rating in product((1, 2, 4, 8, 16), NAMES, (-2, 0, 2)):
        for pop in sorted({max(1, threshold - 1), threshold, threshold + 1}):
            add(f"rule.{threshold}.{role}.{rating}.{pop}", jobs=[role], population=pop,
                known_techs=list(TECHS), minimum_size=threshold, social_talent=rating)
    return dict(version=1, name="base-lifecycle-specialists", cases=cases)


ROLES_TECH = {"engineer": 10, "librarian": 32, "thinker": 41, "empath": 47, "transcend": 64}


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "cases/base-lifecycle-specialists.json"
    path.write_text(json.dumps(generate(), indent=2) + "\n", encoding="utf-8")
