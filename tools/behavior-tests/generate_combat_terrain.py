"""Generate deterministic original terrain-defense cases."""

from itertools import product
import json
from pathlib import Path

from combat.combat_terrain_original import ALGORITHM


def generate():
    cases = {}

    def add(altitude=3, rockiness=0, surface="clear", feature="none", attacker="infantry",
            defender="infantry", pholus_owner=-1):
        values = dict(altitude=altitude, rockiness=rockiness, surface=surface, feature=feature,
                      attacker=attacker, defender=defender, pholus_owner=pholus_owner)
        case_id = (f"alt{altitude}-rock{rockiness}-{surface}-{feature}-{attacker}-vs-"
                   f"{defender}-pholus{pholus_owner}")
        cases[case_id] = {"id": case_id, "algorithm": ALGORITHM, "input": values}

    for altitude, rock, surface, attacker in product(
        range(3, 8), range(3), ("clear", "forest", "fungus"), ("infantry", "foil", "aircraft", "none")
    ):
        add(altitude, rock, surface, attacker=attacker)
    for rock, surface, feature in product(range(3), ("clear", "forest", "fungus"),
                                           ("river", "base", "sensor", "bunker")):
        add(rockiness=rock, surface=surface, feature=feature)
    for rock, attacker, defender, owner in product(
        range(3), ("none", "infantry", "foil", "aircraft", "custom_psi", "mind_worms", "wild_worms"),
        ("infantry", "custom_psi", "mind_worms"), (-1, 1, 2, 7)
    ):
        add(rockiness=rock, surface="fungus", attacker=attacker, defender=defender, pholus_owner=owner)
    for altitude, feature, attacker in product(range(3), ("none", "base"), ("foil", "aircraft", "none")):
        add(altitude, feature=feature, attacker=attacker, defender="foil")
        if altitude == 2:
            add(altitude, surface="fungus", feature=feature, attacker=attacker, defender="foil")
    return {"version": 1, "name": "Original terrain defense factor and label", "cases": list(cases.values())}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "combat-terrain.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
