"""Generate specialist competitions and one-base governor assignments."""

from itertools import product
import json
from pathlib import Path

from ai_strategy.governor_original import MODES, SPECIALIST, WORKERS


def generate():
    cases = []
    def add(key, algorithm, **inputs):
        cases.append(dict(id=key, algorithm=algorithm, input=inputs))

    for left, right in ((a, b) for a in range(7) for b in range(7) if a != b):
        for size, delta, mask in product((4, 5, 6), (-1, 0, 1), (0, 1, 2, 3)):
            rows = [[-2, 0, 0, 0] for _ in range(7)]
            rows[left] = [0, 2, 1, 1]
            rows[right] = [1, 4 + delta, 0, 2]
            add(f"specialist-{left}-{right}-{size}-{delta}-{mask}", SPECIALIST,
                specialists=rows, minimum_size=5, population=size, known_mask=mask,
                faction=1 + (left + right) % 7)
    for n in range(128):
        add(f"specialist-roster-{n}", SPECIALIST, population=1 + n % 16,
            minimum_size=1 + n // 8, known_mask=n, faction=1 + n % 7,
            specialists=[[i, (n + i * 5) % 11 - 2, (n * 3 + i) % 7 - 2,
                          (n + i * 3) % 9 - 2] for i in range(7)])
    layouts = [
        ["farm", "mine", "solar", "forest"], ["arid", "rocky", "rolling", "river"],
        ["monolith", "monolith", "borehole", "farm"], ["platform", "kelp", "tidal", "shelf"],
        ["rainy", "fungus", "sea_fungus", "ocean"], ["mine", "solar", "forest", "farm"],
    ]
    for m, n, pop, profile in product(range(len(MODES)), range(len(layouts)),
                                      (1, 3, 4, 5, 6, 12), range(6)):
        add(f"workers-{MODES[m]}-{n}-{pop}-{profile}", WORKERS,
            faction=1 + (n + m) % 7, population=pop, mode=MODES[m], tiles=layouts[n],
            background=("arid", "moist", "shelf")[n % 3],
            food_per_citizen=(2, 2, 2, 1, 3, 2)[profile],
            support=(0, 5, 0, 0, 2, 4)[profile],
            satellites=[[0, 0, 0], [0, 0, 0], [3, 0, 2], [0, 2, 0],
                        [1, 0, 0], [0, 0, 4]][profile],
            project=profile == 4, doctors=min(pop, 2) if profile == 5 else 0)
    # Hold the faction and geography fixed while changing a single policy or resource input.
    for mode, pop, demand, support, power in product(MODES, (1, 3, 4), (1, 2, 3), (0, 2, 5), (0, 6)):
        add(f"workers-control-{mode}-{pop}-{demand}-{support}-{power}", WORKERS,
            faction=1, population=pop, mode=mode, tiles=["solar", "mine", "farm", "forest"],
            background="arid", food_per_citizen=demand, support=support,
            satellites=[0, 0, power], project=False, doctors=0)
    return dict(version=1, name="Original specialist and worker allocation", cases=cases)


if __name__ == "__main__":
    out = Path(__file__).parent / "cases/ai-strategy-governor.json"
    out.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n")
