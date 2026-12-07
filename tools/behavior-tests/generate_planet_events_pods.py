"""Generate synthetic pod fallback, monolith upgrade and artifact fixtures."""

from collections import Counter
from itertools import product
import json
from pathlib import Path

from planet_events.pods_original import ALGORITHM


def generate():
    cases = []
    seen = set()
    counts = Counter()

    def add(query, **values):
        key = json.dumps([query, values], sort_keys=True)
        if key in seen:
            return
        seen.add(key)
        cases.append({"id": f"{query}-{counts[query]:04d}", "algorithm": ALGORITHM,
                      "input": {"query": query, **values}})
        counts[query] += 1

    for morale, social, weapon, used in product(range(7), range(-5, 6), (-1, 0, 3), (False, True)):
        add("monolith", morale=morale, social_morale=social, weapon_rating=weapon, upgraded=used,
            faction_morale=0, home_base=False, riot=False, creche=False, brood_pit=False, morale_immunity=False)
    for morale, social, faction, mask in product((1, 4, 5), (-4, -1, 3), (-2, 0, 2), range(16)):
        add("monolith", morale=morale, social_morale=social, weapon_rating=1, upgraded=False,
            faction_morale=faction, home_base=True, riot=bool(mask & 1), creche=bool(mask & 2),
            brood_pit=bool(mask & 4), morale_immunity=bool(mask & 8))

    # Mixed ownership and linked bases separate the global count from the owner's capacity.
    layouts = [[], [[2, False]], [[2, True]], [[1, False]], [[1, True]]]
    for linked in product((False, True), repeat=3):
        layouts.append([[1, linked[0]], [2, linked[1]], [1, linked[2]]])
    layouts.append([[1 + i % 7, i % 3 == 0] for i in range(24)])
    for bases, active, objective, artifact in product(layouts, (0, 1, 2, 3, 255), (False, True), (False, True)):
        add("artifact_pod", bases=bases, owner=1, active_artifacts=active, artifact_objective=objective,
            ocean=False, no_artifacts=False, artifact_explorer=artifact, pod_awards=3)
    for owner, ocean, disabled, objective in product(range(1, 8), (False, True), (False, True), (False, True)):
        add("artifact_pod", bases=[[owner, False]], owner=owner, active_artifacts=0,
            artifact_objective=objective, ocean=ocean, no_artifacts=disabled, artifact_explorer=False, pod_awards=0)

    for node, linked, translator, human, item, stock in product(
            (False, True), (False, True), (-1, 0, 1), (False, True), (-71, -70, -69, 2), (99, 100, 101)):
        add("artifact_base", owner=3, base=0, translator_base=translator, network_node=node,
            linked=linked, human=human, production_id=item, minerals=stock, unit_cost_rows=10)
    for slot, cost, stock in product(range(1, 8), (0, 1, 3, 10, 99, 255), (100, 32767)):
        add("artifact_base", owner=slot, base=slot, translator_base=-1, network_node=False, linked=False,
            human=False, production_id=-133, minerals=stock, unit_cost_rows=cost)

    for prereqs, owners, reactor in product(product((-2, -1, 4, 5), repeat=2), range(16), (False, True)):
        add("artifact_leap", prerequisites=list(prereqs), ancestor_owners=owners, faction_rank=3,
            reactor_unlock=reactor, weapon_unlock=False, weapon_rating=3, available_weapon=0)
    for faction_rank, weapon, available in product(range(8), (1, 2, 3, 4, 5, 15, 16, 25, 26, 27, 98, 99, 127),
                                                (0, 1, 13, 23, 25)):
        add("artifact_leap", prerequisites=[4, 5], ancestor_owners=15, faction_rank=faction_rank,
            reactor_unlock=False, weapon_unlock=True, weapon_rating=weapon, available_weapon=available)
    for owned, seed in product(range(64), (0, 1, 42, 0xFFFFFFFF)):
        add("artifact_study", owner=7, base=0, linked=False, expansion=True, enabled=15,
            ownership=owned, seed=seed, player_flags=0)
    for enabled, expansion, base in product(range(16), (False, True), (-1, 3)):
        add("artifact_study", owner=2, base=base, linked=base >= 0, expansion=expansion,
            enabled=enabled, ownership=3, seed=127, player_flags=0x110)
    return {"version": 1, "name": "Monolith interest, Unity pod artifact fallback, Alien Artifact use and leaps",
            "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "planet-events-pods.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
