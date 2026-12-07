"""Generate held-out tactical combat fixtures from bounded, synthetic battle states."""

from combat_tactical import crater
from combat_tactical import defender_original as defender
from combat_tactical import planetary_original as planetary
from combat_tactical import promotion_original as promotion
from combat_tactical import resolution_original as resolution
from combat_tactical import strength_original as strength
from generate_combat_tactical_defender import unit as stack_unit
from generate_combat_tactical_resolution import unit as battle_unit
from generate_combat_tactical_strength import unit as strength_unit
from heldout_stress.sampling import edge, fill, subset
from heldout_stress_v2.common import Builder, write_suite


TOPIC = "combat-tactical"


def strength_input(rng, index):
    psi = index % 2 == 0
    population = rng.choice((0, 1, 2, 12))
    attacker = strength_unit(
        rng.choice(("infantry", "rover", "jet")), morale=edge(rng, 0, 6),
        social_morale=edge(rng, -4, 4), weapon=rng.choice(("psi", "resonance_laser")) if psi else "conventional",
        abilities=subset(rng, ("empath", "soporific_gas") if psi else ("blink", "sam")),
        planet=edge(rng, -4, 4) if psi else 0, altitude=rng.randint(3, 7))
    target = strength_unit(
        rng.choice(("infantry", "rover", "jet")), morale=edge(rng, 0, 6),
        armor="psi" if psi else "conventional", social_morale=edge(rng, -4, 4),
        abilities=subset(rng, ("trance", "dissociative_wave") if psi else ("jammer", "aaa")),
        altitude=rng.randint(3, 7))
    return dict(attacker=attacker, defender=target, mode="direct", terrain=rng.choice(tuple(strength.SURFACES)),
                bunker=not population and index % 3 == 0, sensor=bool(rng.randrange(2)),
                base_population=population, facilities=subset(rng, ("creche", "tachyon", "perimeter")) if population else [],
                project=rng.choice(("none", "dream_twister", "neural_amplifier")) if population and psi else "none",
                fanatic=bool(rng.randrange(2)), elevation_rule=rng.choice((0, 15, 25)),
                turn=100, difficulty=3, wild="none")


def defender_input(rng, index):
    # Alternate contests separated by at most one hit point with heterogeneous triad stacks.
    if index % 2:
        profile = rng.choice(("garrison", "fusion", "trance"))
        damage = rng.randrange(10 * defender.PROFILES[profile].reactor - 1)
        morale = edge(rng, 0, 6)
        stack = [stack_unit(profile, morale, damage), stack_unit(profile, morale, damage + rng.randrange(2))]
        site = rng.choice(("land", "land_base", "bunker"))
    else:
        site, profiles = rng.choice((("ocean", ("carrier", "fighter", "garrison")),
                                     ("sea_base", ("foil", "artillery", "jet")),
                                     ("land_base", ("psi_armor", "fusion", "fighter")),
                                     ("airbase", ("jet", "aaa", "trance"))))
        stack = [stack_unit(p, edge(rng, 0, 6), edge(rng, 0, 10 * defender.PROFILES[p].reactor - 1),
                            bool(rng.randrange(2))) for p in profiles]
    order = list(range(1, len(stack) + 1))
    rng.shuffle(order)
    return dict(attacker=stack_unit(rng.choice(("line", "rover", "psi", "jet", "artillery")),
                                    morale=edge(rng, 0, 6)), stack=stack, chain=order,
                start=rng.choice(order), site=site, prefer_artillery=bool(rng.randrange(2)))


def promotion_input(rng, index):
    common = dict(morale=edge(rng, 0, 6), social=edge(rng, -4, 4), faction_morale=edge(rng, -3, 3),
                  home=rng.choice(promotion.HOME_PROFILES), weapon=rng.choice(("conventional", "psi")),
                  seed=rng.getrandbits(32))
    if index % 4 == 0:
        return dict(common, action="promote", plan=rng.choice(("combat", "colony")), missile=False,
                    armor=rng.choice((1, 2, 3, 8)), command_nexus=rng.choice(promotion.PROJECTS),
                    citizens_defense=rng.choice(promotion.PROJECTS))
    if index % 4 == 1:
        return dict(common, action="monolith", already_upgraded=bool(rng.randrange(2)),
                    visited=bool(rng.randrange(2)), damage=edge(rng, 0, 9), turn=rng.choice((98, 99, 100, 101)))
    if index % 4 == 2:
        reactor = rng.randint(1, 4)
        return dict(action="retreat", attacker="infantry", defender=rng.choice(("speeder", "hovertank")),
                    reactor=reactor, damage=reactor * 5 + rng.choice((-2, -1, 0, 1, 2)),
                    hold=False, state_40=False, jammer=bool(rng.randrange(2)), wave=bool(rng.randrange(2)),
                    terrain=rng.choice(("open", "bunker")), stack_size=rng.choice((1, 1, 2)),
                    weapon="conventional", combat_type=0)
    return dict(action="withdrawal", obstacle=rng.choice(("water", "supply_pod", "fungus")),
                blocked=rng.randrange(8), defender=rng.choice(("speeder", "hovertank")),
                damage=edge(rng, 0, 9), offense_strength=rng.choice((2, 3, 11, 12, 13)),
                defense_strength=rng.choice((1, 2, 3, 11, 12)), seed=common["seed"])


