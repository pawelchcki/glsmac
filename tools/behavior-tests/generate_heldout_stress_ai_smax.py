"""Generate unseen AI and SMAX fixture combinations without reading any observations."""

from ai_mapgen import design_original as design, map_original as terrain
from ai_mapgen import score_original as score, tech_original as tech, zoc_original as zoc
from heldout_stress.common import Builder, write_suite
from smax_expansion import alien_original as alien, factions_original as faction
from smax_expansion import native_original as native, nexus_original as nexus, projects_original as projects

TOPIC = "ai-smax"
SEED = 0xA15A4A58
PER_OPERATION = 72
MAX_WORD = 0xFFFFFFFF
SLOTS = range(1, 8)


def edge(r, low, high):
    """Mix both endpoints, near endpoints and uniform interior draws."""
    return r.choice((low, low + 1, high - 1, high, r.randint(low, high), r.randint(low, high)))


def flag(r):
    return bool(r.getrandbits(1))


def mask(r):
    return 2 * r.randrange(128)


def positions(width, height):
    return [(x, y) for y in range(height) for x in range(y % 2, width, 2)]


def design_input(r, kind):
    rows = []
    size = {design.WEAPON: 26, design.ARMOR: 14, design.CHASSIS: 9, design.REACTOR: 4}[kind]
    for slot in sorted(r.sample(range(size), r.randint(1, size))):
        row = dict(slot=slot, tech=r.choice((-2, -1, 0, 88, r.randrange(89))))
        if kind == design.WEAPON:
            row.update(mode=r.choice((0, 1, 2, 255)), offense=edge(r, -128, 127), cost=edge(r, 0, 255))
        elif kind == design.ARMOR:
            row.update(defense=edge(r, -128, 127), cost=edge(r, 0, 255))
        elif kind == design.CHASSIS:
            row.update(triad=r.randrange(3), missile=flag(r), range=edge(r, 0, 255), speed=edge(r, 0, 255))
        rows.append(row)
    known = sorted({row["tech"] for row in rows if row["tech"] >= 0 and flag(r)})
    data = dict(faction=r.choice(SLOTS), components=rows, known_techs=known)
    if kind == design.WEAPON:
        data.update(budget=edge(r, -16, 255), restrict_modes=flag(r))
    elif kind == design.ARMOR:
        data.update(budget=edge(r, 0, 255), expansion=flag(r))
    elif kind == design.CHASSIS:
        data.update(triad=r.randint(-1, 2), speed_request=edge(r, -2, 255))
    return data


def map_input(r, kind):
    x, y = r.choice(positions(64, 32))
    data = dict(x=x, y=y)
    if kind == terrain.ELEVATION:
        data.update(climate=edge(r, 0, 255), contour=edge(r, 0, 255), sea_level=edge(r, -64, 64))
    elif kind == terrain.EDIT:
        data.update(climate=r.randrange(256), rocky_flags=r.randrange(256), region=r.randrange(256),
                    landmarks=edge(r, 0, MAX_WORD), draw_state=edge(r, 0, MAX_WORD),
                    rain_to=r.randrange(4), rock_to=r.randrange(4), region_to=edge(r, 0, 255))
    else:
        data.update(altitude=r.randrange(8), map_seed=edge(r, 0, 65535),
                    items=edge(r, 0, MAX_WORD), no_scattering=flag(r))
    return data


def tech_input(r, mode):
    data = dict(mode=mode, faction=r.choice(SLOTS), blind=flag(r),
                priorities=[r.randrange(2) for _ in range(4)])
    if mode == "value":
        data.update(human=flag(r), tech=r.choice((0, 10, 32, 63, 88, r.randrange(89))),
                    weights=[r.randrange(9) for _ in range(4)], regional_bases=edge(r, 0, 8),
                    owners=mask(r), vendettas=mask(r), tech_flags=r.randrange(2),
                    turn=r.choice((1, 249, 250, 251, 400)), psi_rule=edge(r, -25, 25),
                    population_rule=edge(r, -3, 3))
    else:
        computer = mode == "select-computer"
        ids = sorted(r.sample((0, 10, 79, 87) if computer else range(89), r.randint(1, 4)))
        choices = [dict(id=i, weights=[0] * 4 if computer else [r.randrange(9) for _ in range(4)],
                        owned=flag(r)) for i in ids]
        if computer:
            data["priorities"] = [0] * 4
        data.update(seed=edge(r, 0, MAX_WORD), choices=choices, expansion=flag(r),
                    former_tech=-1 if computer else r.choice([-1, *ids]))
    return data


