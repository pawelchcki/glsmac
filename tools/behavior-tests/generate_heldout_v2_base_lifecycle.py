"""Generate blind mixed resource, trade, capture and population transitions."""

from base_lifecycle import capture_original as capture, commerce_original as commerce
from base_lifecycle import growth_original as growth, satellites_original as satellites
from base_lifecycle import specialists_original as specialists
from heldout_stress_v2.common import Builder, write_suite


TOPIC = "base-lifecycle"
BOOL = (False, True)


def orbital(r):
    pop = r.choice((2, 4, 8, 15, 17, 31, 32, 63, 64, 126, 127))
    edges = (0, 1, pop - 1, pop, pop + 1, 2 * pop - 1, 2 * pop, 2 * pop + 1, 1024)
    return dict(owner=r.randint(1, 7), base_slot=r.randrange(8), population=pop,
                aerospace_complex=r.choice(BOOL), space_elevator=r.choice(satellites.HOSTS),
                cloudbase_academy=r.choice(satellites.HOSTS),
                satellites={name: r.choice(edges) for name in satellites.RESOURCES})


def assignments(r):
    threshold = r.randint(1, 16)
    pop = r.choice((max(1, threshold - 1), threshold, threshold + 1, 16, 17, 32, 64))
    count = r.choice((1, pop, max(1, pop - 1), min(pop, 16)))
    return dict(population=pop, minimum_size=threshold, difficulty=r.randrange(6),
                social_talent=r.randint(-3, 3), edited_slot=r.choice((None, 0, count - 1)),
                jobs=[r.choice(specialists.NAMES) for _ in range(min(count, 16))],
                overflow=max(count - 16, 0), known_techs=[t for t in specialists.TECHS if r.choice(BOOL)])


def ranked_trade(r):
    slots = r.sample(range(1, 8), r.randint(2, 5))
    # Repeated intakes produce rank ties. Each faction has a different roster length.
    bases = [[slot, r.choice((7, 8, 8, 9, 63, 64, 65))] for slot in slots
             for _ in range(r.randint(1, 3))]
    r.shuffle(bases)
    current = r.randrange(len(bases))
    count = r.randrange(9)
    factions = [dict(slot=s, rule_commerce=r.randrange(5), pending_economy=r.randint(-4, 8),
                     owned_commerce_techs=r.randint(0, count), alien=r.randrange(8) == 0,
                     sanction_turns=r.choice((0, 0, 0, 1))) for s in slots]
    statuses = ("treaty", "pact", "pact", "truce", "pact_bit_only")
    relations = [dict(peer=s, forward=r.choice(statuses), reverse=r.choice(statuses),
                      atrocity_victim=r.randrange(4) == 0) for s in slots if s != bases[current][0]]
    return dict(bases=bases, current_base=current, factions=factions, relations=relations,
                governor=r.choice([-1, *slots]), trade_passes=r.randrange(3), trade_repeals=r.randrange(3),
                commerce_tech_count=count, convoy_energy=r.choice((0, 1, 31, 32, 33, 64)),
                empath_guild_base=r.randrange(-1, len(bases)), planetary_energy_grid_base=r.randrange(-1, len(bases)))


def conquest(r):
    award = r.choice(BOOL)
    return dict(population=r.choice((1, 2, 5, 9, 31)), other_base_pops=r.sample((1, 2, 5, 31, 63), r.randrange(3)),
                defender_credits=r.choice((-1, 0, 7, 997, 998, 999, 1000, 1001, 4095)),
                captor_credits=r.choice((0, 1, 99)), market_deadline=r.choice((49, 50, 51)),
                market_reserve=r.choice((0, 1, 17, 63)), rng_seed=r.getrandbits(32),
                facilities=sorted(r.sample(range(1, 42), r.randint(1, 12))),
                probe=r.choice(BOOL), recapture=r.choice(BOOL), protected_home=r.choice(BOOL),
                visible=r.choice(BOOL), host_project=r.choice(BOOL), objective=r.choice(capture.OBJECTIVES),
                shared_techs=r.choice((0, 3, 7, 16)), defender_only_techs=r.randrange(2 if award else 8),
                follow_acquisition=award, spoils_of_war=award or r.choice(BOOL), faction_techsteal=r.choice(BOOL))


def food(r):
    pop = r.choice((1, 2, 6, 7, 8, 13, 14, 15, 20, 31))
    stock = r.choice((-2, -1, 0, 1, 10 * (pop + 1) + r.choice((-1, 0, 1)), 1024))
    return dict(operation="growth", population=pop, social_growth=r.randint(-5, 7),
                creche=r.choice(BOOL), golden_age=r.choice(BOOL), hab_complex=r.choice(BOOL),
                hab_dome=r.choice(BOOL), objective=r.choice(BOOL), cloning_vats=r.choice(growth.HOSTS),
                nutrient_storage=stock, nutrient_intake=2 * pop + r.choice((-2, -1, 0, 1, 2, 3)))


def mood(r):
    pop = r.choice((2, 3, 5, 6, 9, 10, 15, 16, 17, 31, 32, 63, 64, 127))
    talents = pop // 2 + r.choice((-1, 0, 1))
    drones = min(pop - talents, r.choice((0, 1, max(0, talents - 1), talents, talents + 1)))
    return dict(operation="happiness", population=pop, talents=talents, drones=drones,
                prior_age=r.choice(BOOL), prior_riot=r.choice(BOOL), staple_turns=r.choice((0, 0, 1, 7)),
                telepathic_matrix=r.choice(growth.HOSTS))


def stockpile(r):
    return dict(operation="stockpile", mineral_surplus=r.choice((-12, -1, 0, 1, 2, 5, 6, 63, 64, 65, 1023, 1024)),
                prior_economy=r.choice((0, 1, 2, 63, 64, 65, 1023, 1024)), queued=r.choice(BOOL),
                was_queued=r.choice(BOOL), energy_grid=r.choice(growth.HOSTS))


def colony_cost(r):
    return dict(operation="colony", population=r.choice((1, 2, 3, 7, 8, 14, 16, 31)),
                difficulty=r.randrange(6), nutrient_storage=r.choice((-3, -2, -1, 0, 1, 2, 63, 64)),
                objective=r.choice(BOOL), colony_plan=r.choice(BOOL))


def build():
    builder = Builder(TOPIC, 0xBA5E02)
    for algorithm, sample, count in (
        (satellites.ALGORITHM, orbital, 240), (specialists.ALGORITHM, assignments, 240),
        (commerce.ALGORITHM, ranked_trade, 240), (capture.ALGORITHM, conquest, 240),
        *((growth.ALGORITHM, sample, 160) for sample in (food, mood, stockpile, colony_cost)),
    ):
        target = len(builder.cases) + count
        for _ in range(count * 30):
            builder.add(algorithm, sample(builder.rng))
            if len(builder.cases) == target:
                break
        else:
            raise ValueError(f"exhausted held-out inputs for {sample.__name__}")
    return builder.suite()


if __name__ == "__main__":
    write_suite(TOPIC, build())
