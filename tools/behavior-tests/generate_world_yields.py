#!/usr/bin/env python3
"""Generate deterministic tile yield inputs, including isolated branch witnesses."""

from itertools import product
import json
from pathlib import Path

from world_rules.world_yields_original import ALGORITHM, BONUSES, FACILITIES, LAND, LANDMARKS, SEA


def suite():
    cases = []
    seen = set()
    default = dict(altitude=3, rainfall=0, rockiness=0, surface="bare", bonus="none",
                   river=False, landmark="none", landmark_code=0, landmark_disabled=False,
                   techs=[], planet=0, economy=0, facilities="none", mirror_neighbors=0,
                   manifold_project=False)

    def add(case_id, **changes):
        data = default | changes
        key = json.dumps(data, sort_keys=True)
        if key not in seen:
            cases.append({"id": case_id, "algorithm": ALGORITHM, "input": data})
            seen.add(key)

    for altitude, rain, rocks in product(range(3, 8), range(3), range(3)):
        for surface in ("bare", "farm", "mine", "road-mine", "solar", "farm-soil-condenser"):
            add(f"land-a{altitude}-r{rain}-s{rocks}-{surface}", altitude=altitude,
                rainfall=rain, rockiness=rocks, surface=surface)
    for surface, bonus, caps in product(LAND, BONUSES, (False, True)):
        add(f"land-improved-{surface}-{bonus}-caps{int(caps)}", altitude=6, rainfall=2,
            rockiness=1, surface=surface, bonus=bonus, river=True, techs=[49, 59, 60] if caps else [])
    for altitude, surface, bonus in product(range(3), SEA, BONUSES):
        for techs, tag in (([], "early"), ([62], "sea-tech"), ([49, 59, 60, 62], "late")):
            add(f"sea-a{altitude}-{surface}-{bonus}-{tag}", altitude=altitude, surface=surface,
                bonus=bonus, techs=techs)
    for altitude, landmark, disabled in product((2, 4), LANDMARKS, (False, True)):
        add(f"landmark-a{altitude}-{landmark}-off{int(disabled)}", altitude=altitude, landmark=landmark,
            landmark_disabled=disabled, surface="kelp-platform" if altitude < 3 else "road-mine")
    for landmark, code in product(("crater", "volcano", "fossil"), (0, 5, 6, 8, 9, 20)):
        add(f"landmark-{landmark}-code{code}", landmark=landmark, landmark_code=code)
    for mask in range(8):
        techs = sorted(t for i, t in enumerate((49, 60, 59)) if mask & 1 << i)
        for surface in ("farm-soil", "road-mine", "farm-solar", "borehole"):
            add(f"cap-mask{mask}-{surface}", altitude=7, rainfall=2,
                rockiness=2 if surface == "road-mine" else 0, surface=surface, techs=techs)
    for altitude, planet, project in product((1, 2, 3), (-4, -3, -1, 0, 1, 2, 3, 4), (False, True)):
        for tag, techs in (("none", []), ("n", [6]), ("m", [74]), ("e", [47]),
                           ("stack", [6, 28, 47, 56, 57, 63, 64, 74])):
            add(f"fungus-a{altitude}-p{planet}-project{int(project)}-{tag}", altitude=altitude,
                planet=planet, manifold_project=project, surface="fungus", techs=techs)
    for altitude, fac, rating in product((2, 3), FACILITIES, range(-3, 6)):
        add(f"base-a{altitude}-{fac}-econ{rating}", altitude=altitude, facilities=fac,
            economy=rating, surface="base", river=altitude == 3)
    for altitude, count, caps in product(range(3, 8), range(4), (False, True)):
        add(f"solar-a{altitude}-adjacent{count}-caps{int(caps)}", altitude=altitude,
            surface="solar", mirror_neighbors=count, techs=[59] if caps else [])
    for surface, fac in product(("forest", "kelp-platform", "kelp-tidal"), ("none", "sea", "forest")):
        add(f"worked-facilities-{surface}-{fac}", altitude=3 if surface == "forest" else 2,
            surface=surface, facilities=fac, techs=[49, 59, 60, 62])
    return {"version": 1, "name": "SMAX land and sea tile resource yields", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "world-yields.json"
    path.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