def score_input(r, operation):
    if operation == "rankings":
        objective = flag(r)
        alive = 2 * r.randint(1, 127) if objective else 6
        return dict(operation=operation, alive=alive, human=mask(r) & alive, tech_owners=mask(r),
                    population=[edge(r, 0, 4096) for _ in SLOTS], unit_counts=[edge(r, 0, 255) for _ in SLOTS],
                    objective_only=objective, sort=flag(r), turn=r.choice((0, 999, 1000)),
                    offense=r.choice((-1, 0, 1, 8, 99)))
    data = {field: edge(r, low, high) for field, (low, high) in score.INTEGER_FIELDS.items()}
    data.update({field: flag(r) for field in score.SWITCHES})
    return dict(data, operation=operation, player_flags=r.choice(score.PLAYER_FLAGS),
                relations=r.choice(tuple(score.RELATIONS)), objective=r.choice(tuple(score.OBJECTIVES)),
                ascent=r.choice(("home", "rival", "none")))


def zoc_input(r, _):
    at = r.choice(positions(12, 8))
    # Include immediate neighbors across the longitude seam in the occupied ring.
    ring = [((at[0] + dx) % 12, at[1] + dy) for dx, dy in
            ((-2, 0), (-1, 1), (0, 2), (1, 1), (2, 0), (1, -1), (0, -2), (-1, -1))
            if 0 <= at[1] + dy < 8]
    occupants = []
    for pos in sorted(r.sample(ring, r.randint(1, len(ring)))):
        base = flag(r)
        stack = [dict(invisible=flag(r), visible_to=edge(r, 0, 255))
                 for _ in range(r.randint(0 if base else 1, 3))]
        occupants.append(dict(at=list(pos), owner=r.randrange(8), base=base, stack=stack,
                              altitude=r.choice((0, 2, 3, 7))))
    return dict(at=list(at), altitude=r.choice((0, 2, 3, 7)), observer=r.choice(SLOTS),
                flat=flag(r), multiplayer=flag(r), base_owner=r.choice((None, None, 0, r.choice(SLOTS))),
                relations=[r.choice(tuple(zoc.RELATIONS)) for _ in range(8)], occupants=occupants)


def alien_input(r, operation):
    data = dict(operation=operation, alien_mask=mask(r))
    if operation == "generators":
        minimum = r.choice((1, 2, 10, 126, 127, 128, 999))
        pops = (1, 127, *[p for p in (minimum-1, minimum, minimum+1) if 1 <= p <= 127])
        data.update(minimum_population=minimum,
                    bases=[[r.choice(SLOTS), r.choice(pops), r.randrange(8)] for _ in range(r.randint(1, 24))])
    else:
        living = 2 * r.randint(1, 127)
        data.update(living_mask=living, current_player=r.choice([s for s in SLOTS if living & (1 << s)]),
                    human_mask=living & mask(r), guild_owner=r.randrange(8),
                    commlink_masks=[mask(r) & ~(1 << s) for s in SLOTS],
                    alternate_contact_masks=[mask(r) & ~(1 << s) for s in SLOTS],
                    sunspot_turns=r.choice((0, 0, 1, 99)), disable_council=r.randrange(8) == 0,
                    editor=r.randrange(8) == 0, omniscient=flag(r), pbem=flag(r),
                    session_pending=flag(r), multiplayer=flag(r))
    return data


def faction_input(r, op):
    if op == "psych":
        return dict(operation=op, faction=r.choice(SLOTS), nodrone=r.randrange(5), wormpolice=flag(r),
                    brood_pit=flag(r), population=edge(r, 1, 32), difficulty=r.randrange(6),
                    police=edge(r, -5, 5), psych=edge(r, 0, 32),
                    garrison=r.choices(tuple(faction.POLICE_UNITS), k=r.randrange(9)))
    if op == "ability":
        slots = r.sample(range(29), r.randint(1, 8))
        return dict(operation=op, design=edge(r, 0, 511), weapon=r.choice((20, 21, 22, 25, 0)),
                    alien=flag(r), nethack_owner=r.randint(-1, 7), installed=sorted(r.sample(slots, r.randrange(len(slots)+1))),
                    query=sorted(r.sample(slots, r.randint(1, len(slots)))),
                    free_rules=[dict(slot=s, gate=r.choice(faction.GATES)) if flag(r) else None for s in slots])
    a, b = r.sample(SLOTS, 2)
    if op == "tech_share":
        return dict(operation=op, source=a, recipient=b, tech=edge(r, 0, 87), threshold=r.randint(0, 7),
                    owners=mask(r) | (1 << a), pacts=mask(r), infiltrated=mask(r), aliens=mask(r),
                    guild_owner=r.choice((-1, a, b)), governor=r.choice((-1, a, b)),
                    techshare=flag(r), expansion=flag(r))
    return dict(operation=op, captor=a, victim=b, population=edge(r, 1, 64),
                tech_ranking=edge(r, 0, 180), research=edge(r, 0, 100000), techsteal=flag(r),
                spoils=flag(r), victim_techs=r.randrange(16), captor_techs=r.randrange(16))


