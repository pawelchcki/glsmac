"""Generate unseen combinations within the five verified world-rule contracts."""

from itertools import combinations

from heldout_stress.common import Builder, write_suite
from world_rules import world_design_costs_original as design
from world_rules import world_faction_actions_original as actions
from world_rules import world_movement_original as movement
from world_rules import world_terraform_original as terra
from world_rules import world_yields_original as yields


def flag(rng):
    return bool(rng.getrandbits(1))


def subset(rng, values):
    return sorted(item for item in values if flag(rng))


def edge(rng, low, high, *corners):
    """Mix the endpoints and their neighbors with the entire permitted interval."""
    return rng.choice((low, low + 1, high - 1, high, *corners, rng.randint(low, high)))


def tile_yield(rng, i):
    altitude = i % 8
    sea = altitude < 3
    surface = rng.choice(tuple(yields.SEA if sea else yields.LAND))
    return dict(altitude=altitude, surface=surface, rainfall=0 if sea else rng.randrange(3),
                rockiness=0 if sea else rng.randrange(3), river=not sea and flag(rng),
                bonus=rng.choice(tuple(yields.BONUSES)), facilities=rng.choice(tuple(yields.FACILITIES)),
                landmark=rng.choice(tuple(yields.LANDMARKS)), landmark_disabled=flag(rng),
                landmark_code=edge(rng, 0, 20, 5, 6, 8, 9), planet=rng.randint(-4, 4),
                economy=rng.randint(-3, 5), techs=subset(rng, yields.TECH_FLAGS),
                mirror_neighbors=rng.randrange(4) if surface in ("solar", "farm-solar") else 0,
                manifold_project=flag(rng))


def work(rng, i):
    return dict(action=i % 19, altitude=rng.randrange(8), rockiness=rng.randrange(3),
                items=subset(rng, terra.ITEM_BITS), work_done=edge(rng, 0, 255, 127, 128),
                moves_spent=rng.randrange(4), rule_turns=edge(rng, 1, 32),
                advanced_rule_turns=edge(rng, 1, 32), super_former=flag(rng),
                fungicidal=flag(rng), weather_paradigm=flag(rng), xenoempathy_dome=flag(rng))


def fee(rng, i):
    # Include near targets and the opposite cylindrical edge in one ordered search.
    points = []
    for _ in range(1 + i % 3):
        while True:
            x = edge(rng, 0, 255, 2, 3, 4, 127, 128)
            y = (edge(rng, 0, 255, 2, 3, 4, 127, 128) & ~1) | (x & 1)
            if (x, y) not in points:
                points.append((x, y))
                break
    bases = [dict(x=x, y=y, population=edge(rng, 1, 64), owner=rng.randint(1, 2)) for x, y in points]
    return dict(altitude=rng.randrange(8), flat_map=flag(rng), bases=bases, fungus=flag(rng),
                doctrine_air_known=flag(rng), discount=flag(rng), pact=flag(rng))


SLOT_SETS = [(slot,) for slot in range(29)] + list(combinations(range(29), 2))


def prototype(rng, i):
    components = dict(chassis_id=rng.randrange(9), weapon_id=rng.randrange(26), armor_id=rng.randrange(14),
                      triad=rng.randrange(3), missile=flag(rng), chassis_cost=edge(rng, 1, 32),
                      weapon_cost=edge(rng, 1, 32), armor_cost=edge(rng, 1, 32),
                      reactor=rng.randint(1, 4), offense=edge(rng, -1, 127, 98, 99, 100),
                      weapon_mode=edge(rng, 0, 14, 11))
    abilities = [dict(slot=slot, cost_code=rng.randint(-7, 8), land_surcharge=flag(rng))
                 for slot in SLOT_SETS[i]]
    return dict(components=components, abilities=abilities)


def upgrade(rng, i):
    target_id = edge(rng, 0, 511, 62, 63, 64, 65)
    source_id = (target_id + rng.randint(1, 511)) % 512
    def components(slot):
        return dict(design_id=slot, chassis_speed=edge(rng, 1, 32),
                    weapon_cost=edge(rng, 1, 32), armor_cost=edge(rng, 1, 32))
    faction = rng.randint(1, 7)
    host = faction if i % 3 == 1 else faction % 7 + 1
    return dict(faction_id=faction, source=components(source_id),
                target=dict(components(target_id), stored_rows=edge(rng, 0, 255, 127, 128),
                            prototyped=flag(rng)),
                nano_factory=dict(base_id=rng.randrange(8), owner=host) if i % 3 else None)


