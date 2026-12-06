"""Build the design availability cases of the stack and sensor suite."""

from itertools import product


def cases():
    standard = dict(operation="design", slot=2, faction=1, active=True, obsolete=0, tech=-1,
                    tech_owners=0, prereq_a=-1, prereq_b=-1, expansion=True, no_colonies=False,
                    plan=0, weapon=1, armor=1, ability_bits=0, triad=0, use_base=False,
                    base_x=4, base_y=4, sea_tiles=0, flat=True)
    rows = []
    distinct = set()

    def add(key, **updates):
        data = standard | updates
        values = tuple(data.values())
        if values not in distinct:
            rows.append({"id": "design-" + key, "algorithm": "planet_events.stack_and_sensor.v1",
                         "input": data})
            distinct.add(values)

    for slot, faction, active, obsolete in product((0, 63, 64, 127, 128, 447, 448, 511),
                                                  range(8), (False, True), (False, True)):
        add(f"slot{slot}-f{faction}-a{int(active)}-o{int(obsolete)}",
            slot=slot, faction=faction, active=active, obsolete=1 << faction if obsolete else 0)
    for faction, tech, reqs, own in product((0, 1, 7), (-2, -1, 0, 87, 88),
                                           ((-2, -1), (-1, -2), (-1, -1), (10, -2), (10, 4)),
                                           (False, True)):
        add(f"tech{tech}-f{faction}-r{reqs[0]}-{reqs[1]}-o{int(own)}", faction=faction,
            tech=tech, prereq_a=reqs[0], prereq_b=reqs[1], tech_owners=1 << faction if own else 0)
    for expansion in (False, True):
        for slot in range(10, 23):
            add(f"exp{int(expansion)}-native{slot}", slot=slot, expansion=expansion)
        for weapon in range(26):
            add(f"exp{int(expansion)}-weapon{weapon}", weapon=weapon, expansion=expansion)
        for armor in range(14):
            add(f"exp{int(expansion)}-armor{armor}", armor=armor, expansion=expansion)
        for bit in range(32):
            add(f"exp{int(expansion)}-ability{bit}", ability_bits=1 << bit, expansion=expansion)
    for plan, ban, slot in product((7, 8, 9), (False, True), (2, 64)):
        add(f"colony-plan{plan}-ban{int(ban)}-slot{slot}", plan=plan, no_colonies=ban, slot=slot)
    for x, y in ((4, 4), (0, 0), (7, 7)):
        for mask, flat in product([0, 0xFFFFFFFF, *(1 << i for i in range(32))], (False, True)):
            add(f"sea-{x}-{y}-mask{mask:x}-flat{int(flat)}", triad=1, use_base=True,
                base_x=x, base_y=y, sea_tiles=mask, flat=flat)
    for triad, use_base in product(range(3), (False, True)):
        add(f"inland-triad{triad}-base{int(use_base)}", triad=triad, use_base=use_base, sea_tiles=0)
    return rows
