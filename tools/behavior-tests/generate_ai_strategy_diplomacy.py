"""Generate directed rivalry, coalition, and regional military balance fixtures."""

from itertools import product
import json
from pathlib import Path

from ai_strategy.diplomacy_original import ALGORITHM


def region(region_id=1, **values):
    return {"region": region_id, **dict(actor_force=8, target_force=8, third_force=0,
                                         actor_bases=1, target_bases=1,
                                         actor_combat=2, target_combat=2) | values}


def generate():
    cases = []
    seen = set()

    def add(name, **changes):
        values = dict(slots=[1, 2, 3], human="none", leader="none", support=False, team_up=False,
                      intense_rivalry=False, agenda=False, profiles={}, links={}, regions=[],
                      headquarters={}, turn=100) | changes
        serialized = json.dumps(values, sort_keys=True)
        if serialized not in seen:
            cases.append(dict(id=name, algorithm=ALGORITHM, input=values))
            seen.add(serialized)

    for count, link, human, team in product(
        (0, 1, 2, 3), (0, 1, 2, 4, 8, 16, 32, 64, 0x40000, 0x4000000, 0x4000020),
        (False, True), (False, True)
    ):
        add(f"direct-b{count}-l{link:x}-h{int(human)}-team{int(team)}",
            profiles={"actor": {"base_count": count}}, links={"actor_target": link},
            human="target" if human else "none", team_up=team)
    for alien_actor, alien_target, crime_actor, crime_target in product((False, True), repeat=4):
        add(f"alien-{int(alien_actor)}{int(alien_target)}-atrocity-{int(crime_actor)}{int(crime_target)}",
            profiles={"actor": {"alien": alien_actor, "major_atrocities": int(crime_actor)},
                      "target": {"alien": alien_target, "major_atrocities": int(crime_target)}})

    for left, right, back, human in product((1, 0x2000001, 8, 16), (0, 1, 2, 8, 16), (0, 1, 2),
                                            ("third", "none")):
        add(f"triangle-l{left:x}-r{right:x}-back{back}-h{human}",
            links={"actor_third": left, "target_third": right, "third_target": back},
            human=human, regions=[region(target_force=9)])
    for own, rival, support, supporters in product(
        (0, 1, 4, 7, 8, 9, 12, 16, 32), (0, 1, 4, 7, 8, 9, 12, 16, 32),
        (False, True), (4, 16)
    ):
        if not support and supporters != 4:
            continue
        add(f"force-a{own}-t{rival}-s{int(support)}-f{supporters}", support=support,
            regions=[region(actor_force=own, target_force=rival, third_force=supporters)])
    for rid, hq, homes in product((0, 1, 2, 61, 62, 63, 64, 65, 126, 127),
                                  ("none", "actor", "target", "both"), (0, 1, 3)):
        sites = {s: rid for s in ("actor", "target") if hq in (s, "both")}
        add(f"region-{rid}-hq-{hq}-bases{homes}", headquarters=sites,
            regions=[region(rid, actor_force=4, target_force=8, actor_bases=homes, target_bases=1),
                     region(9, actor_bases=8, target_bases=8)])
    for morale, rule, rival_morale, fight in product(
        (-5, -4, -3, 0, 3, 4, 5), (-2, 0, 2), (-4, 0, 4), (-1, 0, 1)
    ):
        add(f"morale-{morale}-rule{rule}-rival{rival_morale}-fight{fight}",
            profiles={"actor": {"morale_pending": morale, "rule_morale": rule, "fight": fight},
                      "target": {"morale_pending": rival_morale}},
            human="target", leader="target", regions=[region(actor_force=4, target_force=5)])
    for commerce, blemishes, weapon, armor in product((3, 4, 5, 9, 10), (0, 2, 3, 5, 6), (3, 4, 5), (2, 4)):
        add(f"empire-c{commerce}-blemish{blemishes}-w{weapon}-armor{armor}",
            profiles={"actor": {"commerce_bonus": commerce, "best_weapon": weapon},
                      "target": {"commerce_bonus": 6, "best_armor": armor, "blemishes": blemishes}},
            regions=[region(actor_force=4, target_force=6)])
    for fight, contact, agenda, intense, human in product(
        (-1, 0, 1), (0, 1, 8, 16, 0x20000000), (False, True), (False, True), ("target", "third")
    ):
        add(f"policy-f{fight}-l{contact:x}-a{int(agenda)}-r{int(intense)}-h{human}",
            agenda=agenda, intense_rivalry=intense, human=human, leader="target",
            profiles={"actor": {"fight": fight}}, links={"actor_target": contact},
            regions=[region(actor_force=4, target_force=5)])
    for turn, count, intense, difficulty in product(
        (0, 99, 100, 224, 225, 274, 275), (4, 5, 6), (False, True), (1, 2)
    ):
        add(f"rivalry-turn{turn}-bases{count}-r{int(intense)}-d{difficulty}",
            human="third", leader="third", turn=turn, intense_rivalry=intense,
            profiles={"third": {"base_count": count, "difficulty": difficulty}},
            links={"target_third": 16}, regions=[region(target_combat=7)])
    for strength, target_strength, target_link in product(
        (0, 5, 6, 7, 8, 9, 10, 11), (4, 5, 6, 7), (0, 1, 8, 16)
    ):
        add(f"war-strength{strength}-target{target_strength}-link{target_link}",
            profiles={"third": {"military_strength": strength},
                      "target": {"military_strength": target_strength}},
            links={"actor_third": 16, "target_third": target_link},
            regions=[region(target_combat=5)])
    for actor, target in product(range(1, 8), repeat=2):
        if actor != target:
            third = next(s for s in range(7, 0, -1) if s not in (actor, target))
            add(f"slots-a{actor}-t{target}-third{third}", slots=[actor, target, third], support=True,
                regions=[region(62, actor_force=1, target_force=10, third_force=32)],
                links={"target_third": 16}, headquarters={"actor": 62, "target": 62})

    return {"version": 1, "name": "SMAX attack preference between factions on regional caches",
            "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "ai-strategy-diplomacy.json"
    path.write_text(json.dumps(generate(), sort_keys=True, indent=2) + "\n", encoding="utf-8")
