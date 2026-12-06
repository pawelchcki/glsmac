#!/usr/bin/env python3
"""Build synthetic Manifold Nexus maps and seven-faction rosters."""

from itertools import product
import json
from pathlib import Path

from smax_expansion.nexus_original import ALGORITHM


def tile(owner, visibility, x=0, y=0, landmark="nexus", code=0, disabled=False):
    return dict(owner=owner, visibility=visibility, x=x, y=y, landmark=landmark,
                code=code, disabled=disabled)


def suite():
    cases = []
    # Innate PLANET/RESEARCH pairs model only these two stock opening ratings.
    planet = [0, 0, 0, 0, 2, 1, -1]
    research = [2, 0, -2, 0, 0, 0, 0]

    def add(name, tiles, aliens=192, innate_planet=planet, innate_research=research):
        cases.append({"id": name, "algorithm": ALGORITHM,
                      "input": dict(tiles=tiles, alien_mask=aliens, innate_planet=innate_planet,
                                    innate_research=innate_research)})

    add("empty-map", [])
    for owner, seen in product(range(-1, 8), (0, 1, 2, 4, 8, 16, 32, 64, 128, 254, 255)):
        add(f"owner-{owner}-visible-{seen}", [tile(owner, seen, 3, 1)])
    for owner, kind, code, disabled in product((1, 5, 6, 7),
            ("none", "nexus", "unity", "fossil", "nexus_and_fossil"), (0, 1, 15, 127), (False, True)):
        add(f"mark-{kind}-{owner}-{code}-{int(disabled)}", [tile(owner, 254, 4, 2, kind, code, disabled)])
    for first, last, visible in product(range(1, 8), range(1, 8), range(4)):
        add(f"two-centers-{first}-{last}-visibility-{visible}",
            [tile(first, 254 if visible & 1 else 0), tile(last, 254 if visible & 2 else 0, 4, 2)])
    for mask in range(0, 256, 2):
        add(f"seven-centers-alien-mask-{mask}", [tile(i, 1 << i, x, y)
            for i, (x, y) in enumerate(((0, 0), (2, 0), (4, 0), (1, 1), (3, 1), (5, 1), (0, 2)), 1)],
            aliens=mask)
    for p, r, enabled in product((-4, -1, 0, 1, 4), (-4, -1, 0, 1, 4), (False, True)):
        add(f"innate-{p}-{r}-center-{int(enabled)}", [tile(7, 128 if enabled else 0)],
            innate_planet=[p] * 7, innate_research=[r] * 7)
    return {"version": 1, "name": "Manifold Nexus control and social ratings", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "cases/smax-expansion-nexus.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
