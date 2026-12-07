"""Generate new, bounded SMAX combat fixtures without reading any observations."""

from combat import combat_artillery_original as artillery
from combat import combat_interception_original as intercept
from combat import combat_morale_original as morale
from combat import combat_psi_original as psi
from combat import combat_terrain_original as terrain
from generate_combat_artillery import unit
from generate_combat_interception import stationed
from heldout_stress.common import Builder, write_suite
from heldout_stress.sampling import edge, fill, subset


def artillery_input(rng, index):
    duel = index % 2 == 0

    def fighter(low):
        return unit(rng.randint(low, 7), weapon=edge(rng, 1, 24),
                    armor=edge(rng, 1, 12), morale=edge(rng, 0, 6))

    return dict(mode="duel" if duel else "bombardment", attacker=fighter(0),
                defender=fighter(0 if duel else 3), bunker=not duel and bool(rng.randrange(2)),
                sensor="none" if duel else rng.choice(("none", "target", "near", "distant")),
                altitude_percent=edge(rng, 0, 100), land_guns_percent=edge(rng, 0, 100),
                sensor_percent=edge(rng, 0, 100))


def interception_input(rng, index):
    x = rng.randrange(0, 16, 2)
    y = rng.randrange(0, 8, 2)
    origin = [x, y]
    target = [(x + rng.choice((-8, -4, -2, 0, 2, 4, 8))) % 16, y]
    owner = 1 if origin == target or index % 8 else 2
    naval = index % 4 == 0
    site = "open_ocean" if naval else rng.choice(("base", "airbase"))

    def vehicle(pos, triad):
        reactor = edge(rng, 1, 4)
        return stationed(pos, site=site, owner=owner, triad=triad,
                         air_superiority=triad == "air" and index % 11 != 0,
                         carrier_deck=triad == "sea" and index % 3 != 0,
                         offense=edge(rng, 1, 16), reactor=reactor,
                         damage=edge(rng, 0, reactor * 10 - 1),
                         state=rng.choice((0, intercept.STATE_MASK,
                                           intercept.STATE_MASK & rng.getrandbits(26))),
                         order=rng.randrange(3))

    units = [vehicle(origin, "air")]
    if naval:
        units.append(vehicle(origin, "sea"))
    elif index % 3:
        pos = origin if index % 2 else [(x + 2) % 16, y]
        if owner == 2 and pos == target:
            pos = origin
        units.append(vehicle(pos, rng.choice(("air", "land"))))
    if index % 5 == 0:
        units.reverse()
    return dict(flat=bool(rng.randrange(2)), target=target, units=units)


def morale_input(rng, index):
    projects = {p: rng.choice(("own", "rival")) for p in subset(rng, morale.PROJECT_SLOTS)}
    return dict(base_slot=index % 3, faction_id=rng.randint(1, 7),
                pending_morale=edge(rng, -4, 4), faction_psi=edge(rng, -50, 50),
                facilities=subset(rng, morale.FACILITIES), projects=projects)


def psi_input(rng, index):
    faction = 1 + index % 7
    owners = (None, faction, faction % 7 + 1)
    return dict(faction=faction, faction_psi_percent=edge(rng, -100, 100),
                enemy_best_weapon=edge(rng, 0, 99), enemy_best_armor=edge(rng, 0, 99),
                land_psi_offense=edge(rng, 1, 8), land_psi_defense=edge(rng, 1, 8),
                dream_twister_owner=rng.choice(owners), neural_amplifier_owner=rng.choice(owners))


def terrain_input(rng, index):
    altitude = index % 8
    ocean = altitude < 3
    if ocean:
        surface = "fungus" if altitude == 2 and rng.randrange(2) else "clear"
    else:
        surface = rng.choice(tuple(terrain.SURFACES))
    return dict(altitude=altitude, rockiness=0 if ocean else rng.randrange(3), surface=surface,
                feature=rng.choice(("none", "base") if ocean else tuple(terrain.FEATURES)),
                attacker=rng.choice((*terrain.PROFILES, "none", "wild_worms")),
                defender="foil" if ocean else rng.choice(("infantry", "mind_worms", "custom_psi")),
                pholus_owner=rng.choice((-1, 1, 2, 7)))


def generate():
    builder = Builder("combat", 0xC0BA701)
    for adapter, factory in ((artillery, artillery_input), (intercept, interception_input),
                             (morale, morale_input), (psi, psi_input), (terrain, terrain_input)):
        fill(builder, adapter.ALGORITHM, factory)
    return builder.suite()


if __name__ == "__main__":
    write_suite("combat", generate())
