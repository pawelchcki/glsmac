"""Generate held-out SMAX economy fixtures using only synthetic inputs."""

from economy import economy_ecology_original as ecology
from economy import economy_energy_original as energy
from economy import economy_garrison_original as garrison
from economy import economy_hurry_original as hurry
from economy import economy_social_original as social
from heldout_stress.common import Builder, write_suite
from heldout_stress.sampling import edge, fill, subset


def hurry_input(rng, index):
    # Separate near-completion fixtures from INDUSTRY and world-size variation.
    # Eight rows, world size 2 and neutral INDUSTRY have a verified target of 80.
    if index % 4 == 0:
        rows, size, industry = 8, 2, 0
        stock = rng.choice((39, 40, 41, 78, 79, 80))
        payment = None
    else:
        rows = edge(rng, 1, 32)
        size = rng.randrange(5)
        industry = edge(rng, -8, 8)
        stock = 0
        payment = rng.choice((None, 0, 1, "full")) if rows >= 5 else None
    credits = 1000000 if payment == "full" else edge(rng, 0, 1000000)
    return dict(item=rng.choice(hurry.ITEMS), faction_id=rng.randint(1, 7),
                difficulty=rng.randrange(6), map_size_level=size, industry=industry,
                cost_rows=rows, minerals=stock, early_threshold=edge(rng, 0, 40),
                faction_hurry_percent=edge(rng, 10, 300), voice_built=bool(rng.randrange(2)),
                credits=credits, payment=payment)


def social_input(rng, index):
    current = [rng.randrange(4) for _ in range(4)]
    proposed = current.copy()
    for slot in rng.sample(range(4), index % 5):
        proposed[slot] = (current[slot] + rng.randint(1, 3)) % 4
    return dict(faction=social.ROSTERS[index % 2][(index // 2) % 7],
                current=current, proposed=proposed, human=bool(rng.randrange(2)),
                difficulty=rng.randrange(6))


def energy_input(rng, index):
    width = edge(rng, 8, 128) * 2
    parity = rng.randrange(2)
    base = [rng.randrange(0, width, 2) + parity, rng.randrange(0, 128, 2) + parity]
    if index % 3 == 0:
        hq = None
    elif index % 3 == 1:
        hq = base.copy()
    else:
        hq = [(base[0] - 2) % width, 126 + parity - (base[1] - parity)]
    psych = edge(rng, 0, 10)
    return dict(width=width, base_xy=base, hq_xy=hq, flat=bool(rng.randrange(2)),
                faction_id=index % 7 + 1, efficiency=edge(rng, -6, 8),
                intake=edge(rng, 0, 12000), convoy_in=edge(rng, 0, 128),
                convoy_out=edge(rng, 0, 128), psych_tenths=psych,
                labs_tenths=edge(rng, 0, 10 - psych), facilities=subset(rng, energy.FACILITIES))


def ecology_input(rng, index):
    data = {field: edge(rng, *limits) for field, limits in ecology.LIMITS.items()}
    data["transcendent_techs"] = edge(rng, 0, min(89, data["tech_ranking"]))
    data["facilities"] = subset(rng, ecology.FACILITIES)
    # Different worked squares carry independent and sometimes stacked improvements.
    slots = sorted(rng.sample(range(21), (0, 1, 2, 5, 11, 21)[index % 6]))
    data["tiles"] = [dict(slot=slot, items=subset(rng, ecology.ITEMS), worked=bool(rng.randrange(2)))
                     for slot in slots]
    return data


def garrison_input(rng, index):
    data = {field: edge(rng, *limits) for field, limits in garrison.LIMITS.items()}
    data["facilities"] = subset(rng, garrison.FACILITIES)
    data["units"] = [rng.choice(garrison.KINDS) for _ in range(index % 17)]
    return data


def generate():
    builder = Builder("economy", 0xEC011A)
    for adapter, factory in ((hurry, hurry_input), (social, social_input),
                             (energy, energy_input), (ecology, ecology_input),
                             (garrison, garrison_input)):
        fill(builder, adapter.ALGORITHM, factory)
    return builder.suite()


if __name__ == "__main__":
    write_suite("economy", generate())