def native_input(r, query):
    data = dict(query=query)
    if query == "artillery":
        data.update(prototype=r.randrange(64), triad=r.randrange(3), weapon_rating=edge(r, -128, 127),
                    armor_rating=edge(r, -128, 127), ability_bits=r.choice((0, 32768, MAX_WORD, r.getrandbits(32))))
    else:
        data.update(turn=edge(r, 0, 1000), opponent=r.randrange(8), major_atrocities=edge(r, 0, 100),
                    tectonic_detonations=edge(r, 0, 100), vehicle_flags=edge(r, 0, 65535),
                    vehicle_state=edge(r, 0, MAX_WORD))
        if query == "tower":
            x, y = r.choice(positions(8, 8))
            data.update(x=x, y=y, fungus_tiles=edge(r, 0, MAX_WORD), upper_tiles=edge(r, 0, MAX_WORD),
                        flat=flag(r), lower_altitude=r.randrange(8), upper_altitude=r.randrange(8))
        else:
            data["prototype"] = r.choice((0, 8, 9, 10, 14, 15, 16, 17, 18, 63))
    return data


def nexus_input(r, _):
    tiles = []
    for x, y in sorted(r.sample(positions(6, 3), r.randint(1, 9))):
        tiles.append(dict(x=x, y=y, owner=r.randint(-1, 7), landmark=r.choice(("nexus", "nexus_and_fossil", "fossil")),
                          disabled=r.randrange(4) == 0, code=r.choice((0, 0, 1, 127)),
                          visibility=edge(r, 0, 255)))
    return dict(tiles=tiles, alien_mask=mask(r), innate_planet=[edge(r, -4, 4) for _ in SLOTS],
                innate_research=[edge(r, -4, 4) for _ in SLOTS])


def project_input(r, _):
    psych = edge(r, 0, 10)
    return dict(owner=r.choice(SLOTS), intake=edge(r, 0, 12000), psych=psych, labs=r.randint(0, 10-psych),
                mineral_surplus=edge(r, -32, 255), current_stockpile=flag(r), previous_stockpile=flag(r),
                projects={name: r.choice(tuple(projects.PROJECT_SITES)) for name in projects.PROJECTS},
                facilities=[name for name in sorted(projects.FACILITIES) if flag(r)])


def generate():
    builder = Builder(TOPIC, SEED)
    groups = [(kind, design_input, kind) for kind in (design.WEAPON, design.ARMOR, design.CHASSIS, design.REACTOR)]
    groups += [(kind, map_input, kind) for kind in (terrain.ELEVATION, terrain.EDIT, terrain.BONUS)]
    for algorithm, factory, operations in (
            (tech.ALGORITHM, tech_input, ("value", "select", "select-computer")),
            (score.ALGORITHM, score_input, ("score", "rankings")),
            (zoc.ALGORITHM, zoc_input, (None,)),
            (alien.ALGORITHM, alien_input, ("generators", "convene")),
            (faction.ALGORITHM, faction_input, ("ability", "psych", "tech_share", "tech_conquest")),
            (native.ALGORITHM, native_input, ("lifecycle", "tower", "artillery")),
            (nexus.ALGORITHM, nexus_input, (None,)),
            (projects.ALGORITHM, project_input, (None,))):
        groups.extend((algorithm, factory, op) for op in operations)
    for algorithm, factory, operation in groups:
        start = len(builder.cases)
        for _ in range(PER_OPERATION * 30):
            builder.add(algorithm, factory(builder.rng, operation))
            if len(builder.cases) - start == PER_OPERATION:
                break
        else:
            raise ValueError(f"unable to fill {algorithm} {operation}")
    return builder.suite()


if __name__ == "__main__":
    write_suite(TOPIC, generate())
