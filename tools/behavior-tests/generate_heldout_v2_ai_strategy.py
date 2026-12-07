"""Generate blind interacting policy, production, allocation and map-decision fixtures."""

from ai_strategy import colony_original as colony, diplomacy_original as diplomacy
from ai_strategy import governor_original as governor, production_original as production
from ai_strategy import production_world, social_original as social, upgrade
from ai_strategy.world import TERRAIN
from generate_ai_strategy_diplomacy import region
from heldout_stress_v2.common import Builder, write_suite


TOPIC = "ai-strategy"
BOOL = (False, True)
ITEMS = (-106, -71, -70, -69, -65, -64, -10, -1, 0, 1, 63, 64, 511)


def policy(r):
    mandate = r.randint(1, 12)
    return dict(slot=r.randint(1, 7), priorities=[r.randrange(2) for _ in range(4)],
                current=[r.randrange(4) for _ in range(4)], fight=r.randint(-1, 1),
                agenda=mandate, opposition=r.choice((mandate, r.randint(0, 12))),
                known_tech_mask=r.randrange(4096), population=r.sample((1, 6, 7, 8, 13, 14, 15, 32), r.randint(1, 3)),
                relation=r.choice(tuple(social.RELATIONS)), rival_mind_control_total=r.randrange(25),
                focus_rating=r.choice((0, 0, 0, 1, 3, 5, 10)))


def unit(r):
    return dict(population=r.randint(1, 8), region_plan=r.randrange(9), terrain=r.choice(production_world.TERRAINS),
                garrison=r.choice(BOOL), food_per_citizen=r.randint(1, 4), former_available=r.choice(BOOL))


def claims(r):
    score = r.choice((-2**31 + 1, -2, -1, 0, 1, 2, 2**31 - 2))
    item = r.choice(ITEMS)
    return dict(item=item, score=score,
                priorities={priority: dict(active=r.choice(BOOL), item=r.choice((item, item, r.choice(ITEMS))),
                                           score=score + r.choice((-1, 0, 1)))
                            for priority in production.PRIORITIES})


def retool(r):
    item = r.choice(ITEMS)
    facilities = r.sample(range(1, 65), r.randrange(5))
    if r.choice(BOOL):
        facilities.append(10)
    if -64 <= item <= -1 and r.choice(BOOL):
        facilities.append(-item)
    return dict(base=r.randrange(8), item=item, queued=r.choice((item, r.choice(ITEMS))),
                strictness=r.randrange(4), installed=sorted(set(facilities)))


def maintenance(r):
    facility = r.choice((1, 8, 14, 24, 27, 27, 39, 40, 41))
    tech = r.choice((-2, -1, 0, 1, 2, 3, 86, 87, 88))
    known = r.sample(range(3), r.randrange(4))
    if tech >= 0 and r.choice(BOOL):
        known.append(tech)
    grants = [dict(kind=r.choice((2, 3, 12)), facility=r.choice((facility, r.randint(1, 41))))
              for _ in range(r.choice((0, 1, 2, 7, 8)))]
    return dict(faction=r.randint(1, 7), facility=facility, nominal_fee=r.choice((0, 1, 2, 7, 8, 31, 32)),
                prerequisite=tech, bonuses=grants, difficulty=r.randrange(6), known_techs=sorted(set(known)))


def prototypes(r):
    design = dict(flags=r.choice((1, 5)), plan=r.choice((0, 2, 8, 14)), triad=r.randrange(3),
                  speed=r.choice((2, 3, 4)), mode=r.choice((0, 1, 2, 3, 9)), offense=r.choice((-1, 1, 2, 3, 4)),
                  armor=r.randrange(5))
    alternatives = []
    for slot in r.sample(range(64), r.randint(1, 3)):
        alternatives.append(dict(design, slot=slot, flags=r.choice((0, 1, 5, 7)), speed=design["speed"] + r.randint(-1, 1),
                                 offense=r.choice((design["offense"], 0, 3)), armor=r.randrange(5)))
    return dict(faction=r.randint(1, 7), design_slot=r.randrange(64), design=design, alternatives=alternatives,
                armor_defenses=r.sample((-1, 0, 1, 2, 3, 4, 5), 5))


def specialists(r):
    minimum = r.randint(2, 15)
    score = [r.randint(0, 4) for _ in range(3)]
    rows = []
    for _ in range(7):
        row = score.copy()
        row[r.randrange(3)] += r.choice((-1, 0, 1))
        rows.append([r.choice((-2, -1, 0, 1, 2, 3, 4, 5, 6)), *row])
    return dict(faction=r.randint(1, 7), population=minimum + r.choice((-1, 0, 1)),
                minimum_size=minimum, known_mask=r.randrange(128), specialists=rows)


