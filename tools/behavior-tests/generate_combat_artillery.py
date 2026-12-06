"""Generate synthetic original-game artillery inputs."""

from itertools import product
import json
from pathlib import Path

from combat.combat_artillery_original import ALGORITHM


def unit(altitude, weapon=4, armor=2, morale=3):
    return {"triad": "sea" if altitude < 3 else "land", "altitude": altitude,
            "weapon": weapon, "armor": armor, "morale": morale}


def suite():
    cases = []

    def add(case_id, mode, attacker, defender, *, bunker=False, sensor="none",
            altitude_percent=25, land_guns_percent=50, sensor_percent=25):
        cases.append({
            "id": case_id, "algorithm": ALGORITHM,
            "input": dict(mode=mode, attacker=attacker, defender=defender, bunker=bunker,
                          sensor=sensor, altitude_percent=altitude_percent,
                          land_guns_percent=land_guns_percent, sensor_percent=sensor_percent),
        })

    # Every ordered altitude pair with disabled, stock and custom rule settings.
    for a, d, (ap, gp) in product(range(8), range(8), ((0, 0), (25, 50), (33, 75))):
        add(f"duel-alt-{a}-{d}-rules-{ap}-{gp}", "duel", unit(a), unit(d),
            altitude_percent=ap, land_guns_percent=gp)
    # Choose asymmetric weapons and morale levels while preserving a direct
    # zero-bonus control in the same orientation.
    for a, d, (aw, dw), (am, dm) in product(
        (1, 3, 7), (0, 3, 6), ((1, 24), (3, 5), (24, 1)), ((0, 6), (2, 3), (6, 0))
    ):
        for enabled in (False, True):
            add(f"duel-stats-{a}-{d}-w{aw}-{dw}-m{am}-{dm}-{int(enabled)}", "duel",
                unit(a, weapon=aw, morale=am), unit(d, weapon=dw, morale=dm),
                altitude_percent=17 if enabled else 0, land_guns_percent=31 if enabled else 0)

    for a, d, bunker, sensor in product(range(8), (3, 5, 7), (False, True),
                                        ("none", "target", "near", "distant")):
        add(f"bombard-alt-{a}-{d}-b{int(bunker)}-{sensor}", "bombardment", unit(a), unit(d),
            bunker=bunker, sensor=sensor)
    for a, (aw, da), (am, dm), (sensor, sp) in product(
        (1, 3, 7), ((1, 12), (9, 3), (24, 1)), ((0, 6), (2, 3), (6, 0)),
        (("target", 0), ("target", 33), ("near", 100), ("distant", 100)),
    ):
        add(f"bombard-stats-{a}-w{aw}-a{da}-m{am}-{dm}-{sensor}-{sp}", "bombardment",
            unit(a, weapon=aw, morale=am), unit(3, armor=da, morale=dm),
            bunker=True, sensor=sensor, altitude_percent=17, sensor_percent=sp)
    return {"version": 1, "name": "Artillery duel and bombardment strengths", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "combat-artillery.json"
    path.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