def resolution_input(rng, index):
    if index % 4 == 0:
        def unit(triad):
            reactor = rng.randint(1, 4)
            return battle_unit(triad, reactor=reactor, damage=edge(rng, 0, reactor * 10 - 1))

        return dict(stage="round", attacker=unit("air"), defender=unit(rng.choice(("air", "land"))),
                    offense=edge(rng, 1, 64), defense=edge(rng, 1, 64),
                    psi_source=rng.choice(("none", "weapon", "armor")), seed=rng.getrandbits(32))
    if index % 4 == 1:
        reactor = rng.randint(1, 4)
        cap = rng.choice((1, 24, 25, 26, 49, 50, 51, 74, 75, 76, 99))
        damage = min(10 * reactor - 1, max(0, cap * reactor // 10 + rng.choice((-1, 0, 1))))
        return dict(stage="bombard", defender=battle_unit(rng.choice(resolution.TRIADS), reactor=reactor,
                                                          damage=damage),
                    site=rng.choice(("clear", "bunker", "base")), caps=[cap] * 3,
                    offense=rng.choice((3, 8, 31, 32)), defense=rng.choice((2, 3, 7)), seed=rng.getrandbits(32))
    if index % 4 == 2:
        gate = rng.choice(("origin", "destination"))
        return dict(stage="amphibious", gate=gate, origin_altitude=rng.choice((1, 2)) if gate == "origin" else 4,
                    target_altitude=rng.choice((1, 2)) if gate == "destination" else 4,
                    plan=rng.choice(("combat", "probe")), feedback=rng.choice(("local", "remote", "quiet")),
                    source_base=bool(rng.randrange(2)), target_base=bool(rng.randrange(2)), pods=bool(rng.randrange(2)))
    return dict(stage="base", population=rng.choice((2, 3, 4, 6, 9, 15, 31)), gas=bool(rng.randrange(2)),
                objective=bool(rng.randrange(2)), protection=rng.choice(("none", "perimeter", "tachyon", "citizens")),
                occupied=bool(rng.randrange(2)), launch_water=bool(rng.randrange(2)), difficulty=rng.randrange(6))


def interception_input(rng, index):
    pods = index % 9
    return dict(stage="interception", pods=pods, used=rng.choice((0, max(0, pods-1), pods)),
                flechette=rng.choice(tuple(planetary.FACILITIES)), owner=rng.choice((1, 2, 2, 3)),
                seed=rng.getrandbits(32), center=list(rng.choice(planetary.CENTERS)), wrap=bool(rng.randrange(2)))


def blast_input(rng, index):
    return dict(stage="blast", reactor=rng.randint(1, 4), plan="buster", occupant=rng.choice(("base", "vehicle")),
                owner=rng.randint(1, 3), offset=list(rng.choice(planetary.OFFSETS)),
                center=list(rng.choice(planetary.CENTERS)), wrap=bool(index % 2))


def crater_input(rng, index):
    level = rng.choice((1, 2, 3, 4, 5))
    return dict(stage="crater", level=level, surrounding=level + rng.choice((-1, 0, 1)),
                steps=rng.randint(1, 4), center=list(rng.choice(crater.CENTERS)),
                wrap=bool(index % 2), seed=rng.getrandbits(32))


def atrocity_input(rng, index):
    base_owner, unit_owner = rng.choice(((2, 3), (3, 2), (-1, 2), (3, -1)))
    return dict(stage="atrocity", base_owner=base_owner, unit_owner=unit_owner,
                prior_major=rng.choice((2, 3, 4, 5, 6, 8)), repealed=bool(index % 2), difficulty=rng.randrange(6))


def build():
    builder = Builder(TOPIC, 0xC0BA702)
    for adapter, factory in ((strength, strength_input), (defender, defender_input),
                             (promotion, promotion_input), (resolution, resolution_input)):
        fill(builder, adapter.ALGORITHM, factory, count=320)
    for factory, count in ((interception_input, 120), (blast_input, 60), (crater_input, 80), (atrocity_input, 60)):
        fill(builder, planetary.ALGORITHM, factory, count=count)
    return builder.suite()


if __name__ == "__main__":
    write_suite(TOPIC, build())