def workers(r):
    pop = r.choice((1, 2, 4, 5, 6, 11, 12, 16))
    return dict(faction=r.randint(1, 7), population=pop, mode=r.choice(governor.MODES),
                tiles=r.choices(tuple(TERRAIN), k=4), background=r.choice(("arid", "moist", "shelf")),
                food_per_citizen=r.randint(1, 4), support=r.choice((0, 1, 5, 6, 12)),
                satellites=r.choices((0, 1, 2, 5, 6, 11, 12), k=3), project=r.choice(BOOL),
                doctors=r.randint(0, min(3, pop)))


def attack(r):
    # Compare one or two regional near-ties with independently directed relations.
    regions = []
    for rid in r.sample((1, 2, 59, 61, 62, 63, 64, 65, 126), r.randint(1, 2)):
        force = r.choice((1, 4, 7, 8, 9, 15, 16, 31))
        regions.append(region(rid, actor_force=force, target_force=force + r.choice((-1, 0, 1)),
                              third_force=r.choice((0, 1, 8, 16)), actor_bases=r.randrange(4), target_bases=r.randrange(4),
                              actor_combat=r.randrange(8), target_combat=r.randrange(8)))
    return dict(slots=r.sample(range(1, 8), 3), human=r.choice(("none", "target", "third")),
                leader=r.choice(("none", "target", "third")), support=r.choice(BOOL), team_up=r.choice(BOOL),
                agenda=r.choice(BOOL), intense_rivalry=r.choice(BOOL), turn=r.choice((99, 100, 101, 224, 225, 274, 275)),
                profiles={"actor": dict(fight=r.randint(-1, 1), base_count=r.choice((1, 2, 3, 4)), morale_pending=r.randint(-4, 4)),
                          "target": dict(morale_pending=r.randint(-4, 4), blemishes=r.choice((0, 2, 3, 5, 6)))},
                links={pair: r.choice((0, 1, 2, 8, 16, 32)) for pair in diplomacy.LINKS},
                headquarters={side: r.choice(regions)["region"] for side in ("actor", "target") if r.choice(BOOL)},
                regions=regions)


def site(r):
    x, y = r.choice(((0, 0), (23, 15), (22, 8), (1, 7), (0, 8), (13, 7)))
    return dict(x=x, y=y, terrain=r.choice(tuple(TERRAIN)), ring=r.choice(tuple(TERRAIN)),
                background=r.choice(tuple(TERRAIN)), bases=r.choice(tuple(colony.BASE_OFFSETS)), seed=r.randrange(65536),
                turn=r.choice((1, 149, 150, 151, 199, 300)), wrapped=r.choice(BOOL), water_mode=r.choice(BOOL),
                bonus=r.choice(tuple(colony.BONUS)), ring_bonus=r.choice(tuple(colony.BONUS)))


def former(r):
    return dict(faction=r.randint(1, 7), turn=r.choice((48, 49, 50, 51, 52)), terrain=r.choice(tuple(TERRAIN)),
                known_mask=r.randrange(256), base_flags=r.randrange(8), surplus=r.choice((-2, -1, 0, 1, 2, 3)),
                base_context=r.choice(BOOL), fungus_food=r.randrange(7), land_option=r.choice(BOOL),
                bonus=r.choice(tuple(colony.BONUS)), nearby_sea=r.choices(("tidal", "platform", "shelf"), k=r.randrange(5)))


def fleet(r):
    return dict(faction=r.randint(1, 7), credits=r.choice((0, 1, 79, 80, 81, 151, 152, 153, 399, 400, 401, 2001)),
                human_credits=r.choice((0, 99, 100, 101, 1000)), human_rank=r.randrange(8),
                difficulty=r.randrange(6), count=r.randrange(5), rows=r.choice((0, 1, 2, 4, 8, 15)),
                power=r.randrange(2), tech=r.randrange(2), morale=r.randrange(7),
                **{name: r.choice(BOOL) for name in upgrade.SWITCHES})


def build():
    builder = Builder(TOPIC, 0xA15702)
    for algorithm, sample in (
        (social.ALGORITHM, policy), (production.BUILD, unit), (production.CLAIM, claims),
        (production.MAKING, retool), (production.MAINT, maintenance), (production.WANTS, prototypes),
        (governor.SPECIALIST, specialists), (governor.WORKERS, workers), (diplomacy.ALGORITHM, attack),
        (colony.SITE, site), (colony.FORMER, former), (upgrade.ALGORITHM, fleet),
    ):
        target = len(builder.cases) + 136
        for _ in range(136 * 30):
            builder.add(algorithm, sample(builder.rng))
            if len(builder.cases) == target:
                break
        else:
            raise ValueError(f"exhausted held-out inputs for {algorithm}")
    return builder.suite()


if __name__ == "__main__":
    write_suite(TOPIC, build())
