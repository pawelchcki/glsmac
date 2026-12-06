"""Generate promotion, monolith, stack ordering and withdrawal inputs."""

from itertools import permutations, product
import json
from pathlib import Path

from combat_tactical.promotion_original import (
    ALGORITHM, CHASSIS_PROFILES, HOME_PROFILES, PLANS, PROJECTS, TERRAIN, WEAPONS,
)


def suite():
    cases = []
    used = set()

    def add(case_id, action, defaults, **changes):
        values = {**defaults, "action": action, **changes}
        encoded = json.dumps(values, sort_keys=True)
        if encoded not in used:
            used.add(encoded)
            cases.append({"id": case_id, "algorithm": ALGORITHM, "input": values})

    common = dict(morale=2, social=0, faction_morale=0, home="none", weapon="conventional", seed=0)
    promote = dict(common, plan="combat", missile=False, armor=1, command_nexus="absent", citizens_defense="absent")
    for morale, rating, seed in product(range(7), range(-4, 5), (0, 1, 2, 0xFFFFFFFF)):
        add(f"promotion-{morale}-{rating}-{seed}", "promote", promote, morale=morale, social=rating, seed=seed)
    for home, bonus, morale in product(HOME_PROFILES, range(-3, 4), (0, 2, 4, 6)):
        add(f"home-{home}-{bonus}-{morale}", "promote", promote, morale=morale, social=-2,
            home=home, faction_morale=bonus)
    for plan, weapon, armor, missile in product(PLANS, WEAPONS, (1, 2), (False, True)):
        add(f"design-{plan}-{weapon}-{armor}-{int(missile)}", "promote", promote,
            plan=plan, weapon=weapon, armor=armor, missile=missile)
    for nexus, cdf, home in product(PROJECTS, PROJECTS, ("plain", "creche", "riot_creche")):
        add(f"project-{nexus}-{cdf}-{home}", "promote", promote, home=home, social=-4,
            morale=5, command_nexus=nexus, citizens_defense=cdf)

    monolith = dict(common, already_upgraded=False, damage=0, visited=False, turn=99)
    for morale, rating, damaged, upgraded, weapon in product(range(7), (-4, 0, 4), (0, 9), (False, True), WEAPONS):
        add(f"monolith-{morale}-{rating}-{damaged}-{int(upgraded)}-{weapon}", "monolith", monolith,
            morale=morale, social=rating, damage=damaged, already_upgraded=upgraded, weapon=weapon)
    for visited, turn, seed in product((False, True), (0, 99, 100, 101), (0, 1, 13, 0xFFFFFFFF)):
        add(f"visit-{int(visited)}-{turn}-{seed}", "monolith", monolith, visited=visited, turn=turn, seed=seed)

    for seed in range(64):
        add(f"late-visited-{seed}", "monolith", monolith, visited=True, turn=100, seed=seed)

    retreat = dict(attacker="infantry", defender="speeder", reactor=1, damage=0, weapon="conventional",
                   hold=False, state_40=False, jammer=False, wave=False, terrain="open", stack_size=1, combat_type=0)
    for attacker, defender, reactor in product(CHASSIS_PROFILES, CHASSIS_PROFILES, range(1, 5)):
        for damage in (0, reactor * 5 - 1, reactor * 5, reactor * 5 + 1, reactor * 10 - 1):
            add(f"speed-{attacker}-{defender}-{reactor}-{damage}", "retreat", retreat,
                attacker=attacker, defender=defender, reactor=reactor, damage=damage)
    for jammer, wave, size, terrain, hold in product((False, True), (False, True), range(1, 4), TERRAIN, (False, True)):
        add(f"screen-{int(jammer)}-{int(wave)}-{size}-{terrain}-{int(hold)}", "retreat", retreat,
            jammer=jammer, wave=wave, stack_size=size, terrain=terrain, hold=hold)
    for state, mode, weapon in product((False, True), range(4), WEAPONS):
        add(f"mode-{int(state)}-{mode}-{weapon}", "retreat", retreat, state_40=state, combat_type=mode, weapon=weapon)

    withdrawal = dict(obstacle="water", blocked=0, defender="speeder", damage=0,
                      offense_strength=12, defense_strength=2, seed=1)
    for obstacle, mask, seed in product(("water", "supply_pod", "fungus"), range(8), (0, 1, 67)):
        add(f"escape-{obstacle}-{mask}-{seed}", "withdrawal", withdrawal,
            obstacle=obstacle, blocked=mask, seed=seed)
    for chassis, damage, strengths, seed in product(("infantry", "speeder", "hovertank"),
                                                    (0, 1, 4, 5, 6, 9), ((1, 1), (4, 4), (2, 12), (12, 2)), (0, 1)):
        add(f"escape-rounds-{chassis}-{damage}-{strengths[0]}-{strengths[1]}-{seed}", "withdrawal", withdrawal,
            defender=chassis, damage=damage, offense_strength=strengths[0], defense_strength=strengths[1], seed=seed)

    for size in range(1, 5):
        for order in permutations(range(size)):
            for selected in order:
                add(f"stack-{''.join(map(str, order))}-{selected}", "stack_order", {},
                    order=list(order), selected=selected)
    return {"version": 1, "name": "Tactical promotion, monolith and disengagement eligibility", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "combat-tactical-promotion.json"
    path.write_text(json.dumps(suite(), indent=2) + "\n", encoding="utf-8")
