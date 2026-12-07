"""Generate stack-transfer, vehicle census and Geosynchronous Survey Pod fixtures."""

from itertools import permutations, product
import json
from pathlib import Path

import generate_planet_events_designs as designs
import generate_planet_events_placements as placements
from planet_events.stacks_original import ALGORITHM, DESIGNS, HEIGHT, WIDTH


def generate():
    cases = []

    def add(identity, op, **fixture):
        cases.append({"id": identity, "algorithm": ALGORITHM, "input": {"operation": op, **fixture}})

    def transfer(identity, source, destination, move, units, **options):
        settings = {"owner_filter": -1, "same_site": False, "source_items": 0, "destination_items": 0}
        add(identity, "transfer", source=list(source), destination=list(destination), move=move,
            units=units, **(settings | options))

    units = [{"owner": f, "design": i, "morale": i} for i, f in enumerate((0, 2, 7, 2))]
    for order in permutations(range(4)):
        for split in range(1, 5):
            for move, same in product(order[:split], (False, True)):
                transfer(f"links-{''.join(map(str, order))}-n{split}-v{move}-same{int(same)}",
                         order[:split], order[split:], move, units, same_site=same, destination_items=0x94)

    # Move a single vehicle over preserved improvements and in/out of base tiles.
    for slot, design, mask in product((0, 1, 7), range(len(DESIGNS)), (0, 1, 4, 128, 0x800, 0x40000, 0x100000, 0x80000000)):
        transfer(f"singleton-owner{slot}-design{design}-items{mask:x}", [0], [], 0,
                 [{"owner": slot, "design": design, "morale": 3}], source_items=mask, destination_items=mask)

    # Native cargo grades, positive/psi weapon strength, and mixed filtered stacks.
    for grade, owner, filt in product(range(7), (0, 1, 6, 7), range(-1, 8)):
        units = [{"owner": owner if i % 2 else 1, "design": i % len(DESIGNS), "morale": grade}
                 for i in range(12)]
        transfer(f"large-grade{grade}-f{owner}-query{filt}", [9, 7, 3, 2, 1, 4, 6, 5, 0], [8, 11, 10], 4,
                 units, owner_filter=filt, source_items=0x100084, destination_items=0x801)

    def sensor(identity, x, y, bases, items=0, flat=False):
        add(identity, "sensor", x=x, y=y, items=items, bases=bases, flat=flat)

    for x, y in ((x, y) for y in range(HEIGHT) for x in range(y % 2, WIDTH, 2)):
        for flat, site, enabled in product((False, True), ((0, 0), (15, 7)), (False, True)):
            sensor(f"sensor-grid-{x}-{y}-flat{int(flat)}-base{site[0]}-facility{int(enabled)}",
                   x, y, [{"x": site[0], "y": site[1], "survey": enabled}], flat=flat)
    for x, y in ((0, 0), (1, 1), (2, 0), (4, 2), (15, 7), (8, 4)):
        for flags, reverse, items in product(range(4), (False, True), (0, 4, 0x80000000, 0x80000880)):
            bases = [{"x": 0, "y": 2, "survey": bool(flags & 1)},
                     {"x": 2, "y": 0, "survey": bool(flags & 2)}]
            sensor(f"sensor-tie-{x}-{y}-fac{flags}-reverse{int(reverse)}-items{items:x}",
                   x, y, bases[::-1] if reverse else bases, items)
    for items in (0, 1, 4, 128, 0x800, 0x40000, 0x80000000):
        sensor(f"sensor-empty-items{items:x}", 8, 4, [], items)
    cases.extend(designs.cases())
    cases.extend(placements.cases())
    return {"version": 1, "name": "Stack census, tile transfers and sensor source", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "planet-events-stacks.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
