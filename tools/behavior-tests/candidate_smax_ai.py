#!/usr/bin/env python3
"""Run clean-room GLSMAC SMAX expansion and strategic AI rule modules."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, decode_json, load_request, write_response


ALGORITHMS = (
    "smax.progenitor_generators_and_council.v1",
    "smax.faction_rule_effects.v1",
    "smax_expansion.native.v1",
    "smax.manifold_nexus_roster.v1",
    "smax.project_energy_and_redundancy.v1",
    "ai.social_policy_recommendation.v1",
    "ai.production_claimed.v1",
    "ai.production_retool_class.v1",
    "ai.production_facility_upkeep.v1",
    "ai.production_wants_prototype.v1",
    "ai.production_unit_choice.v1",
    "ai.strategy_best_specialist.v1",
    "ai.strategy_base_yield.v1",
    "ai_strategy.wants_to_attack.v1",
    "ai.strategy_colony_site.v1",
    "ai.strategy_former_order.v1",
    "ai_strategy.fleet_upgrade.v1",
)
ALGORITHM_SET = frozenset(ALGORITHMS)

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent.parent

I32_MIN = -(1 << 31)
I32_MAX = (1 << 31) - 1

ABILITY_GATE_MAP = {
    "always": 0,
    "never": 1,
    "known": 2,
    "rival": 3,
    "unowned": 4,
    "disabled": 5,
}
GARRISON_MAP = {
    "scout": 0,
    "police_infantry": 1,
    "mind_worms": 2,
    "spore_launcher": 3,
    "isle": 4,
    "locusts": 5,
    "sea_psi_defender": 6,
    "air_psi_defender": 7,
}
NEXUS_LANDMARK_MAP = {
    "none": 0,
    "nexus": 1,
    "unity": 2,
    "fossil": 3,
    "nexus_and_fossil": 4,
}
PROJECT_HOST_MAP = {
    "unbuilt": 0,
    "destroyed": 1,
    "local": 2,
    "same_owner": 3,
    "foreign": 4,
}
PROJECT_FACILITY_SET = frozenset({
    "energy_bank",
    "network_node",
    "biology_lab",
    "fusion_lab",
    "research_hospital",
})
SOCIAL_REL_MAP = {
    "none": 0,
    "truce": 1,
    "treaty": 2,
    "pact": 3,
    "vendetta": 4,
}
UNIT_CHOICE_TERRAIN_MAP = {
    "arid": 0,
    "farm": 1,
    "forest": 2,
    "mine": 3,
    "rocky": 4,
}
GOVERNOR_MODE_MAP = {
    "computer": 0,
    "explore": 1,
    "discover": 2,
    "build": 3,
    "conquer": 4,
    "all": 5,
}
STRATEGY_TERRAIN_MAP = {
    "arid": 0,
    "moist": 1,
    "rainy": 2,
    "rolling": 3,
    "rocky": 4,
    "river": 5,
    "farm": 6,
    "mine": 7,
    "solar": 8,
    "forest": 9,
    "monolith": 10,
    "borehole": 11,
    "fungus": 12,
    "sea_fungus": 13,
    "ocean": 14,
    "shelf": 15,
    "kelp": 16,
    "platform": 17,
    "tidal": 18,
}
STRATEGY_BONUS_MAP = {
    "none": 0,
    "nutrient": 1,
    "mineral": 2,
    "energy": 3,
}
COLONY_BASES_MAP = {
    "none": 0,
    "near": 1,
    "outer": 2,
    "two": 3,
    "far": 4,
}
DIPLO_ROLE_MAP = {
    "none": 0,
    "actor": 1,
    "target": 2,
    "third": 3,
}
ATTACK_PROFILE_DEFAULTS = {
    "base_count": 3,
    "fight": 0,
    "difficulty": 3,
    "major_atrocities": 0,
    "commerce_bonus": 0,
    "blemishes": 0,
    "morale_pending": 0,
    "rule_morale": 0,
    "best_weapon": 2,
    "best_armor": 2,
    "military_strength": 0,
    "alien": False,
}
ATTACK_PROFILE_FIELDS = frozenset(ATTACK_PROFILE_DEFAULTS)


def fields(data, required):
    if not isinstance(data, dict) or set(data) != set(required):
        raise ProtocolError(f"expected input fields {sorted(required)}")


def optional_fields(data, allowed, label):
    if not isinstance(data, dict) or not set(data).issubset(allowed):
        raise ProtocolError(f"unexpected fields in {label}")


def integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ProtocolError(f"expected integer in [{minimum}, {maximum}]")
    return value


def boolean(value):
    if type(value) is not bool:
        raise ProtocolError("expected boolean value")
    return int(value)


def choice(value, mapping):
    if not isinstance(value, str) or value not in mapping:
        raise ProtocolError(f"expected one of {sorted(mapping)}")
    return mapping[value]


def encode_progenitor_generators_and_council(data):
    if not isinstance(data, dict) or not isinstance(data.get("operation"), str):
        raise ProtocolError("progenitor_generators_and_council requires string operation")
    op = data["operation"]
    if op == "generators":
        fields(data, {"operation", "alien_mask", "minimum_population", "bases"})
        bases = data["bases"]
        if not isinstance(bases, list) or len(bases) > 128:
            raise ProtocolError("invalid bases list")
        base_tokens = [len(bases)]
        for row in bases:
            if not isinstance(row, list) or len(row) != 3:
                raise ProtocolError("each base must be [owner, population, facility_bits]")
            base_tokens.extend([
                integer(row[0], 1, 7),
                integer(row[1], 0, 127),
                integer(row[2], 0, 0xFFFFFFFF),
            ])
        tokens = [
            "smax_generators",
            integer(data["alien_mask"], 0, 255),
            integer(data["minimum_population"], 0, 10000),
            *base_tokens,
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    if op == "convene":
        fields(data, {
            "operation", "alien_mask", "living_mask", "human_mask",
            "current_player", "guild_owner", "commlink_masks",
            "alternate_contact_masks", "sunspot_turns", "disable_council",
            "editor", "omniscient", "pbem", "session_pending", "multiplayer",
        })
        comm = data["commlink_masks"]
        alt = data["alternate_contact_masks"]
        if not isinstance(comm, list) or len(comm) != 7:
            raise ProtocolError("commlink_masks must have 7 entries")
        if not isinstance(alt, list) or len(alt) != 7:
            raise ProtocolError("alternate_contact_masks must have 7 entries")
        tokens = [
            "smax_convene",
            integer(data["alien_mask"], 0, 255),
            integer(data["living_mask"], 0, 255),
            integer(data["human_mask"], 0, 255),
            integer(data["current_player"], 1, 7),
            integer(data["guild_owner"], 0, 7),
            *(integer(m, 0, 255) for m in comm),
            *(integer(m, 0, 255) for m in alt),
            integer(data["sunspot_turns"], 0, 10000),
            boolean(data["disable_council"]),
            boolean(data["editor"]),
            boolean(data["omniscient"]),
            boolean(data["pbem"]),
            boolean(data["session_pending"]),
            boolean(data["multiplayer"]),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    raise ProtocolError(f"unsupported progenitor_generators_and_council operation: {op}")


def encode_faction_rule_effects(data):
    if not isinstance(data, dict) or not isinstance(data.get("operation"), str):
        raise ProtocolError("faction_rule_effects requires string operation")
    op = data["operation"]
    if op == "ability":
        fields(data, {
            "operation", "design", "weapon", "alien",
            "installed", "query", "nethack_owner", "free_rules",
        })
        installed = data["installed"]
        query = data["query"]
        free_rules = data["free_rules"]
        if not isinstance(installed, list) or len(installed) > 32:
            raise ProtocolError("invalid installed abilities list")
        if not isinstance(query, list) or len(query) > 32:
            raise ProtocolError("invalid query abilities list")
        if not isinstance(free_rules, list) or len(free_rules) > 32:
            raise ProtocolError("invalid free_rules list")
        installed_mask = 0
        for slot in installed:
            installed_mask |= 1 << integer(slot, 0, 28)
        query_mask = 0
        for slot in query:
            query_mask |= 1 << integer(slot, 0, 28)
        rule_pairs = []
        for rule in free_rules:
            if rule is None:
                continue
            fields(rule, {"slot", "gate"})
            rule_pairs.extend([
                integer(rule["slot"], 0, 28),
                choice(rule["gate"], ABILITY_GATE_MAP),
            ])
        tokens = [
            "smax_ability",
            integer(data["design"], 0, 511),
            integer(data["weapon"], 0, 25),
            boolean(data["alien"]),
            installed_mask,
            query_mask,
            integer(data["nethack_owner"], -1, 7),
            len(rule_pairs) // 2,
            *rule_pairs,
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    if op == "psych":
        fields(data, {
            "operation", "faction", "population", "difficulty", "police",
            "psych", "nodrone", "wormpolice", "brood_pit", "garrison",
        })
        garrison = data["garrison"]
        if not isinstance(garrison, list) or len(garrison) > 32:
            raise ProtocolError("invalid garrison list")
        tokens = [
            "smax_psych",
            integer(data["faction"], 1, 7),
            integer(data["population"], 1, 127),
            integer(data["difficulty"], 0, 5),
            integer(data["police"], -16, 16),
            integer(data["psych"], 0, 1000),
            integer(data["nodrone"], 0, 16),
            boolean(data["wormpolice"]),
            boolean(data["brood_pit"]),
            len(garrison),
            *(choice(unit, GARRISON_MAP) for unit in garrison),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    if op == "tech_share":
        fields(data, {
            "operation", "source", "recipient", "tech", "threshold",
            "owners", "pacts", "infiltrated", "aliens", "governor",
            "guild_owner", "techshare", "expansion",
        })
        tokens = [
            "smax_tech_share",
            integer(data["source"], 1, 7),
            integer(data["recipient"], 1, 7),
            integer(data["tech"], 0, 88),
            integer(data["threshold"], 0, 8),
            integer(data["owners"], 0, 255),
            integer(data["pacts"], 0, 255),
            integer(data["infiltrated"], 0, 255),
            integer(data["aliens"], 0, 255),
            integer(data["governor"], -1, 7),
            integer(data["guild_owner"], -1, 7),
            boolean(data["techshare"]),
            boolean(data["expansion"]),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    if op == "tech_conquest":
        fields(data, {
            "operation", "captor", "victim", "population", "tech_ranking",
            "research", "victim_techs", "captor_techs", "techsteal", "spoils",
        })
        tokens = [
            "smax_tech_conquest",
            integer(data["captor"], 1, 7),
            integer(data["victim"], 1, 7),
            integer(data["population"], 0, 127),
            integer(data["tech_ranking"], 0, 1000),
            integer(data["research"], 0, 1_000_000),
            integer(data["victim_techs"], 0, 255),
            integer(data["captor_techs"], 0, 255),
            boolean(data["techsteal"]),
            boolean(data["spoils"]),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    raise ProtocolError(f"unsupported faction_rule_effects operation: {op}")


def encode_native(data):
    if not isinstance(data, dict) or not isinstance(data.get("query"), str):
        raise ProtocolError("smax_expansion.native requires string query")
    q = data["query"]
    if q == "lifecycle":
        fields(data, {
            "query", "prototype", "turn", "vehicle_state", "vehicle_flags",
            "opponent", "major_atrocities", "tectonic_detonations",
        })
        tokens = [
            "smax_native_lifecycle",
            integer(data["prototype"], 0, 511),
            integer(data["turn"], 0, 100000),
            integer(data["vehicle_state"], 0, 0xFFFFFFFF),
            integer(data["vehicle_flags"], 0, 0xFFFF),
            integer(data["opponent"], 0, 7),
            integer(data["major_atrocities"], 0, 1000),
            integer(data["tectonic_detonations"], 0, 1000),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    if q == "tower":
        fields(data, {
            "query", "x", "y", "flat", "fungus_tiles", "upper_tiles",
            "lower_altitude", "upper_altitude", "turn", "vehicle_state",
            "vehicle_flags", "opponent", "major_atrocities", "tectonic_detonations",
        })
        # Validate unused contextual fields strictly.
        integer(data["turn"], 0, 100000)
        integer(data["vehicle_state"], 0, 0xFFFFFFFF)
        integer(data["vehicle_flags"], 0, 0xFFFF)
        integer(data["opponent"], 0, 7)
        integer(data["major_atrocities"], 0, 1000)
        integer(data["tectonic_detonations"], 0, 1000)
        tokens = [
            "smax_native_tower",
            integer(data["x"], 0, 7),
            integer(data["y"], 0, 7),
            boolean(data["flat"]),
            integer(data["fungus_tiles"], 0, 0xFFFFFFFF),
            integer(data["upper_tiles"], 0, 0xFFFFFFFF),
            integer(data["lower_altitude"], 0, 7),
            integer(data["upper_altitude"], 0, 7),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    if q == "artillery":
        fields(data, {
            "query", "prototype", "triad", "weapon_rating",
            "armor_rating", "ability_bits",
        })
        tokens = [
            "smax_native_artillery",
            integer(data["prototype"], 0, 511),
            integer(data["triad"], 0, 2),
            integer(data["weapon_rating"], -128, 127),
            integer(data["armor_rating"], -128, 127),
            integer(data["ability_bits"], 0, 0xFFFFFFFF),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    raise ProtocolError(f"unsupported smax_expansion.native query: {q}")


def encode_nexus(data):
    fields(data, {"alien_mask", "innate_planet", "innate_research", "tiles"})
    planet = data["innate_planet"]
    research = data["innate_research"]
    tiles = data["tiles"]
    if not isinstance(planet, list) or len(planet) != 7:
        raise ProtocolError("innate_planet must have 7 entries")
    if not isinstance(research, list) or len(research) != 7:
        raise ProtocolError("innate_research must have 7 entries")
    if not isinstance(tiles, list) or len(tiles) > 64:
        raise ProtocolError("invalid tiles list")
    tile_tokens = [len(tiles)]
    for t in tiles:
        fields(t, {"x", "y", "owner", "visibility", "landmark", "code", "disabled"})
        tile_tokens.extend([
            integer(t["x"], 0, 255),
            integer(t["y"], 0, 255),
            integer(t["owner"], -1, 7),
            integer(t["visibility"], 0, 255),
            choice(t["landmark"], NEXUS_LANDMARK_MAP),
            integer(t["code"], 0, 127),
            boolean(t["disabled"]),
        ])
    tokens = [
        "smax_nexus",
        integer(data["alien_mask"], 0, 255),
        *(integer(v, -16, 16) for v in planet),
        *(integer(v, -16, 16) for v in research),
        *tile_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_projects(data):
    fields(data, {
        "owner", "intake", "psych", "labs", "mineral_surplus",
        "current_stockpile", "previous_stockpile", "facilities", "projects",
    })
    facs = data["facilities"]
    if not isinstance(facs, list) or len(facs) > 5:
        raise ProtocolError("invalid facilities list")
    seen_facs = set()
    for fac in facs:
        if not isinstance(fac, str) or fac not in PROJECT_FACILITY_SET or fac in seen_facs:
            raise ProtocolError("invalid or duplicate facility")
        seen_facs.add(fac)
    projs = data["projects"]
    fields(projs, {
        "planetary_energy_grid",
        "cloudbase_academy",
        "space_elevator",
        "supercollider",
        "theory_of_everything",
    })
    tokens = [
        "smax_projects",
        integer(data["owner"], 1, 7),
        integer(data["intake"], 0, 100000),
        integer(data["psych"], 0, 10),
        integer(data["labs"], 0, 10),
        integer(data["mineral_surplus"], -1000, 10000),
        boolean(data["current_stockpile"]),
        boolean(data["previous_stockpile"]),
        int("energy_bank" in seen_facs),
        int("network_node" in seen_facs),
        int("biology_lab" in seen_facs),
        int("fusion_lab" in seen_facs),
        int("research_hospital" in seen_facs),
        choice(projs["planetary_energy_grid"], PROJECT_HOST_MAP),
        choice(projs["cloudbase_academy"], PROJECT_HOST_MAP),
        choice(projs["space_elevator"], PROJECT_HOST_MAP),
        choice(projs["supercollider"], PROJECT_HOST_MAP),
        choice(projs["theory_of_everything"], PROJECT_HOST_MAP),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_social_policy(data):
    fields(data, {
        "slot", "priorities", "fight", "focus_rating", "agenda", "opposition",
        "current", "known_tech_mask", "population", "relation",
        "rival_mind_control_total",
    })
    priorities = data["priorities"]
    current = data["current"]
    population = data["population"]
    if not isinstance(priorities, list) or len(priorities) != 4:
        raise ProtocolError("priorities must have 4 entries")
    if not isinstance(current, list) or len(current) != 4:
        raise ProtocolError("current must have 4 entries")
    if not isinstance(population, list) or not 1 <= len(population) <= 16:
        raise ProtocolError("population must have 1..16 entries")
    tokens = [
        "ai_social_policy",
        integer(data["slot"], 1, 7),
        *(integer(v, 0, 1) for v in priorities),
        integer(data["fight"], -1, 1),
        integer(data["focus_rating"], 0, 10),
        integer(data["agenda"], 0, 12),
        integer(data["opposition"], 0, 12),
        *(integer(v, 0, 3) for v in current),
        integer(data["known_tech_mask"], 0, 4095),
        len(population),
        *(integer(p, 1, 127) for p in population),
        choice(data["relation"], SOCIAL_REL_MAP),
        integer(data["rival_mind_control_total"], 0, 100000),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_production_claimed(data):
    fields(data, {"item", "score", "priorities"})
    prios = data["priorities"]
    fields(prios, {"explore", "discover", "build", "conquer"})
    slot_tokens = []
    for key in ("explore", "discover", "build", "conquer"):
        slot = prios[key]
        fields(slot, {"active", "item", "score"})
        slot_tokens.extend([
            boolean(slot["active"]),
            integer(slot["item"], -512, 512),
            integer(slot["score"], I32_MIN, I32_MAX),
        ])
    tokens = [
        "ai_production_claimed",
        integer(data["item"], -512, 512),
        integer(data["score"], I32_MIN, I32_MAX),
        *slot_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_production_retool_class(data):
    fields(data, {"base", "item", "queued", "strictness", "installed"})
    installed = data["installed"]
    if not isinstance(installed, list) or len(installed) > 64:
        raise ProtocolError("invalid installed facilities list")
    tokens = [
        "ai_production_retool_class",
        integer(data["base"], 0, 64),
        integer(data["item"], -512, 512),
        integer(data["queued"], -512, 512),
        integer(data["strictness"], 0, 3),
        len(installed),
        *(integer(fid, 0, 127) for fid in installed),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_production_facility_upkeep(data):
    fields(data, {
        "faction", "facility", "nominal_fee", "prerequisite",
        "difficulty", "known_techs", "bonuses",
    })
    techs = data["known_techs"]
    bonuses = data["bonuses"]
    if not isinstance(techs, list) or len(techs) > 89:
        raise ProtocolError("invalid known_techs list")
    if not isinstance(bonuses, list) or len(bonuses) > 32:
        raise ProtocolError("invalid bonuses list")
    bonus_tokens = [len(bonuses)]
    for b in bonuses:
        fields(b, {"kind", "facility"})
        bonus_tokens.extend([
            integer(b["kind"], 0, 64),
            integer(b["facility"], 0, 127),
        ])
    tokens = [
        "ai_production_facility_upkeep",
        integer(data["faction"], 1, 7),
        integer(data["facility"], 1, 127),
        integer(data["nominal_fee"], 0, 1000),
        integer(data["prerequisite"], -2, 88),
        integer(data["difficulty"], 0, 5),
        len(techs),
        *(integer(t, 0, 88) for t in techs),
        *bonus_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_production_wants_prototype(data):
    fields(data, {"faction", "design_slot", "design", "alternatives", "armor_defenses"})

    def encode_design(d, has_slot):
        expected = {"flags", "plan", "triad", "speed", "mode", "offense", "armor"}
        if has_slot:
            expected.add("slot")
        fields(d, expected)
        slot = integer(d["slot"], 0, 63) if has_slot else integer(data["design_slot"], 0, 63)
        return [
            slot,
            integer(d["flags"], 0, 0xFFFF),
            integer(d["plan"], 0, 32),
            integer(d["triad"], 0, 2),
            integer(d["speed"], 0, 255),
            integer(d["mode"], 0, 32),
            integer(d["offense"], -128, 127),
            integer(d["armor"], 0, 32),
        ]

    alts = data["alternatives"]
    armors = data["armor_defenses"]
    if not isinstance(alts, list) or len(alts) > 64:
        raise ProtocolError("invalid alternatives list")
    if not isinstance(armors, list) or len(armors) > 32:
        raise ProtocolError("invalid armor_defenses list")
    alt_tokens = [len(alts)]
    for alt in alts:
        alt_tokens.extend(encode_design(alt, True))
    tokens = [
        "ai_production_wants_prototype",
        integer(data["faction"], 1, 7),
        integer(data["design_slot"], 0, 63),
        *encode_design(data["design"], False),
        *alt_tokens,
        len(armors),
        *(integer(a, -128, 127) for a in armors),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_production_unit_choice(data):
    fields(data, {
        "population", "region_plan", "terrain", "garrison",
        "food_per_citizen", "former_available",
    })
    tokens = [
        "ai_production_unit_choice",
        integer(data["population"], 1, 127),
        integer(data["region_plan"], 0, 32),
        choice(data["terrain"], UNIT_CHOICE_TERRAIN_MAP),
        boolean(data["garrison"]),
        integer(data["food_per_citizen"], 1, 10),
        boolean(data["former_available"]),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_best_specialist(data):
    fields(data, {"faction", "population", "minimum_size", "known_mask", "specialists"})
    specs = data["specialists"]
    if not isinstance(specs, list) or len(specs) != 7:
        raise ProtocolError("specialists must have 7 rows")
    spec_tokens = []
    for row in specs:
        if not isinstance(row, list) or len(row) != 4:
            raise ProtocolError("each specialist row must be [prereq, econ, psych, labs]")
        spec_tokens.extend([
            integer(row[0], -2, 88),
            integer(row[1], -128, 127),
            integer(row[2], -128, 127),
            integer(row[3], -128, 127),
        ])
    tokens = [
        "ai_best_specialist",
        integer(data["faction"], 1, 7),
        integer(data["population"], 1, 127),
        integer(data["minimum_size"], 1, 127),
        integer(data["known_mask"], 0, 255),
        *spec_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_base_yield(data):
    fields(data, {
        "faction", "population", "doctors", "mode", "background", "tiles",
        "food_per_citizen", "support", "satellites", "project",
    })
    tiles = data["tiles"]
    sats = data["satellites"]
    if not isinstance(tiles, list) or len(tiles) != 4:
        raise ProtocolError("tiles must have 4 entries")
    if not isinstance(sats, list) or len(sats) != 3:
        raise ProtocolError("satellites must have 3 entries")
    tokens = [
        "ai_base_yield",
        integer(data["faction"], 1, 7),
        integer(data["population"], 1, 127),
        integer(data["doctors"], 0, 127),
        choice(data["mode"], GOVERNOR_MODE_MAP),
        choice(data["background"], STRATEGY_TERRAIN_MAP),
        *(choice(t, STRATEGY_TERRAIN_MAP) for t in tiles),
        integer(data["food_per_citizen"], 1, 10),
        integer(data["support"], 0, 127),
        *(integer(s, 0, 127) for s in sats),
        boolean(data["project"]),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_wants_to_attack(data):
    fields(data, {
        "slots", "human", "leader", "support", "turn", "intense_rivalry",
        "team_up", "agenda", "links", "profiles", "headquarters", "regions",
    })
    slots = data["slots"]
    if not isinstance(slots, list) or len(slots) != 3:
        raise ProtocolError("slots must have 3 faction ids")
    slot_vals = [integer(s, 1, 7) for s in slots]
    if len(set(slot_vals)) != 3:
        raise ProtocolError("slots must be distinct")

    links = data["links"]
    optional_fields(links, {"actor_target", "actor_third", "target_third", "third_target"}, "links")
    link_tokens = [
        integer(links.get("actor_target", 0), 0, 0xFFFFFFFF),
        integer(links.get("actor_third", 0), 0, 0xFFFFFFFF),
        integer(links.get("target_third", 0), 0, 0xFFFFFFFF),
        integer(links.get("third_target", 0), 0, 0xFFFFFFFF),
    ]

    profiles = data["profiles"]
    optional_fields(profiles, {"actor", "target", "third"}, "profiles")
    profile_tokens = []
    for role in ("actor", "target", "third"):
        raw = profiles.get(role, {})
        optional_fields(raw, ATTACK_PROFILE_FIELDS, f"profiles.{role}")
        merged = dict(ATTACK_PROFILE_DEFAULTS)
        merged.update(raw)
        profile_tokens.extend([
            integer(merged["base_count"], 0, 1024),
            integer(merged["fight"], -2, 2),
            integer(merged["difficulty"], 0, 5),
            integer(merged["major_atrocities"], 0, 1000),
            integer(merged["commerce_bonus"], 0, 1000),
            integer(merged["blemishes"], 0, 1000),
            integer(merged["morale_pending"], -16, 16),
            integer(merged["rule_morale"], -16, 16),
            integer(merged["best_weapon"], 0, 255),
            integer(merged["best_armor"], 0, 255),
            integer(merged["military_strength"], 0, 1_000_000),
            boolean(merged["alien"]),
        ])

    hq = data["headquarters"]
    optional_fields(hq, {"actor", "target"}, "headquarters")
    actor_hq = -1 if hq.get("actor") is None else integer(hq["actor"], 0, 127)
    target_hq = -1 if hq.get("target") is None else integer(hq["target"], 0, 127)

    regions = data["regions"]
    if not isinstance(regions, list) or len(regions) > 16:
        raise ProtocolError("invalid regions list")
    region_tokens = [len(regions)]
    seen_regions = set()
    for reg in regions:
        optional_fields(reg, {
            "region", "actor_bases", "target_bases", "actor_combat",
            "target_combat", "actor_force", "target_force", "third_force",
        }, "region")
        if "region" not in reg:
            raise ProtocolError("region entry missing region id")
        rid = integer(reg["region"], 0, 127)
        if rid in seen_regions:
            raise ProtocolError("duplicate region id")
        seen_regions.add(rid)
        region_tokens.extend([
            rid,
            integer(reg.get("actor_bases", 0), 0, 255),
            integer(reg.get("target_bases", 0), 0, 255),
            integer(reg.get("actor_combat", 0), 0, 65535),
            integer(reg.get("target_combat", 0), 0, 65535),
            integer(reg.get("actor_force", 0), 0, 65535),
            integer(reg.get("target_force", 0), 0, 65535),
            integer(reg.get("third_force", 0), 0, 65535),
        ])

    tokens = [
        "ai_wants_to_attack",
        *slot_vals,
        choice(data["human"], DIPLO_ROLE_MAP),
        choice(data["leader"], DIPLO_ROLE_MAP),
        boolean(data["support"]),
        integer(data["turn"], 0, 100000),
        boolean(data["intense_rivalry"]),
        boolean(data["team_up"]),
        boolean(data["agenda"]),
        *link_tokens,
        *profile_tokens,
        actor_hq,
        target_hq,
        *region_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_colony_site(data):
    fields(data, {
        "x", "y", "wrapped", "water_mode", "background", "ring",
        "terrain", "bonus", "ring_bonus", "bases", "seed", "turn",
    })
    x = integer(data["x"], 0, 23)
    y = integer(data["y"], 0, 15)
    if x % 2 != y % 2:
        raise ProtocolError("colony_site coordinates must have equal parity")
    tokens = [
        "ai_colony_site",
        x,
        y,
        boolean(data["wrapped"]),
        boolean(data["water_mode"]),
        choice(data["background"], STRATEGY_TERRAIN_MAP),
        choice(data["ring"], STRATEGY_TERRAIN_MAP),
        choice(data["terrain"], STRATEGY_TERRAIN_MAP),
        choice(data["bonus"], STRATEGY_BONUS_MAP),
        choice(data["ring_bonus"], STRATEGY_BONUS_MAP),
        choice(data["bases"], COLONY_BASES_MAP),
        integer(data["seed"], 0, 65535),
        integer(data["turn"], 0, 100000),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_former_order(data):
    fields(data, {
        "faction", "turn", "base_context", "land_option", "base_flags",
        "surplus", "fungus_food", "known_mask", "terrain", "bonus", "nearby_sea",
    })
    nearby = data["nearby_sea"]
    if not isinstance(nearby, list) or len(nearby) > 16:
        raise ProtocolError("invalid nearby_sea list")
    tokens = [
        "ai_former_order",
        integer(data["faction"], 1, 7),
        integer(data["turn"], 0, 100000),
        boolean(data["base_context"]),
        boolean(data["land_option"]),
        integer(data["base_flags"], 0, 255),
        integer(data["surplus"], -128, 127),
        integer(data["fungus_food"], 0, 32),
        integer(data["known_mask"], 0, 0xFFFFFFFF),
        choice(data["terrain"], STRATEGY_TERRAIN_MAP),
        choice(data["bonus"], STRATEGY_BONUS_MAP),
        len(nearby),
        *(choice(t, STRATEGY_TERRAIN_MAP) for t in nearby),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_fleet_upgrade(data):
    fields(data, {
        "faction", "credits", "human_credits", "human_rank", "difficulty",
        "tech", "power", "count", "morale", "rows", "prototyped", "defender",
        "source_trained", "target_trained", "nano_factory", "source_predefined",
    })
    tokens = [
        "ai_fleet_upgrade",
        integer(data["faction"], 1, 7),
        integer(data["credits"], 0, 1_000_000),
        integer(data["human_credits"], 0, 1_000_000),
        integer(data["human_rank"], 0, 7),
        integer(data["difficulty"], 0, 5),
        integer(data["tech"], 0, 1),
        integer(data["power"], 0, 1),
        integer(data["count"], 0, 64),
        integer(data["morale"], 0, 6),
        integer(data["rows"], 0, 64),
        boolean(data["prototyped"]),
        boolean(data["defender"]),
        boolean(data["source_trained"]),
        boolean(data["target_trained"]),
        boolean(data["nano_factory"]),
        boolean(data["source_predefined"]),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


ENCODERS = {
    "smax.progenitor_generators_and_council.v1": encode_progenitor_generators_and_council,
    "smax.faction_rule_effects.v1": encode_faction_rule_effects,
    "smax_expansion.native.v1": encode_native,
    "smax.manifold_nexus_roster.v1": encode_nexus,
    "smax.project_energy_and_redundancy.v1": encode_projects,
    "ai.social_policy_recommendation.v1": encode_social_policy,
    "ai.production_claimed.v1": encode_production_claimed,
    "ai.production_retool_class.v1": encode_production_retool_class,
    "ai.production_facility_upkeep.v1": encode_production_facility_upkeep,
    "ai.production_wants_prototype.v1": encode_production_wants_prototype,
    "ai.production_unit_choice.v1": encode_production_unit_choice,
    "ai.strategy_best_specialist.v1": encode_best_specialist,
    "ai.strategy_base_yield.v1": encode_base_yield,
    "ai_strategy.wants_to_attack.v1": encode_wants_to_attack,
    "ai.strategy_colony_site.v1": encode_colony_site,
    "ai.strategy_former_order.v1": encode_former_order,
    "ai_strategy.fleet_upgrade.v1": encode_fleet_upgrade,
}


def encode_input(algorithm, data):
    if algorithm not in ENCODERS:
        raise ProtocolError(f"Unsupported algorithm: {algorithm}")
    return ENCODERS[algorithm](data)


def run_cases(cases, target):
    rows = "".join(encode_input(case["algorithm"], case["input"]) for case in cases)
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"smax-ai-{target}-", dir=build) as temporary:
        executable = Path(temporary) / ("candidate_smax_ai.cjs" if target == "wasm" else "candidate_smax_ai")
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler,
            str(DIRECTORY / "candidate_smax_ai.cpp"),
            f"-I{ROOT / 'src'}",
            "-std=c++23", "-O2", "-Wall", "-Wextra", "-Werror",
        ]
        if target == "wasm":
            command.extend(["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sALLOW_MEMORY_GROWTH=1"])
        command.extend(["-o", str(executable)])
        subprocess.run(command, check=True, stdout=sys.stderr, timeout=120)
        run_cmd = ["node", str(executable)] if target == "wasm" else [str(executable)]
        completed = subprocess.run(
            run_cmd, input=rows, capture_output=True, text=True, check=True, timeout=60,
        )
        if completed.stderr:
            sys.stderr.write(completed.stderr)
        lines = completed.stdout.splitlines()
        if len(lines) != len(cases):
            raise ProtocolError("Candidate executable returned unexpected line count")
        return [decode_json(line) for line in lines]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("native", "wasm"), default="native")
    args = parser.parse_args()
    cases = load_request()["cases"]
    supported = [case for case in cases if case["algorithm"] in ALGORITHM_SET]
    outputs = iter(run_cases(supported, args.target)) if supported else iter(())
    results = []
    for case in cases:
        if case["algorithm"] in ALGORITHM_SET:
            results.append({"id": case["id"], "status": "ok", "output": next(outputs)})
        else:
            results.append({
                "id": case["id"],
                "status": "unsupported",
                "reason": f"Unknown SMAX/AI candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-smax-ai",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/faction/SmaxExpansionRules.h",
            "src/game/backend/faction/SmaxNativeRules.h",
            "src/game/backend/faction/SmaxProjectRules.h",
            "src/game/backend/ai/SocialAiRules.h",
            "src/game/backend/ai/ProductionAiRules.h",
            "src/game/backend/ai/GovernorAiRules.h",
            "src/game/backend/ai/DiplomacyAiRules.h",
            "src/game/backend/ai/ColonyFormerUpgradeAiRules.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": "Clean-room C++23 SMAX expansion and strategic AI rule modules",
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"SMAX/AI candidate adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