def step(rng, i):
    def tile():
        return dict(altitude=rng.randrange(8), rockiness=rng.randrange(3), items=subset(rng, movement.ITEMS))
    return dict(source=tile(), destination=tile(), chassis=i % 9, chassis_speed=edge(rng, 1, 8),
                step=tuple(movement.STEPS)[(i // 9) % 4], unit_slot=edge(rng, 0, 63, 8, 15, 19),
                faction=rng.randrange(8), offense=edge(rng, -1, 127), plan=edge(rng, 0, 12, 9),
                planet=rng.randint(-4, 4), xeno_owner=rng.randint(-1, 7), antigrav=flag(rng),
                toggle=flag(rng), road_rate=edge(rng, 1, 12, 3))


def odds(rng, i):
    # These three interior ratings were absent from the source odds matrix.
    return dict(probe_rating=(-3, 1, 3)[i % 3], morale=rng.randrange(7), difficulty=rng.randint(-1, 3),
                target_faction=rng.randint(1, 7), base=rng.choice(("absent", "ordinary", "covert_ops")),
                enhanced=flag(rng), hunter_seeker=flag(rng))


def mind_control(rng, i):
    return dict(population=edge(rng, 1, 127), energy=edge(rng, 0, 100000, 799, 800, 801),
                prior_control=edge(rng, 0, 127, 3, 4, 5), difficulty=rng.randrange(6),
                human_attacker=flag(rng), former_owner=flag(rng), stapled=flag(rng), pact=flag(rng),
                hq=rng.choice(tuple(actions.HQ)), state=rng.choice(("normal", "riots", "golden_age")),
                grievance=rng.choice(("none", "revenge", "atrocity")), facilities=subset(rng, actions.FACILITIES),
                garrison=rng.choice(("empty", "combat", "encrypted_combat", "encrypted_former")))


def votes(rng, i):
    count = i % 17
    return dict(faction=rng.randint(1, 7), vote_bonus=rng.randint(-1, 4), alien=flag(rng),
                expansion=flag(rng), guild_base=rng.randrange(-1, count),
                immortality_base=rng.randrange(-1, count), bases=[
                    dict(owner=rng.randint(1, 7), population=edge(rng, 1, 127)) for _ in range(count)])


def rating(rng, i):
    return dict(faction_id=rng.randint(1, 7), difficulty=rng.randrange(6), intense_rivalry=flag(rng),
                score_points=edge(rng, 0, 1000000, 32767, 32768, 65535, 65536))


def objectives(rng, i):
    faction = rng.randint(1, 7)
    def actor():
        return dict(owner=rng.choice((0, faction, faction % 7 + 1)), objective=flag(rng))
    return dict(faction_id=faction, energy_credits=edge(rng, 0, 1000000, 99, 100, 101),
                alive=flag(rng), all_bases=flag(rng), count_population=flag(rng),
                count_credits=flag(rng), vehicles=[actor() for _ in range(rng.randrange(5))],
                bases=[dict(actor(), population=edge(rng, 1, 127)) for _ in range(i % 5)])


FAMILIES = (
    (yields.ALGORITHM, 240, tile_yield), (terra.WORK, 190, work), (terra.FEE, 160, fee),
    (design.PROTOTYPE, len(SLOT_SETS), prototype), (design.UPGRADE, 180, upgrade),
    (movement.ALGORITHM, 288, step), (actions.ODDS, 128, odds), (actions.COST, 160, mind_control),
    (actions.VOTES, 136, votes), (actions.SCORE_RATING, 128, rating),
    (actions.SCENARIO_OBJECTIVES, 160, objectives),
)


def generate():
    builder = Builder("world", 0x574F524C44)
    for algorithm, quota, make_input in FAMILIES:
        for index in range(quota):
            for _ in range(500):
                if builder.add(algorithm, make_input(builder.rng, index)):
                    break
            else:
                raise ValueError(f"exhausted held-out inputs for {algorithm}, stratum {index}")
    return builder.suite()


if __name__ == "__main__":
    write_suite("world", generate())
