"""Generate battle-stage fixtures without producing any reference answers."""

from itertools import product
import json
from pathlib import Path

from combat_tactical import air_battle, assault, elimination
from combat_tactical.resolution_original import ALGORITHM, PLANS, TRIADS

ROOT = Path(__file__).resolve().parent


def unit(triad="land", plan="combat", reactor=1, damage=0):
    return dict(triad=triad, plan=plan, reactor=reactor, damage=damage)


def build():
    cases = []

    def add(stage, **values):
        cases.append(dict(algorithm=ALGORITHM, id=f"{stage}-{len(cases):04d}", input=dict(stage=stage, **values)))

    for a, d, psi, seed, (offense, defense) in product((1, 2, 4), (1, 3, 4), ("none", "weapon", "armor"),
                                                       (0, 1, 135, 65535), ((1, 1), (64, 32), (33, 64))):
        for at, dt in (("air", "land"), ("air", "air"), ("sea", "sea")):
            add("round", attacker=unit(at, reactor=a, damage=0 if seed == 0 else a*10-1),
                defender=unit(dt, reactor=d, damage=0 if seed == 1 else d*10-2),
                offense=offense, defense=defense, psi_source=psi, seed=seed)
    for triad, reactor, site, caps, seed in product(
            TRIADS, (1, 2, 4), ("clear", "bunker", "base"), ([50, 50, 100], [25, 75, 99], [0, 100, 50]),
            (1, 17, 319, 32767)):
        for damage in (0, reactor*5-1, reactor*5, reactor*10-1):
            add("bombard", defender=unit(triad, reactor=reactor, damage=damage), site=site, caps=caps,
                offense=32, defense=2, seed=seed)
    for p, site, psi, owner, primary in product(PLANS, ("land", "ocean", "sea_base"),
                                               ("none", "weapon", "armor"), (0, 2), (1, 2)):
        add("collateral", attacker=unit(reactor=3), stack=[unit("sea", "combat", 2, 17),
            unit("land", p, 1, 0 if p == "artifact" else 7), unit("air", "probe", 4, 33)],
            primary=primary, site=site, psi_source=psi, owner=owner)
    for plans in product(("artifact", "colony", "combat"), repeat=3):
        add("collateral", attacker=unit(), stack=[unit(plan=p) for p in plans],
            primary=2, site="land", psi_source="none", owner=2)
    for pop, gas, protection, objective, (occupied, water, difficulty) in product(
            (1, 2, 3, 5, 10), (False, True), ("none", "perimeter", "tachyon", "citizens"),
            (False, True), ((False, False, 3), (False, False, 0), (False, True, 3), (True, False, 3))):
        add("base", population=pop, gas=gas, protection=protection, objective=objective,
            occupied=occupied, launch_water=water, difficulty=difficulty)
    for (attacker, human), diff, turn, (base, hq, bases), gas in product(
            ((0, "defender"), (0, "neither"), (1, "attacker"), (1, "defender"), (1, "neither")),
            range(6), (14, 15, 49, 50), ((False, False, 2), (True, False, 1), (True, True, 3),
                                         (True, True, 4)), (False, True)):
        add("adjust", attacker_owner=attacker, defender_owner=2, former=False, visible=True, human=human, difficulty=diff, turn=turn,
            base=base, hq=hq, bases=bases, gas=gas, offense=255, defense=129)
    for (a, d, human), turn, former, visible in product(
            ((1, 0, "attacker"), (1, 0, "neither"), (0, 2, "neither")),
            (1, 14, 15, 50), (True, False), (True, False)):
        if a == 0 and not former:
            continue
        add("adjust", attacker_owner=a, defender_owner=d, human=human,
            difficulty=3, turn=turn, base=False, hq=False, bases=2, gas=False, offense=255, defense=129,
            former=former, visible=visible)
    for policy, ability, (weapon_psi, armor_psi), base, repealed, apply in product(
            ("neutral", "retaliation", "wanton", "revenge", "vendetta"), (False, True),
            ((False,False), (True,False), (False,True)), (False,True), (False,True), (False,True)):
        add("gas_decision", ability=ability, policy=policy, weapon_psi=weapon_psi, armor_psi=armor_psi,
            base=base, repealed=repealed, apply=apply)
    for values in (*air_battle.rows(), *elimination.rows(), *assault.rows()):
        add(**values)
    return dict(version=1, name="Tactical battle resolution checkpoints", cases=cases)


if __name__ == "__main__":
    path = ROOT/"cases/combat-tactical-resolution.json"
    path.write_text(json.dumps(build(), indent=2) + "\n", encoding="utf-8")
