"""Build the synthetic defender selection through survivor recovery matrix."""

from itertools import product
import json
from pathlib import Path

from chained_scenarios.combat_chain_original import ALGORITHM, ATTACKERS, PAIRS, SITES


def suite():
    cases = []
    for a, pair, site, damage, reverse, morale, seed in product(
            ATTACKERS, PAIRS, SITES, (0, 8), (False, True), (1, 5), (3, 41)):
        values = dict(attacker=a, defenders=list(pair), site=site, first_damage=damage,
                      reverse=reverse, morale=morale, seed=seed)
        case_id = f"combat-{a}-{pair[0]}-{pair[1]}-{site}-d{damage}-r{int(reverse)}-m{morale}-s{seed}"
        cases.append(dict(id=case_id, algorithm=ALGORITHM, input=values))
    return dict(version=1, name="Chained defender selection, battle, elimination and recovery", cases=cases)


if __name__ == "__main__":
    path = Path(__file__).parent / "cases/chained-scenarios-combat.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
