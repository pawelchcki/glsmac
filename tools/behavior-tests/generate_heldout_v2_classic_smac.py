"""Generate controlled two-case contrasts for each of the 14 Classic adapters."""

from copy import deepcopy
import json

from heldout_stress_v2.common import Builder, HARNESS, write_suite
from protocol import canonical


TOPIC = "classic-smac"
# Select the source fixture by contract and, for multi-stage algorithms, entry point.
# Each pair keeps the same fixture except for the single control below.
FAMILIES = (
    ("core", "technology.human_research_cost.v1", {}, "stagnation"),
    ("combat", "combat.strategic_psi.v1", {}, "enemy_best_armor"),
    ("economy", "economy.base_hurry.v1", {}, "minerals"),
    ("tiles", "classic.worker_tile_yields.v1", {"surface": "fungus"}, "planet"),
    ("deep-diplomacy", "probe.base_mind_control_price.v1", {}, "target_credits"),
    ("deep-combat-world", "unit.upgrade_energy_quote.v1", {}, "target.prototyped"),
    ("deep-ecology-garrison", "economy.base_eco_damage.v1", {}, "minerals"),
    ("deep-ai-mapgen", "ai.design_weapon_budget.v1", {}, "budget"),
    ("deep-ai-map", "map.tile_elevation.v1", {}, "sea_level"),
    ("ct-strength", "combat.tactical_strength.v1", {}, "sensor"),
    ("ct-defender", "combat_tactical.best_defender.v1", {}, "stack.0.designated"),
    ("ct-promotion", "combat.tactical_promotion.v1", {"action": "promote"}, "morale"),
    ("ct-resolution", "combat.tactical_resolution.v1", {"stage": "round"}, "offense"),
    ("ct-planetary", "combat.tactical_planetary.v1", {"stage": "interception"}, "used"),
)
PAIRS = 60


def vary_context(family, v, rng):
    """Set independent public fixture controls and return the two knob positions."""
    if family == "core":
        v.update(turn=rng.randrange(1, 101), map_area_sqrt=rng.randrange(10, 101),
                 research_rating=rng.randrange(-3, 4))
        return False, True
    if family == "combat":
        weapon = rng.randrange(1, 99)
        v.update(enemy_best_weapon=weapon, faction_psi_percent=rng.randrange(-100, 101))
        return weapon - 1, weapon + 1
    if family == "economy":
        threshold = rng.randrange(1, 16)
        v.update(cost_rows=24, early_threshold=threshold, industry=rng.randrange(-3, 4),
                 faction_hurry_percent=rng.randrange(50, 201), credits=1000000, payment="full")
        return threshold - 1, threshold
    if family == "tiles":
        v.update(fungus_potential=[rng.randrange(10) for _ in range(3)])
        return rng.choice(((-3, -2), (-1, 0), (0, 1), (3, 4)))
    if family == "deep-diplomacy":
        v.update(population=rng.randrange(1, 128), target_market_cost=rng.randrange(4096))
        credits = rng.randrange(1, 256) * 16
        return credits - 1, credits
    if family == "deep-combat-world":
        v["target"]["stored_rows"] = rng.randrange(256)
        v["target"]["weapon_cost"] = rng.randrange(1, 17)
        return False, True
    if family == "deep-ecology-garrison":
        v.update(clean_mineral_modifier=rng.randrange(65), planet=rng.randrange(-6, 7))
        minerals = rng.choice((15, 16, 17, 47, 48, 79, 80, 199))
        return minerals, minerals + 1
    if family == "deep-ai-mapgen":
        # Put an actually available component on the budget boundary.
        weapon = v["components"][-1]
        weapon.update(cost=rng.randrange(1, 128), tech=-1, mode=0, offense=rng.randrange(1, 32))
        return weapon["cost"] - 1, weapon["cost"]
    if family == "deep-ai-map":
        v.update(climate=rng.randrange(256), contour=rng.choice((0, 1, 31, 32, 127, 128, 254, 255)))
        level = rng.randrange(-64, 64)
        return level, level + 1
    if family == "ct-strength":
        v["attacker"]["morale"] = rng.randrange(7)
        v["defender"]["morale"] = rng.randrange(7)
        return False, True
    if family == "ct-defender":
        for unit in (v["attacker"], *v["stack"]):
            unit.update(damage=rng.randrange(10), morale=rng.randrange(7))
        return False, True
    if family == "ct-promotion":
        v.update(seed=rng.getrandbits(32), social=rng.randrange(-4, 5))
        morale = rng.choice((0, 2, 4, 5))
        return morale, morale + 1
    if family == "ct-resolution":
        v.update(seed=rng.getrandbits(32), defense=rng.randrange(2, 65))
        return v["defense"] - 1, v["defense"]
    if family == "ct-planetary":
        v.update(pods=rng.randrange(1, 9), seed=rng.getrandbits(32))
        return v["pods"] - 1, v["pods"]
    raise ValueError(family)


def set_control(value, field, setting):
    parts = field.split(".")
    for key in parts[:-1]:
        value = value[int(key)] if isinstance(value, list) else value[key]
    value[parts[-1]] = setting


def build():
    builder = Builder(TOPIC, 0xC1A551C2)
    for family, algorithm, selector, field in FAMILIES:
        source = HARNESS / "cases" / f"classic-smac-{family}.json"
        pool = [c["input"] for c in json.loads(source.read_bytes())["cases"]
                if c["algorithm"] == algorithm and selector.items() <= c["input"].items()]
        if family == "deep-ai-mapgen":
            pool = [v for v in pool if v["components"]]
        if family == "ct-defender":
            pool = [v for v in pool if len(v["stack"]) > 1]
        pairs = 0
        for _ in range(100 * PAIRS):
            first = deepcopy(builder.rng.choice(pool))
            left, right = vary_context(family, first, builder.rng)
            second = deepcopy(first)
            set_control(first, field, left)
            set_control(second, field, right)
            if any((algorithm, canonical(v)) in builder.seen for v in (first, second)):
                continue
            builder.add(algorithm, first)
            builder.add(algorithm, second)
            pairs += 1
            if pairs == PAIRS:
                break
        else:
            raise ValueError(f"could only find {pairs} fresh pairs for {family}")
    return builder.suite()


if __name__ == "__main__":
    write_suite(TOPIC, build())
