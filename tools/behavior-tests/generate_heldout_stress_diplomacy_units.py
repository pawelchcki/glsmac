"""Generate unseen combinations of the ten diplomacy/probe and unit/facility fixtures."""

import json
from pathlib import Path

from heldout_stress.common import Builder, write_suite


TOPIC = "diplomacy-units"
CASES = Path(__file__).with_name("cases")
SEED = 0xD150B453
PER_TOPIC = 160


def edge(rng, index, low, high):
    """Cycle through both endpoints, their neighbors, and the full interval."""
    return (low, high, min(high, low + 1), max(low, high - 1),
            rng.randint(low, high), rng.randint(low, high))[index % 6]


def remix(rng, profiles, together):
    """Choose fixture fields independently except for interdependent input groups."""
    result = rng.choice(profiles).copy()
    grouped = {key for group in together for key in group}
    for key in sorted(result.keys() - grouped):
        result[key] = rng.choice(profiles)[key]
    for group in together:
        donor = rng.choice(profiles)
        for key in group:
            result[key] = donor[key]
    return result


def pricing(rng, i, v):
    for offset, (key, low, high) in enumerate((
        ("population", 1, 127), ("target_credits", 0, 4095),
        ("target_market_cost", 0, 4095), ("buyer_mind_control_total", 0, 127)
    )):
        v[key] = edge(rng, i + offset, low, high)
    # Most source rows use the baseline. Select the active gates directly.
    v["relations"] = rng.choice(("none", "pact", "treaty", "pact_treaty"))
    v["state"] = rng.choice(("normal", "riots", "golden_age"))
    y = rng.randrange(32)
    v["hq"] = rng.choice((None, [0, 0], [2 * rng.randrange(32) + y % 2, y]))
    v["garrison"] = [dict(plan=rng.choice(("combat", "offense", "defense")),
                          encrypted=bool(rng.getrandbits(1))) for _ in range(i % 5)]


def council(rng, i, v):
    count = (0, 1, 7, 16, rng.randint(2, 15))[i % 5]
    v["bases"] = [[rng.randint(1, 7), edge(rng, i + j, 1, 127)] for j in range(count)]
    for key in ("empath_guild_base", "clinical_immortality_base"):
        v[key] = rng.randrange(-1, count)
    v["living"] = sorted(rng.sample(range(1, 8), i % 8))
    v["aliens"] = sorted(rng.sample(range(1, 8), rng.randrange(8)))
    v["vote_rules"] = [dict(faction=owner, multipliers=rng.choices(range(-1, 5), k=1 + i % 8))
                       for owner in sorted(rng.sample(range(1, 8), rng.randrange(1, 5)))]


def friction(rng, i, v):
    owner, partner = rng.sample(range(1, 8), 2)
    v.update(owner=owner, partner=partner)
    v["cache_owner"], v["cache_partner"] = (
        (owner, partner), (partner, owner), (-1, partner), (owner, -1), (-1, -1))[i % 5]
    v["cached"] = edge(rng, i, -128, 128)
    v["friction"] = edge(rng, i + 2, 0, 20)
    v["deltas"] = [edge(rng, i + j, -128, 128) for j in range(1 + i % 4)]
    v["status"] = rng.choice((0, 0xFFFFFFFF, 0x02000001, rng.getrandbits(32)))
    v["reverse_status"] = rng.choice((1, 0x02000011, 0x80000002, rng.getrandbits(32)))


def morale(rng, i, v):
    v["actor"], v["target"] = rng.sample(range(1, 8), 2)
    v["actor_probe"] = edge(rng, i, -4, 4)
    v["target_probe"] = edge(rng, i + 2, -4, 4)
    v["unit_morale"] = rng.randrange(7)
    v["risk"] = i % 4 - 1
    v["technologies"] = [
        dict(id=slot, improves_probe=bool(rng.getrandbits(1)), owners=edge(rng, i+j, 0, 255),
             prerequisites=rng.choices((-2, -1, 0, 87), k=2))
        for j, slot in enumerate(sorted(rng.sample(range(89), i % 5)))
    ]


def atrocity(rng, i, v):
    v["actor"], v["victim"] = rng.sample(range(1, 8), 2)
    v["event"] = ("ordinary", "major")[i % 2]
    v["atrocities"] = rng.choice((0, 4, 12, 19, 20, 23, 24, 31, 32, 49, 50))
    v["major_atrocities"] = edge(rng, i, 0, 20)
    v["blemishes"] = edge(rng, i + 1, 0, 101)
    v["gifts"] = edge(rng, i + 2, 0, 110)
    v["sanctions"] = edge(rng, i + 3, 0, 1000)
    v["difficulty"] = rng.randrange(6)
    v["repeals"], v["reinstatements"] = rng.choices((0, 1, 9, 10), k=2)


