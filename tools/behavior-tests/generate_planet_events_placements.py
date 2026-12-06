"""Additional placement fixtures for the stack and sensor suite."""

from itertools import product

from planet_events.placements import ACTIONS


def cases():
    rows = []

    def add(identity, mode, **values):
        rows.append({"id": "placement-" + identity, "algorithm": "planet_events.stack_and_sensor.v1",
                     "input": {"operation": "placement", "mode": mode, **values}})

    for action, name in enumerate(ACTIONS):
        for land, sea, known in product((-2, -1, 0), (-2, -1, 1), range(4)):
            add(f"{name}-land{land}-sea{sea}-known{known}", "availability", action=action, owner=7,
                land_tech=land, sea_tech=sea, known=known, project_owner=0, no_terraform=False)
        for project, rule in product((1, 3), (False, True)):
            add(f"{name}-weather{project}-rule{int(rule)}", "availability", action=action, owner=3,
                land_tech=0, sea_tech=1, known=0, project_owner=project, no_terraform=rule)
    for altitude, items, knows in product((0, 1, 2, 3, 5, 7),
                                          (0, 4, 8, 0x20, 0x80, 0x100, 0x800, 0x40000, 0x80000000,
                                           0x10, 0x40, 0x2000, 0x8000, 0x200000, 0x400000, 0x1000000), (False, True)):
        add(f"site-band{altitude}-items{items:x}-known{int(knows)}", "site", altitude=altitude,
            rainfall=0, rockiness=0, items=items, tile_owner=1, surround_owner=-1, sensor="none", knows_tech=knows)
    for owner, surround, sensor, rain, rock in product((-1, 1, 2), (-1, 1, 2),
                                                       ("none", "adjacent", "two_away", "far"), range(3), range(3)):
        add(f"survey-own{owner}-ring{surround}-{sensor}-rain{rain}-rock{rock}", "site", altitude=4,
            rainfall=rain, rockiness=rock, items=0, tile_owner=owner, surround_owner=surround, sensor=sensor,
            knows_tech=True)
    return rows
