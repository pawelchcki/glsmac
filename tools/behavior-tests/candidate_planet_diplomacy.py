#!/usr/bin/env python3
"""Run clean-room GLSMAC planet-events & deep-diplomacy C++23 rule modules through the probe protocol."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, decode_json, load_request, write_response


ALGORITHMS = (
    "planet_events.native_capture.v1",
    "planet_events.climate.v1",
    "planet_events.pods.v1",
    "planet_events.game_rules.v1",
    "planet_events.stack_and_sensor.v1",
    "diplomacy.bilateral_treaty_transitions.v1",
    "diplomacy.negotiated_trade.v1",
    "probe.field_quote_base_actions_and_theft_scan.v1",
    "technology.acquisition_and_research.v1",
    "diplomacy.council_agenda_votes_and_terms.v1",
)

MARKET_RELATIONS = {
    "none": 0,
    "pact": 1,
    "surrender": 2,
    "both": 3,
}

SUPREME_LEADER_VOTES = {
    "absent": 0,
    "yes": 1,
    "no": 2,
}

NEARBY_SENSORS = {
    "none": 0,
    "adjacent": 1,
    "two_away": 2,
    "far": 3,
}

TREATY_STEP_OPERATIONS = {
    "treaty_on": 0,
    "treaty_off": 1,
    "agenda_on": 2,
    "agenda_off": 3,
    "pledge_truce": 4,
}

TRADE_RIVALS = {
    "OTHER": 0,
    "UNIV": 1,
    "MORGAN": 2,
}

FIELD_TARGET_KINDS = {
    "ordinary": 0,
    "air": 1,
    "native_weapon": 2,
    "spore_launcher": 3,
}

FIELD_TARGET_PLANS = {
    "combat": 0,
    "colony": 1,
    "terraform": 2,
}

COUNCIL_RELATIONS = {
    "neutral": 0,
    "treaty": 1,
    "pact": 2,
    "vendetta": 3,
    "blood_truce": 4,
    "surrendered_pact": 5,
}

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent.parent
UINT32_MAX = 4294967295


def _fields(data, required):
    if not isinstance(data, dict) or set(data) != set(required):
        raise ProtocolError(f"expected input fields {sorted(required)}")


def _integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ProtocolError(f"expected integer in [{minimum}, {maximum}], got {value!r}")
    return value


def _uint32(value):
    return _integer(value, 0, UINT32_MAX)


def _boolean(value):
    if type(value) is not bool:
        raise ProtocolError(f"expected boolean, got {value!r}")
    return int(value)


def _enum(value, mapping, label):
    if not isinstance(value, str) or value not in mapping:
        raise ProtocolError(f"unknown {label}: {value!r}")
    return mapping[value]


def _int_list(value, expected_len, minimum, maximum, label):
    if not isinstance(value, list) or len(value) != expected_len:
        raise ProtocolError(f"expected {label} list of length {expected_len}")
    return [_integer(v, minimum, maximum) for v in value]


def _uint32_list(value, expected_len, label):
    return _int_list(value, expected_len, 0, UINT32_MAX, label)


def _encode_probe_technologies(techs, max_len):
    if not isinstance(techs, list) or len(techs) > max_len:
        raise ProtocolError(f"expected 0..{max_len} probe technology entries")
    values = [len(techs)]
    for row in techs:
        _fields(row, {"id", "owners", "prerequisites", "gene_warfare"})
        prereqs = _int_list(row["prerequisites"], 2, -2, 88, "prerequisites")
        values.extend([
            _integer(row["id"], 0, 88),
            _uint32(row["owners"]),
            prereqs[0],
            prereqs[1],
            _boolean(row["gene_warfare"]),
        ])
    return values


def encode_input(algorithm, data):
    """Validate the full JSON contract before encoding tokens for C++."""
    if algorithm not in ALGORITHMS:
        raise ProtocolError(f"unsupported algorithm: {algorithm}")
    if not isinstance(data, dict):
        raise ProtocolError(f"expected dict input for {algorithm}")

    if algorithm == "planet_events.native_capture.v1":
        _fields(data, {
            "faction", "target_owner", "triad", "morale", "moves_spent",
            "planet", "base_planet", "active", "attack_flags", "target_flags",
            "faction_flags", "installations", "agitation_owner", "eco_damage",
            "near_owner", "near_pop", "target_slot", "turn", "seed", "stack",
        })
        stack = data["stack"]
        if not isinstance(stack, list) or not 1 <= len(stack) <= 32:
            raise ProtocolError("expected 1..32 prototypes in native_capture stack")
        stack_vals = [_integer(v, 0, 511) for v in stack]
        operation = "native_capture"
        values = [
            _integer(data["faction"], 0, 7),
            _integer(data["target_owner"], 0, 7),
            _integer(data["triad"], 0, 2),
            _integer(data["morale"], 0, 6),
            _integer(data["moves_spent"], 0, 255),
            _integer(data["planet"], -10, 10),
            _integer(data["base_planet"], -10, 10),
            _integer(data["active"], 0, 1000),
            _uint32(data["attack_flags"]),
            _uint32(data["target_flags"]),
            _uint32(data["faction_flags"]),
            _uint32(data["installations"]),
            _integer(data["agitation_owner"], 0, 7),
            _integer(data["eco_damage"], 0, 10000),
            _integer(data["near_owner"], -1, 7),
            _integer(data["near_pop"], 0, 127),
            _integer(data["target_slot"], 0, 32),
            _integer(data["turn"], 0, 10000),
            _uint32(data["seed"]),
            len(stack_vals),
            *stack_vals,
        ]

    elif algorithm == "planet_events.climate.v1":
        op = data.get("operation")
        if op == "bloom_gate":
            _fields(data, {
                "operation", "slot", "pending_planet", "eco_damage",
                "accumulator", "random_draw", "game_state", "scenario_rules",
            })
            operation = "climate_bloom_gate"
            values = [
                _integer(data["slot"], 0, 7),
                _integer(data["pending_planet"], -16, 16),
                _integer(data["eco_damage"], 0, 10000),
                _integer(data["accumulator"], -100000, 100000),
                _integer(data["random_draw"], 0, 32767),
                _uint32(data["game_state"]),
                _uint32(data["scenario_rules"]),
            ]
        elif op == "warming":
            _fields(data, {
                "operation", "slot", "human_mask", "difficulty", "warming_level",
                "numerator", "denominator", "sea_level", "magnitude",
                "clean_mineral_modifier", "council_level", "pending",
                "progress", "step", "threshold",
            })
            operation = "climate_warming"
            values = [
                _integer(data["slot"], 0, 7),
                _uint32(data["human_mask"]),
                _integer(data["difficulty"], 0, 5),
                _integer(data["warming_level"], -1000, 1000),
                _integer(data["numerator"], 0, 1000),
                _integer(data["denominator"], 0, 1000),
                _integer(data["sea_level"], -1000, 1000),
                _integer(data["magnitude"], 0, 1000),
                _integer(data["clean_mineral_modifier"], -1000, 1000),
                _integer(data["council_level"], -1000, 1000),
                _integer(data["pending"], -1000, 1000),
                _integer(data["progress"], -1000, 1000),
                _integer(data["step"], -1000, 1000),
                _integer(data["threshold"], -1000, 1000),
            ]
        elif op == "council":
            _fields(data, {
                "operation", "action", "prior_count", "previous_turn", "turn",
                "magnitude", "council_level", "pending", "progress", "step", "threshold",
            })
            operation = "climate_council"
            values = [
                _integer(data["action"], 0, 16),
                _integer(data["prior_count"], 0, 1000),
                _integer(data["previous_turn"], -10000, 10000),
                _integer(data["turn"], 0, 10000),
                _integer(data["magnitude"], 0, 1000),
                _integer(data["council_level"], -1000, 1000),
                _integer(data["pending"], -1000, 1000),
                _integer(data["progress"], -1000, 1000),
                _integer(data["step"], -1000, 1000),
                _integer(data["threshold"], -1000, 1000),
            ]
        elif op == "schedule":
            _fields(data, {"operation", "pending", "progress", "sea_level", "step", "threshold"})
            operation = "climate_schedule"
            values = [
                _integer(data["pending"], -1000, 1000),
                _integer(data["progress"], -1000, 1000),
                _integer(data["sea_level"], -1000, 1000),
                _integer(data["step"], -1000, 1000),
                _integer(data["threshold"], -1000, 1000),
            ]
        elif op == "shoreline":
            _fields(data, {
                "operation", "old_band", "climate_low_bits", "contour", "sea_level", "items",
            })
            operation = "climate_shoreline"
            values = [
                _integer(data["old_band"], 0, 7),
                _integer(data["climate_low_bits"], 0, 255),
                _integer(data["contour"], -1000, 1000),
                _integer(data["sea_level"], -1000, 1000),
                _uint32(data["items"]),
            ]
        elif op == "spawn":
            _fields(data, {
                "operation", "slot", "x", "y", "region", "region_bases",
                "occupant_flags", "occupant_slot", "population", "prior_spawns",
                "clean_mineral_modifier", "expansion", "random_draw", "vehicle_count",
            })
            operation = "climate_spawn"
            values = [
                _integer(data["slot"], 0, 7),
                _integer(data["x"], 0, 512),
                _integer(data["y"], 0, 512),
                _integer(data["region"], 0, 255),
                _integer(data["region_bases"], 0, 1000),
                _integer(data["occupant_flags"], 0, 1000),
                _integer(data["occupant_slot"], 0, 7),
                _integer(data["population"], 0, 127),
                _integer(data["prior_spawns"], 0, 1000),
                _integer(data["clean_mineral_modifier"], -1000, 1000),
                _integer(data["expansion"], 0, 1),
                _integer(data["random_draw"], 0, 32767),
                _integer(data["vehicle_count"], 0, 4096),
            ]
        elif op == "pearls":
            _fields(data, {
                "operation", "defeated_owner", "killer_owner", "recipient",
                "prototype", "turn", "life_flags", "life_state_bit",
                "prior_tally", "planet", "credits", "apply_credit",
            })
            operation = "climate_pearls"
            values = [
                _integer(data["defeated_owner"], 0, 7),
                _integer(data["killer_owner"], 0, 7),
                _integer(data["recipient"], 0, 7),
                _integer(data["prototype"], 0, 511),
                _integer(data["turn"], 0, 10000),
                _integer(data["life_flags"], 0, 255),
                _integer(data["life_state_bit"], 0, 1),
                _integer(data["prior_tally"], 0, 100000),
                _integer(data["planet"], -16, 16),
                _integer(data["credits"], -100000, 1000000),
                _integer(data["apply_credit"], 0, 1),
            ]
        else:
            raise ProtocolError(f"unknown climate operation: {op!r}")

    elif algorithm == "planet_events.pods.v1":
        query = data.get("query")
        if query == "monolith":
            _fields(data, {
                "query", "weapon_rating", "morale", "social_morale", "faction_morale",
                "morale_immunity", "home_base", "creche", "brood_pit", "riot", "upgraded",
            })
            operation = "pods_monolith"
            values = [
                _integer(data["weapon_rating"], -16, 64),
                _integer(data["morale"], 0, 10),
                _integer(data["social_morale"], -16, 16),
                _integer(data["faction_morale"], -16, 16),
                _boolean(data["morale_immunity"]),
                _boolean(data["home_base"]),
                _boolean(data["creche"]),
                _boolean(data["brood_pit"]),
                _boolean(data["riot"]),
                _boolean(data["upgraded"]),
            ]
        elif query == "artifact_pod":
            _fields(data, {
                "query", "owner", "ocean", "no_artifacts", "artifact_objective",
                "active_artifacts", "pod_awards", "artifact_explorer", "bases",
            })
            bases = data["bases"]
            if not isinstance(bases, list) or len(bases) > 64:
                raise ProtocolError("expected 0..64 bases for artifact_pod")
            base_vals = []
            for entry in bases:
                if not isinstance(entry, list) or len(entry) != 2:
                    raise ProtocolError("expected [owner, linked] base entry")
                base_vals.extend([_integer(entry[0], 0, 7), _boolean(entry[1])])
            operation = "pods_artifact_pod"
            values = [
                _integer(data["owner"], 0, 7),
                _boolean(data["ocean"]),
                _boolean(data["no_artifacts"]),
                _boolean(data["artifact_objective"]),
                _integer(data["active_artifacts"], 0, 1000),
                _integer(data["pod_awards"], 0, 1000),
                _boolean(data["artifact_explorer"]),
                len(bases),
                *base_vals,
            ]
        elif query == "artifact_base":
            _fields(data, {
                "query", "owner", "base", "human", "network_node", "linked",
                "translator_base", "production_id", "minerals", "unit_cost_rows",
            })
            operation = "pods_artifact_base"
            values = [
                _integer(data["owner"], 0, 7),
                _integer(data["base"], 0, 511),
                _boolean(data["human"]),
                _boolean(data["network_node"]),
                _boolean(data["linked"]),
                _integer(data["translator_base"], -1, 511),
                _integer(data["production_id"], -512, 512),
                _integer(data["minerals"], 0, 100000),
                _integer(data["unit_cost_rows"], 0, 1000),
            ]
        elif query == "artifact_study":
            _fields(data, {
                "query", "owner", "base", "enabled", "ownership",
                "expansion", "linked", "player_flags", "seed",
            })
            operation = "pods_artifact_study"
            values = [
                _integer(data["owner"], 0, 7),
                _integer(data["base"], -1, 511),
                _uint32(data["enabled"]),
                _uint32(data["ownership"]),
                _boolean(data["expansion"]),
                _boolean(data["linked"]),
                _uint32(data["player_flags"]),
                _uint32(data["seed"]),
            ]
        elif query == "artifact_leap":
            _fields(data, {
                "query", "prerequisites", "ancestor_owners", "reactor_unlock",
                "weapon_unlock", "available_weapon", "weapon_rating", "faction_rank",
            })
            prereqs = _int_list(data["prerequisites"], 2, -2, 88, "prerequisites")
            operation = "pods_artifact_leap"
            values = [
                prereqs[0],
                prereqs[1],
                _uint32(data["ancestor_owners"]),
                _boolean(data["reactor_unlock"]),
                _boolean(data["weapon_unlock"]),
                _integer(data["available_weapon"], 0, 255),
                _integer(data["weapon_rating"], -1, 255),
                _integer(data["faction_rank"], 0, 7),
            ]
        else:
            raise ProtocolError(f"unknown pods query: {query!r}")

    elif algorithm == "planet_events.game_rules.v1":
        op = data.get("operation")
        if op == "calendar":
            _fields(data, {"operation", "difficulty", "start", "early_end", "late_end", "turn"})
            operation = "rules_calendar"
            values = [
                _integer(data["difficulty"], 0, 5),
                _integer(data["start"], 0, 10000),
                _integer(data["early_end"], 0, 10000),
                _integer(data["late_end"], 0, 10000),
                _integer(data["turn"], -100, 10000),
            ]
        elif op == "rating":
            _fields(data, {
                "operation", "faction", "difficulty", "points", "intense_rivalry",
                "blind_research", "iron_man", "tech_stagnation", "spoils_of_war",
            })
            operation = "rules_rating"
            values = [
                _integer(data["faction"], 0, 7),
                _integer(data["difficulty"], 0, 5),
                _integer(data["points"], -1000000, 1000000),
                _boolean(data["intense_rivalry"]),
                _boolean(data["blind_research"]),
                _boolean(data["iron_man"]),
                _boolean(data["tech_stagnation"]),
                _boolean(data["spoils_of_war"]),
            ]
        elif op == "score":
            _fields(data, {
                "operation", "faction", "difficulty", "points", "native_life",
                "intense_rivalry", "blind_research", "iron_man", "tech_stagnation",
                "spoils_of_war", "scenario", "cheated",
            })
            operation = "rules_score"
            values = [
                _integer(data["faction"], 0, 7),
                _integer(data["difficulty"], 0, 5),
                _integer(data["points"], -1000000, 1000000),
                _integer(data["native_life"], 0, 2),
                _boolean(data["intense_rivalry"]),
                _boolean(data["blind_research"]),
                _boolean(data["iron_man"]),
                _boolean(data["tech_stagnation"]),
                _boolean(data["spoils_of_war"]),
                _boolean(data["scenario"]),
                _boolean(data["cheated"]),
            ]
        elif op == "market":
            _fields(data, {"operation", "buyer", "flat", "credits", "relations", "bases"})
            credits_vals = _int_list(data["credits"], 7, 0, 1000000, "credits")
            rels = data["relations"]
            if not isinstance(rels, list) or len(rels) != 7:
                raise ProtocolError("expected 7 market relations")
            rel_vals = [_enum(r, MARKET_RELATIONS, "market relation") for r in rels]
            bases = data["bases"]
            if not isinstance(bases, list) or len(bases) > 64:
                raise ProtocolError("expected 0..64 market bases")
            base_vals = []
            for b in bases:
                _fields(b, {"owner", "population", "hq"})
                base_vals.extend([
                    _integer(b["owner"], 0, 7),
                    _integer(b["population"], 1, 127),
                    _boolean(b["hq"]),
                ])
            operation = "rules_market"
            values = [
                _integer(data["buyer"], 1, 7),
                _boolean(data["flat"]),
                *credits_vals,
                *rel_vals,
                len(bases),
                *base_vals,
            ]
        elif op == "ballot":
            _fields(data, {"operation", "living", "aliens", "weights", "ballots"})
            weights = _int_list(data["weights"], 7, 0, 10000, "weights")
            ballots = data["ballots"]
            if not isinstance(ballots, list) or len(ballots) != 7:
                raise ProtocolError("expected 7 ballots")
            ballot_vals = [_enum(b, SUPREME_LEADER_VOTES, "ballot vote") for b in ballots]
            operation = "rules_ballot"
            values = [
                _uint32(data["living"]),
                _uint32(data["aliens"]),
                *weights,
                *ballot_vals,
            ]
        elif op == "victory":
            _fields(data, {
                "operation", "living", "player", "pacts", "cooperative",
                "turn", "year", "end", "market_turns", "investments",
            })
            mturns = _int_list(data["market_turns"], 7, -100, 10000, "market_turns")
            invs = _int_list(data["investments"], 7, 0, 1000000, "investments")
            operation = "rules_victory"
            values = [
                _uint32(data["living"]),
                _integer(data["player"], 1, 7),
                _uint32(data["pacts"]),
                _boolean(data["cooperative"]),
                _integer(data["turn"], 0, 10000),
                _integer(data["year"], 0, 10000),
                _integer(data["end"], 0, 10000),
                *mturns,
                *invs,
            ]
        elif op == "transcending":
            _fields(data, {"operation", "voice_site", "bases"})
            bases = data["bases"]
            if not isinstance(bases, list) or len(bases) > 64:
                raise ProtocolError("expected 0..64 transcending bases")
            base_vals = []
            for b in bases:
                _fields(b, {"owner", "production"})
                base_vals.extend([
                    _integer(b["owner"], 0, 7),
                    _integer(b["production"], -512, 512),
                ])
            operation = "rules_transcending"
            values = [
                _integer(data["voice_site"], -1, 511),
                len(bases),
                *base_vals,
            ]
        elif op == "event_clock":
            _fields(data, {
                "operation", "start_year", "turn", "perihelion",
                "sunspots", "dust_cloud", "solar_flares", "base_events",
            })
            base_events = data["base_events"]
            if not isinstance(base_events, list) or len(base_events) > 64:
                raise ProtocolError("expected 0..64 base_events")
            ev_vals = []
            for ev in base_events:
                _fields(ev, {"flags", "turns"})
                ev_vals.extend([
                    _uint32(ev["flags"]),
                    _integer(ev["turns"], -100, 1000),
                ])
            operation = "rules_event_clock"
            values = [
                _integer(data["start_year"], 0, 10000),
                _integer(data["turn"], 0, 10000),
                _boolean(data["perihelion"]),
                _integer(data["sunspots"], -10000, 10000),
                _integer(data["dust_cloud"], -10000, 10000),
                _integer(data["solar_flares"], -100, 100),
                len(base_events),
                *ev_vals,
            ]
        elif op == "event_draw":
            _fields(data, {
                "operation", "upkeep", "bell_curve", "difficulty", "turn",
                "map_seed", "seed", "base_count", "owners", "population", "flags",
            })
            operation = "rules_event_draw"
            values = [
                _boolean(data["upkeep"]),
                _boolean(data["bell_curve"]),
                _integer(data["difficulty"], 0, 5),
                _integer(data["turn"], 0, 10000),
                _uint32(data["map_seed"]),
                _uint32(data["seed"]),
                _integer(data["base_count"], 0, 1000),
                _integer(data["owners"], 1, 7),
                _integer(data["population"], 0, 127),
                _uint32(data["flags"]),
            ]
        else:
            raise ProtocolError(f"unknown game_rules operation: {op!r}")

    elif algorithm == "planet_events.stack_and_sensor.v1":
        op = data.get("operation")
        if op == "sensor":
            _fields(data, {"operation", "x", "y", "flat", "items", "bases"})
            bases = data["bases"]
            if not isinstance(bases, list) or len(bases) > 64:
                raise ProtocolError("expected 0..64 sensor bases")
            base_vals = []
            for b in bases:
                _fields(b, {"x", "y", "survey"})
                base_vals.extend([
                    _integer(b["x"], 0, 512),
                    _integer(b["y"], 0, 512),
                    _boolean(b["survey"]),
                ])
            operation = "stacks_sensor"
            values = [
                _integer(data["x"], 0, 512),
                _integer(data["y"], 0, 512),
                _boolean(data["flat"]),
                _uint32(data["items"]),
                len(bases),
                *base_vals,
            ]
        elif op == "design":
            _fields(data, {
                "operation", "slot", "faction", "active", "obsolete", "tech",
                "prereq_a", "prereq_b", "tech_owners", "triad", "weapon", "armor",
                "ability_bits", "plan", "expansion", "no_colonies", "use_base",
                "base_x", "base_y", "flat", "sea_tiles",
            })
            operation = "stacks_design"
            values = [
                _integer(data["slot"], 0, 511),
                _integer(data["faction"], 0, 7),
                _boolean(data["active"]),
                _uint32(data["obsolete"]),
                _integer(data["tech"], -2, 88),
                _integer(data["prereq_a"], -2, 88),
                _integer(data["prereq_b"], -2, 88),
                _uint32(data["tech_owners"]),
                _integer(data["triad"], 0, 2),
                _integer(data["weapon"], 0, 64),
                _integer(data["armor"], 0, 64),
                _uint32(data["ability_bits"]),
                _integer(data["plan"], 0, 32),
                _boolean(data["expansion"]),
                _boolean(data["no_colonies"]),
                _boolean(data["use_base"]),
                _integer(data["base_x"], 0, 512),
                _integer(data["base_y"], 0, 512),
                _boolean(data["flat"]),
                _uint32(data["sea_tiles"]),
            ]
        elif op == "placement":
            mode = data.get("mode")
            if mode == "availability":
                _fields(data, {
                    "operation", "mode", "action", "land_tech", "sea_tech",
                    "known", "owner", "project_owner", "no_terraform",
                })
                operation = "stacks_availability"
                values = [
                    _integer(data["action"], 0, 32),
                    _integer(data["land_tech"], -2, 88),
                    _integer(data["sea_tech"], -2, 88),
                    _uint32(data["known"]),
                    _integer(data["owner"], 0, 7),
                    _integer(data["project_owner"], -1, 7),
                    _boolean(data["no_terraform"]),
                ]
            elif mode == "site":
                _fields(data, {
                    "operation", "mode", "altitude", "rainfall", "rockiness",
                    "items", "knows_tech", "sensor", "tile_owner", "surround_owner",
                })
                operation = "stacks_site"
                values = [
                    _integer(data["altitude"], 0, 10),
                    _integer(data["rainfall"], 0, 4),
                    _integer(data["rockiness"], 0, 4),
                    _uint32(data["items"]),
                    _boolean(data["knows_tech"]),
                    _enum(data["sensor"], NEARBY_SENSORS, "nearby sensor"),
                    _integer(data["tile_owner"], -1, 7),
                    _integer(data["surround_owner"], -1, 7),
                ]
            else:
                raise ProtocolError(f"unknown placement mode: {mode!r}")
        elif op == "transfer":
            _fields(data, {
                "operation", "units", "source", "destination",
                "source_items", "destination_items", "move", "same_site", "owner_filter",
            })
            units = data["units"]
            if not isinstance(units, list) or not 1 <= len(units) <= 64:
                raise ProtocolError("expected 1..64 units for transfer")
            unit_vals = []
            for u in units:
                _fields(u, {"owner", "design", "morale"})
                unit_vals.extend([
                    _integer(u["owner"], 0, 7),
                    _integer(u["design"], 0, 5),
                    _integer(u["morale"], 0, 6),
                ])
            src = data["source"]
            if not isinstance(src, list) or not 1 <= len(src) <= 64:
                raise ProtocolError("expected 1..64 source stack ids")
            src_vals = [_integer(v, 0, len(units) - 1) for v in src]
            dst = data["destination"]
            if not isinstance(dst, list) or len(dst) > 64:
                raise ProtocolError("expected 0..64 destination stack ids")
            dst_vals = [_integer(v, 0, len(units) - 1) for v in dst]
            operation = "stacks_transfer"
            values = [
                _uint32(data["source_items"]),
                _uint32(data["destination_items"]),
                _integer(data["move"], 0, len(units) - 1),
                _boolean(data["same_site"]),
                _integer(data["owner_filter"], -1, 7),
                len(units),
                *unit_vals,
                len(src_vals),
                *src_vals,
                len(dst_vals),
                *dst_vals,
            ]
        else:
            raise ProtocolError(f"unknown stack_and_sensor operation: {op!r}")

    elif algorithm == "diplomacy.bilateral_treaty_transitions.v1":
        mode = data.get("mode")
        if mode is None:
            _fields(data, {
                "first", "second", "current", "turn", "ambience", "initial", "steps",
            })
            initial = data["initial"]
            if not isinstance(initial, list) or len(initial) != 2:
                raise ProtocolError("expected 2 initial bilateral endpoints")
            init_vals = []
            for ep in initial:
                _fields(ep, {"status", "agenda", "combat", "spoke", "reputation"})
                init_vals.extend([
                    _uint32(ep["status"]),
                    _uint32(ep["agenda"]),
                    _integer(ep["combat"], -1000, 1000),
                    _integer(ep["spoke"], -10000, 10000),
                    _integer(ep["reputation"], -1000, 1000),
                ])
            steps = data["steps"]
            if not isinstance(steps, list) or len(steps) > 32:
                raise ProtocolError("expected 0..32 treaty steps")
            step_vals = []
            for st in steps:
                if not isinstance(st, dict) or "operation" not in st:
                    raise ProtocolError("expected step dict with operation")
                st_op = _enum(st["operation"], TREATY_STEP_OPERATIONS, "treaty step operation")
                if st_op == 4:  # pledge_truce
                    if set(st) == {"operation", "reverse"}:
                        mask = 0
                    else:
                        _fields(st, {"operation", "reverse", "mask"})
                        mask = _uint32(st["mask"])
                else:
                    _fields(st, {"operation", "reverse", "mask"})
                    mask = _uint32(st["mask"])
                step_vals.extend([st_op, mask, _boolean(st["reverse"])])
            operation = "treaty_sequence"
            values = [
                _integer(data["first"], 1, 7),
                _integer(data["second"], 1, 7),
                _integer(data["current"], 1, 7),
                _integer(data["turn"], 0, 10000),
                _integer(data["ambience"], -1000, 1000),
                *init_vals,
                len(steps),
                *step_vals,
            ]
        elif mode == "surrender":
            _fields(data, {
                "mode", "turn", "bases", "might", "military",
                "rival_rank", "rival_status", "rival_agenda", "allies",
            })
            might = _int_list(data["might"], 2, 0, 1000000, "might")
            military = _int_list(data["military"], 2, 0, 1000000, "military")
            operation = "treaty_surrender"
            values = [
                _integer(data["turn"], 0, 10000),
                _integer(data["bases"], 0, 1000),
                *might,
                *military,
                _integer(data["rival_rank"], 0, 16),
                _uint32(data["rival_status"]),
                _uint32(data["rival_agenda"]),
                _integer(data["allies"], 0, 7),
            ]
        elif mode == "intervention":
            _fields(data, {
                "mode", "alive", "humans", "defender", "attacker",
                "current", "to_attacker", "to_defender",
            })
            to_att = _uint32_list(data["to_attacker"], 7, "to_attacker")
            to_def = _uint32_list(data["to_defender"], 7, "to_defender")
            operation = "treaty_intervention"
            values = [
                _uint32(data["alive"]),
                _uint32(data["humans"]),
                _integer(data["defender"], 1, 7),
                _integer(data["attacker"], 1, 7),
                _integer(data["current"], 1, 7),
                *to_att,
                *to_def,
            ]
        elif mode == "escalation":
            _fields(data, {
                "mode", "hostility", "refused", "last_spoke", "player_status", "rival_status",
            })
            operation = "treaty_escalation"
            values = [
                _integer(data["hostility"], -100, 100),
                _boolean(data["refused"]),
                _integer(data["last_spoke"], -10000, 10000),
                _uint32(data["player_status"]),
                _uint32(data["rival_status"]),
            ]
        elif mode == "unmet_commlink":
            _fields(data, {"mode", "first", "second", "alive"})
            operation = "treaty_unmet_commlink"
            values = [
                _integer(data["first"], 1, 7),
                _integer(data["second"], 1, 7),
                _boolean(data["alive"]),
            ]
        elif mode == "contact":
            _fields(data, {
                "mode", "first", "second", "alien_mask", "social_psych_owners",
                "progenitor_psych_owners", "caption_off", "initial_mode", "button",
            })
            operation = "treaty_contact"
            values = [
                _integer(data["first"], 1, 7),
                _integer(data["second"], 1, 7),
                _uint32(data["alien_mask"]),
                _uint32(data["social_psych_owners"]),
                _uint32(data["progenitor_psych_owners"]),
                _boolean(data["caption_off"]),
                _integer(data["initial_mode"], -10, 10),
                _integer(data["button"], 0, 10),
            ]
        else:
            raise ProtocolError(f"unknown bilateral_treaty_transitions mode: {mode!r}")

    elif algorithm == "diplomacy.negotiated_trade.v1":
        mode = data.get("mode")
        if mode == "exchange_gate":
            _fields(data, {
                "mode", "first", "second", "seed", "status",
                "friction", "hostility", "captured", "rival",
            })
            _uint32(data["seed"])
            status = _uint32_list(data["status"], 2, "status")
            operation = "trade_exchange_gate"
            values = [
                _integer(data["first"], 1, 7),
                _integer(data["second"], 1, 7),
                *status,
                _integer(data["friction"], -100, 100),
                _integer(data["hostility"], -100, 100),
                _integer(data["captured"], 0, 100),
                _enum(data["rival"], TRADE_RIVALS, "trade rival"),
            ]
        elif mode == "maps":
            _fields(data, {
                "mode", "first", "second", "seed", "status",
                "friction", "patience", "history", "tiles",
            })
            status = _uint32_list(data["status"], 2, "status")
            history = _uint32_list(data["history"], 2, "history")
            tiles = data["tiles"]
            if not isinstance(tiles, list) or len(tiles) > 64:
                raise ProtocolError("expected 0..64 map trade tiles")
            tile_vals = []
            for t in tiles:
                _fields(t, {"visible", "items", "known"})
                tile_vals.append(_uint32(t["visible"]))
                tile_vals.append(_uint32(t["items"]))
                tile_vals.extend(_uint32_list(t["known"], 7, "tile known"))
            operation = "trade_maps"
            values = [
                _integer(data["first"], 1, 7),
                _integer(data["second"], 1, 7),
                _uint32(data["seed"]),
                *status,
                _integer(data["friction"], -100, 100),
                _integer(data["patience"], -100, 100),
                *history,
                len(tiles),
                *tile_vals,
            ]
        elif mode == "exchange":
            _fields(data, {"mode", "first", "second", "seed", "turn", "no_trade", "rows"})
            _uint32(data["seed"])
            _integer(data["turn"], 0, 10000)
            rows = data["rows"]
            if not isinstance(rows, list) or len(rows) > 89:
                raise ProtocolError("expected 0..89 exchange rows")
            row_vals = []
            for r in rows:
                _fields(r, {"tech", "owners", "weights"})
                row_vals.append(_integer(r["tech"], 0, 88))
                row_vals.append(_uint32(r["owners"]))
                row_vals.extend(_int_list(r["weights"], 4, 0, 100, "row weights"))
            operation = "trade_exchange"
            values = [
                _integer(data["first"], 1, 7),
                _integer(data["second"], 1, 7),
                _boolean(data["no_trade"]),
                len(rows),
                *row_vals,
            ]
        elif mode == "purchase":
            _fields(data, {
                "mode", "first", "second", "seed", "turn", "counter",
                "offered", "wants", "owners", "weights", "energy",
                "rank", "tech_rank", "status", "high_price", "rival_hostile", "rival",
            })
            weights = _int_list(data["weights"], 4, 0, 100, "weights")
            energy = _int_list(data["energy"], 2, 0, 1000000, "energy")
            _int_list(data["rank"], 2, 0, 100, "rank")
            _int_list(data["tech_rank"], 2, 0, 100, "tech_rank")
            status = _uint32_list(data["status"], 2, "status")
            operation = "trade_purchase"
            values = [
                _integer(data["first"], 1, 7),
                _integer(data["second"], 1, 7),
                _uint32(data["seed"]),
                _integer(data["turn"], 0, 10000),
                _integer(data["counter"], 0, 100),
                _integer(data["offered"], -1, 88),
                _integer(data["wants"], -1, 88),
                _uint32(data["owners"]),
                *weights,
                *energy,
                *status,
                _boolean(data["high_price"]),
                _boolean(data["rival_hostile"]),
                _enum(data["rival"], TRADE_RIVALS, "trade rival"),
            ]
        elif mode == "energy":
            _fields(data, {
                "mode", "first", "second", "seed", "turn", "counter", "choice",
                "patience", "reputation", "status", "energy", "balance", "payment",
                "commerce", "rank", "tech_rank", "rival",
            })
            _integer(data["turn"], 0, 10000)
            status = _uint32_list(data["status"], 2, "status")
            energy = _int_list(data["energy"], 2, 0, 1000000, "energy")
            balance = _int_list(data["balance"], 2, -1000000, 1000000, "balance")
            payment = _int_list(data["payment"], 2, -1000000, 1000000, "payment")
            commerce = _int_list(data["commerce"], 2, -100, 100, "commerce")
            rank = _int_list(data["rank"], 2, 0, 100, "rank")
            tech_rank = _int_list(data["tech_rank"], 2, 0, 100, "tech_rank")
            operation = "trade_energy"
            values = [
                _integer(data["first"], 1, 7),
                _integer(data["second"], 1, 7),
                _uint32(data["seed"]),
                _integer(data["counter"], 0, 100),
                _integer(data["choice"], 0, 10),
                _integer(data["patience"], -100, 100),
                _integer(data["reputation"], -100, 100),
                *status,
                *energy,
                *balance,
                *payment,
                *commerce,
                *rank,
                *tech_rank,
                _enum(data["rival"], TRADE_RIVALS, "trade rival"),
            ]
        else:
            raise ProtocolError(f"unknown negotiated_trade mode: {mode!r}")

    elif algorithm == "probe.field_quote_base_actions_and_theft_scan.v1":
        mode = data.get("mode")
        if mode == "field":
            _fields(data, {
                "mode", "actor", "target", "target_credits", "actor_credits",
                "target_probe", "hq", "flat_map", "punishment_sphere", "net_hack",
                "hunter_seeker", "immune", "encrypted", "air_superiority",
                "enhanced", "stacked", "prototype_cost", "target_kind", "plan",
                "cost_percent",
            })
            hq = data["hq"]
            if hq is None:
                has_hq, hq_x, hq_y = 0, 0, 0
            else:
                coords = _int_list(hq, 2, 0, 512, "hq")
                has_hq, hq_x, hq_y = 1, coords[0], coords[1]
            operation = "probe_field"
            values = [
                _integer(data["actor"], 1, 7),
                _integer(data["target"], 1, 7),
                _integer(data["target_credits"], 0, 1000000),
                _integer(data["actor_credits"], 0, 1000000),
                _integer(data["target_probe"], -16, 16),
                has_hq,
                hq_x,
                hq_y,
                _boolean(data["flat_map"]),
                _boolean(data["punishment_sphere"]),
                _boolean(data["net_hack"]),
                _boolean(data["hunter_seeker"]),
                _boolean(data["immune"]),
                _boolean(data["encrypted"]),
                _boolean(data["air_superiority"]),
                _boolean(data["enhanced"]),
                _boolean(data["stacked"]),
                _integer(data["prototype_cost"], 0, 1000),
                _enum(data["target_kind"], FIELD_TARGET_KINDS, "target_kind"),
                _enum(data["plan"], FIELD_TARGET_PLANS, "plan"),
                _integer(data["cost_percent"], 0, 1000),
            ]
        elif mode == "base_menu":
            _fields(data, {
                "mode", "actor", "target", "headquarters", "infiltrated",
                "steal_enabled", "expansion", "captive_slot", "technologies",
            })
            operation = "probe_base_menu"
            values = [
                _integer(data["actor"], 1, 7),
                _integer(data["target"], 1, 7),
                _boolean(data["headquarters"]),
                _boolean(data["infiltrated"]),
                _boolean(data["steal_enabled"]),
                _boolean(data["expansion"]),
                _integer(data["captive_slot"], -1, 7),
                *_encode_probe_technologies(data["technologies"], 89),
            ]
        elif mode == "theft_scan":
            _fields(data, {"mode", "actor", "target", "rng_seed", "technologies"})
            operation = "probe_theft_scan"
            values = [
                _integer(data["actor"], 1, 7),
                _integer(data["target"], 1, 7),
                _uint32(data["rng_seed"]),
                *_encode_probe_technologies(data["technologies"], 89),
            ]
        else:
            raise ProtocolError(f"unknown probe mode: {mode!r}")

    elif algorithm == "technology.acquisition_and_research.v1":
        op = data.get("operation")
        if op == "grant":
            _fields(data, {
                "operation", "faction", "tech", "owners", "flags", "source",
                "project_owner", "share_owner", "share_threshold", "turn", "researching",
            })
            operation = "tech_grant"
            values = [
                _integer(data["faction"], 1, 7),
                _integer(data["tech"], 0, 88),
                _uint32(data["owners"]),
                _uint32(data["flags"]),
                _integer(data["source"], -10, 7),
                _integer(data["project_owner"], -1, 7),
                _integer(data["share_owner"], -1, 7),
                _integer(data["share_threshold"], 0, 7),
                _integer(data["turn"], 0, 10000),
                _boolean(data["researching"]),
            ]
        elif op == "research":
            _fields(data, {
                "operation", "faction", "starting_labs", "cost", "credit",
                "secrets", "owners", "defer",
            })
            operation = "tech_research"
            values = [
                _integer(data["faction"], 1, 7),
                _integer(data["starting_labs"], -10000, 100000),
                _integer(data["cost"], 0, 100000),
                _integer(data["credit"], -10000, 100000),
                _boolean(data["secrets"]),
                _uint32(data["owners"]),
                _boolean(data["defer"]),
            ]
        elif op == "pick":
            _fields(data, {
                "operation", "faction", "known", "priorities", "rotation", "human", "seed",
            })
            operation = "tech_pick"
            values = [
                _integer(data["faction"], 1, 7),
                _uint32(data["known"]),
                _uint32(data["priorities"]),
                _integer(data["rotation"], -100, 100),
                _boolean(data["human"]),
                _uint32(data["seed"]),
            ]
        elif op == "setup":
            _fields(data, {
                "operation", "faction", "turn", "expansion", "alien",
                "configured_bonus", "initial_owners",
            })
            operation = "tech_setup"
            values = [
                _integer(data["faction"], 1, 7),
                _integer(data["turn"], 0, 10000),
                _boolean(data["expansion"]),
                _boolean(data["alien"]),
                _boolean(data["configured_bonus"]),
                _uint32(data["initial_owners"]),
            ]
        else:
            raise ProtocolError(f"unknown acquisition_and_research operation: {op!r}")

    else:  # diplomacy.council_agenda_votes_and_terms.v1
        mode = data.get("mode")
        if mode == "agenda":
            _fields(data, {
                "mode", "caller", "governor", "proposal", "turn", "interval",
                "last_call", "last_proposal", "diplomatic_victory", "game_done",
                "override", "alien_mask", "known_mask", "populations", "passes",
                "prerequisites",
            })
            pops = _int_list(data["populations"], 7, 0, 10000, "populations")
            passes = _int_list(data["passes"], 11, 0, 1000, "passes")
            prereqs = _int_list(data["prerequisites"], 11, -2, 88, "prerequisites")
            operation = "council_agenda"
            values = [
                _integer(data["caller"], 1, 7),
                _integer(data["governor"], -1, 7),
                _integer(data["proposal"], -1, 10),
                _integer(data["turn"], 0, 10000),
                _integer(data["interval"], 0, 1000),
                _integer(data["last_call"], -100000, 10000),
                _integer(data["last_proposal"], -100000, 10000),
                _boolean(data["diplomatic_victory"]),
                _boolean(data["game_done"]),
                _boolean(data["override"]),
                _uint32(data["alien_mask"]),
                _uint32(data["known_mask"]),
                *pops,
                *passes,
                *prereqs,
            ]
        elif mode == "vote":
            _fields(data, {
                "mode", "caller", "governor", "proposal", "turn", "fight",
                "priorities", "populations", "coast", "commerce", "commitments",
                "relations", "weapon_tech_owners",
            })
            priorities = _int_list(data["priorities"], 4, 0, 10, "priorities")
            pops = _int_list(data["populations"], 7, 0, 10000, "populations")
            coast = _int_list(data["coast"], 7, 0, 10, "coast")
            commerce = _int_list(data["commerce"], 7, 0, 10000, "commerce")
            commitments = _int_list(data["commitments"], 7, -10, 10, "commitments")
            rels = data["relations"]
            if not isinstance(rels, list) or len(rels) != 7:
                raise ProtocolError("expected 7 council relations")
            rel_vals = [_enum(r, COUNCIL_RELATIONS, "council relation") for r in rels]
            weapons = _uint32_list(data["weapon_tech_owners"], 2, "weapon_tech_owners")
            operation = "council_vote"
            values = [
                _integer(data["caller"], 1, 7),
                _integer(data["governor"], -1, 7),
                _integer(data["proposal"], 0, 10),
                _integer(data["turn"], 0, 10000),
                _integer(data["fight"], -10, 10),
                *priorities,
                *pops,
                *coast,
                *commerce,
                *commitments,
                *rel_vals,
                *weapons,
            ]
        elif mode == "purchase":
            _fields(data, {
                "mode", "caller", "seller", "governor", "proposal",
                "requested_vote", "turn", "credits", "fear", "fight",
                "relation", "finance", "populations", "offer_weights",
            })
            finance = _int_list(data["finance"], 4, -100000, 100000, "finance")
            pops = _int_list(data["populations"], 7, 0, 10000, "populations")
            offers = data["offer_weights"]
            if not isinstance(offers, list) or len(offers) > 16:
                raise ProtocolError("expected 0..16 offer_weights entries")
            offer_vals = []
            for row in offers:
                offer_vals.extend(_int_list(row, 4, 0, 100, "offer_weights row"))
            operation = "council_purchase"
            values = [
                _integer(data["caller"], 1, 7),
                _integer(data["seller"], 1, 7),
                _integer(data["governor"], -1, 7),
                _integer(data["proposal"], 0, 10),
                _integer(data["requested_vote"], -3, 7),
                _integer(data["turn"], 0, 10000),
                _integer(data["credits"], 0, 1000000),
                _integer(data["fear"], -100, 100),
                _integer(data["fight"], -10, 10),
                _enum(data["relation"], COUNCIL_RELATIONS, "council relation"),
                *finance,
                *pops,
                len(offers),
                *offer_vals,
            ]
        else:
            raise ProtocolError(f"unknown council mode: {mode!r}")

    return operation + " " + " ".join(str(v) for v in values) + "\n"


def run_cases(cases, target):
    rows = "".join(encode_input(case["algorithm"], case["input"]) for case in cases)
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"candidate-planet-diplomacy-{target}-", dir=build) as temporary:
        executable = Path(temporary) / (
            "candidate_planet_diplomacy.cjs" if target == "wasm" else "candidate_planet_diplomacy"
        )
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler,
            str(DIRECTORY / "candidate_planet_diplomacy.cpp"),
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
            raise ProtocolError(f"Candidate executable returned {len(lines)} lines for {len(cases)} cases")
        return [decode_json(line) for line in lines]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("native", "wasm"), default="native")
    args = parser.parse_args()
    cases = load_request()["cases"]
    supported = [case for case in cases if case["algorithm"] in ALGORITHMS]
    outputs = iter(run_cases(supported, args.target)) if supported else iter(())
    results = []
    for case in cases:
        if case["algorithm"] in ALGORITHMS:
            results.append({"id": case["id"], "status": "ok", "output": next(outputs)})
        else:
            results.append({
                "id": case["id"],
                "status": "unsupported",
                "reason": f"Unknown planet/diplomacy candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-planet-diplomacy",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/ecology/NativeCaptureRules.h",
            "src/game/backend/ecology/ClimateAndBloomRules.h",
            "src/game/backend/event/PodAndArtifactRules.h",
            "src/game/backend/event/GameRulesAndEvents.h",
            "src/game/backend/event/StackSensorPlacementRules.h",
            "src/game/backend/diplomacy/TreatyTransitionRules.h",
            "src/game/backend/diplomacy/NegotiatedTradeRules.h",
            "src/game/backend/espionage/ProbeMissionRules.h",
            "src/game/backend/technology/TechAcquisitionRules.h",
            "src/game/backend/council/CouncilDeepRules.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": (
            "Clean-room C++23 rules for planet events (native capture, climate/bloom, "
            "pods/artifacts, game rules/events, stack/sensor/placement) and deep diplomacy "
            "(bilateral treaties, negotiated trade, probe field/base/theft, tech acquisition, "
            "and planetary council agenda/votes/terms)"
        ),
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Planet/diplomacy candidate adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