def repair(rng, i, v):
    reactor = rng.randint(1, 4)
    v.update(reactor=reactor, damage=edge(rng, i, 0, 10 * reactor - 1))


def mobility(rng, i, v):
    query = v["query"]
    if query == "speed":
        v["damage"] = edge(rng, i, 0, 255)
        v["chassis_speed"] = edge(rng, i + 1, 1, 127)
        v["road_rate"] = edge(rng, i + 2, 1, 12)
    elif query == "transport":
        v["chassis_cargo"] = rng.choice((5, 6, 9, 126, 127, 128, 254, rng.randrange(256)))
    elif query == "cargo":
        v["stored_capacity"] = edge(rng, i, 0, 255)
        v["design"] = rng.choice((0, 8, 15, 16, 63, 64, 510, 511, rng.randrange(512)))
    elif query == "drop":
        v["width"] = 2 * edge(rng, i, 2, 256)
        v["height"] = edge(rng, i + 1, 2, 512)
        v["ordinary_range"] = edge(rng, i + 2, 1, 500)
    elif query == "fuel":
        v["movement_turns"] = edge(rng, i, 0, 255)
        v["moves_spent"] = edge(rng, i + 1, 0, 255)
        v["damage"] = edge(rng, i + 2, 0, 10 * v["reactor"] - 1)


def growth(rng, i, v):
    v["population"] = edge(rng, i, 1, 127)
    v["stock"] = edge(rng, i + 1, -32, 4096)
    v["growth"] = edge(rng, i + 2, -6, 8)
    v["intake"] = rng.choice((0, 512, 2*v["population"] + rng.randint(-1, 3)))
    v["hab_limit"] = edge(rng, i + 3, 2, 20)
    v["dome_limit"] = edge(rng, i + 4, v["hab_limit"] + 1, 64)


def upkeep(rng, i, v):
    if v.get("query") == "availability":
        v["installed"] = sorted(rng.sample(range(1, 42), i % 9))
        v["queue"] = rng.choices(range(1, 42), k=rng.randrange(9))
        v["queue_count"] = edge(rng, i, 0, len(v["queue"]))
    else:
        ids = sorted(rng.sample(range(1, 42), 1 + i % 8))
        v["facilities"] = [
            dict(id=facility, upkeep=edge(rng, i+j, 0, 16), cost_rows=edge(rng, i+j+2, 1, 64))
            for j, facility in enumerate(ids)]
        v["credits"] = edge(rng, i, 0, 1000)
        v["current_item"] = rng.choice((-ids[0], -41, 63, rng.randint(-41, 63)))


def production(rng, i, v):
    v["stored_rows"] = edge(rng, i, 0, 255)
    v["plan"] = rng.choice((0, 8, 14))
    v["offense"] = edge(rng, i + 1, -1, 16)
    if "reactor" in v:
        v["surcharge_percent"] = edge(rng, i + 2, 0, 200)
        v["component_cost"] = edge(rng, i + 3, 1, 32)
        v["unit_id"] = rng.choice((64, 511, rng.randrange(64, 512)))
    else:
        v["unit_id"] = rng.choice((0, 8, 9, 10, 14, 63, rng.randrange(64)))


# Select the active query before recombining columns. Preserve project/host gates.
TOPICS = (
    ("diplomacy-probe-pricing", pricing, ()),
    ("diplomacy-probe-council", council, ()),
    ("diplomacy-probe-friction", friction, ()),
    ("diplomacy-probe-morale", morale, (("algorithmic_enhancement", "hunter_seeker"),)),
    ("diplomacy-probe-atrocity", atrocity, ()),
    ("units-facilities-repair", repair, (("site", "facility"), ("project", "host"))),
    ("units-facilities-mobility", mobility, ()),
    ("units-facilities-growth", growth, ()),
    ("units-facilities-upkeep", upkeep, (("project", "host"),)),
    ("units-facilities-production", production, ()),
)


def generate():
    builder = Builder(TOPIC, SEED)
    for source, customize, groups in TOPICS:
        rows = json.loads((CASES / (source + ".json")).read_text())["cases"]
        algorithm, = {row["algorithm"] for row in rows}
        variants = {}
        for row in rows:
            values = row["input"]
            shape = (values.get("query"), values.get("action"), tuple(sorted(values)))
            variants.setdefault(shape, []).append(values)
        profiles = list(variants.values())
        for i in range(PER_TOPIC):
            variant = profiles[i % len(profiles)]
            active_groups = [group for group in groups if all(key in variant[0] for key in group)]
            for _ in range(200):
                values = remix(builder.rng, variant, active_groups)
                customize(builder.rng, i // len(profiles), values)
                if builder.add(algorithm, values):
                    break
            else:
                raise ValueError(f"Unable to generate unseen input for {source} at {i}")
    return builder.suite()


if __name__ == "__main__":
    write_suite(TOPIC, generate())
