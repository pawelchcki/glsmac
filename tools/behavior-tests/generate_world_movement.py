"""Generate adjacent tile, infrastructure, chassis and fungus movement fixtures."""

from itertools import product
import json
from pathlib import Path


def tile(*items, altitude=3, rockiness=0):
    return {"altitude": altitude, "rockiness": rockiness, "items": list(items)}


def suite():
    cases = []
    seen = set()

    def add(family, src, dst, **changes):
        data = dict(source=src, destination=dst, chassis=0, chassis_speed=1, unit_slot=0,
                    faction=1, offense=1, plan=0, planet=0, xeno_owner=-1, antigrav=False,
                    toggle=False, step="diagonal", road_rate=3)
        data.update(changes)
        key = json.dumps(data, sort_keys=True)
        if key not in seen:
            seen.add(key)
            cases.append({"id": f"{family}-{len(cases):04d}", "algorithm": "world.movement_step_cost.v1",
                          "input": data})

    features = ((), ("road",), ("tube",), ("road", "tube"), ("base",), ("river",),
                ("road", "river"), ("fungus",), ("forest",))
    for src, dst, step, faction in product(features, features, ("diagonal", "east", "seam", "north"), (0, 7)):
        add("network", tile(*src), tile(*dst), step=step, faction=faction)
    for chassis, rocky, items, toggle, antigrav in product(
            range(9), range(3), ((), ("forest",), ("fungus",)), (False, True), (False, True)):
        add("surface", tile(), tile(*items, rockiness=rocky), chassis=chassis, chassis_speed=2,
            antigrav=antigrav, toggle=toggle)
    for slot, owner, planet, plan, speed in product((0, 8, 15, 19, 63), (-1, 1, 2),
                                                   (-1, 0, 1), (0, 9, 12), (1, 4)):
        add("fungus", tile(), tile("fungus"), unit_slot=slot, xeno_owner=owner,
            planet=planet, plan=plan, chassis_speed=speed)
    for chassis, slot, source, destination, owner in product(
            (0, 3, 4, 5), (0, 9), (1, 3), (0, 1, 2, 3, 7), (-1, 1, 2)):
        add("coast", tile(altitude=source), tile("fungus", altitude=destination),
            chassis=chassis, unit_slot=slot, xeno_owner=owner)
    for faction, rate, offense in product(range(8), (1, 2, 3, 6, 12), (-1, 0, 127)):
        add("units", tile(), tile("fungus", rockiness=2), faction=faction, road_rate=rate, offense=offense)
    return {"version": 1, "name": "world-movement", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "world-movement.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n")
