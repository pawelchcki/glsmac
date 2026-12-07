#!/usr/bin/env python3
"""Run clean-room GLSMAC base-lifecycle C++23 rule modules through the probe protocol."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, decode_json, load_request, write_response


ALGORITHMS = (
    "base_lifecycle.orbital_output.v1",
    "base_lifecycle.specialists.v1",
    "base_lifecycle.ranked_commerce.v1",
    "base_lifecycle.capture.v1",
    "base_lifecycle.growth_and_upkeep.v1",
    "base.nutrient_growth_decision.v1",
    "base.facility_upkeep.v1",
    "unit.base_production_quote.v1",
)

ORBITAL_PROJECT_HOSTS = {
    "unbuilt": 0,
    "local": 1,
    "elsewhere": 2,
    "foreign": 3,
}

SPECIALIST_ROLES = {
    "technician": 0,
    "doctor": 1,
    "librarian": 2,
    "engineer": 3,
    "empath": 4,
    "thinker": 5,
    "transcend": 6,
}

SPECIALIST_TECH_BITS = {
    10: 1 << 0,
    32: 1 << 1,
    41: 1 << 2,
    47: 1 << 3,
    64: 1 << 4,
}

DIPLOMATIC_STATUS = {
    "none": 0,
    "truce": 1,
    "treaty": 2,
    "pact": 3,
    "pact_bit_only": 4,
    "vendetta": 5,
}

CAPTURE_OBJECTIVES = {
    "none": 0,
    "marked_base": 1,
    "all_bases": 2,
    "project_bases": 3,
}

GROWTH_PROJECT_HOSTS = {
    "unbuilt": 0,
    "own": 1,
    "rival": 2,
}

DECISION_PROJECT_SITES = {
    "absent": 0,
    "local": 1,
    "own_elsewhere": 2,
    "foreign": 3,
}

MOOD_STATES = {
    "ordinary": 0,
    "golden_age": 1,
    "riot": 2,
}

UPKEEP_BONUS_KINDS = {
    "starting_facility": 0,
    "free_facility": 1,
}

UPKEEP_PROJECT_SITES = {
    "absent": 0,
    "ours": 1,
    "foreign": 2,
}

AVAIL_PREREQUISITES = {
    "none": 0,
    "known": 1,
    "unowned": 2,
    "disabled": 3,
}

AVAIL_SITES = {
    "inland": 0,
    "coast": 1,
    "ocean": 2,
    "lake": 3,
}

AVAIL_PROJECTS = {
    "none": 0,
    "human_genome": 1,
    "command_nexus": 2,
    "citizens_defense_force": 3,
    "virtual_world": 4,
    "planetary_transit_system": 5,
    "telepathic_matrix": 6,
    "maritime_control_center": 7,
    "planetary_energy_grid": 8,
    "cyborg_factory": 9,
    "space_elevator": 10,
    "singularity_inductor": 11,
    "cloudbase_academy": 12,
}

AVAIL_HOSTS = {
    "absent": 0,
    "own": 1,
    "rival": 2,
}

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent.parent


def _fields(data, required):
    if not isinstance(data, dict) or set(data) != set(required):
        raise ProtocolError(f"expected input fields {sorted(required)}")


def _integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ProtocolError(f"expected integer in [{minimum}, {maximum}]")
    return value


def _boolean(value):
    if type(value) is not bool:
        raise ProtocolError("expected boolean")
    return int(value)


def _enum(value, mapping, label):
    if not isinstance(value, str) or value not in mapping:
        raise ProtocolError(f"unknown {label}: {value!r}")
    return mapping[value]


def encode_input(algorithm, data):
    """Validate the full JSON contract before encoding integers for C++."""
    if algorithm not in ALGORITHMS:
        raise ProtocolError(f"unsupported algorithm: {algorithm}")

    if algorithm == "base_lifecycle.orbital_output.v1":
        _fields(data, {
            "owner", "base_slot", "population", "aerospace_complex",
            "space_elevator", "cloudbase_academy", "satellites",
        })
        satellites = data["satellites"]
        _fields(satellites, {"nutrient", "mineral", "energy", "defense"})
        operation = "orbital_output"
        values = [
            _integer(data["owner"], 1, 7),
            _integer(data["base_slot"], 0, 7),
            _integer(data["population"], 1, 127),
            _boolean(data["aerospace_complex"]),
            _enum(data["space_elevator"], ORBITAL_PROJECT_HOSTS, "space_elevator host"),
            _enum(data["cloudbase_academy"], ORBITAL_PROJECT_HOSTS, "cloudbase_academy host"),
            _integer(satellites["nutrient"], 0, 1024),
            _integer(satellites["mineral"], 0, 1024),
            _integer(satellites["energy"], 0, 1024),
            _integer(satellites["defense"], 0, 1024),
        ]

    elif algorithm == "base_lifecycle.specialists.v1":
        _fields(data, {
            "known_techs", "population", "minimum_size", "jobs",
            "overflow", "difficulty", "social_talent", "edited_slot",
        })
        techs = data["known_techs"]
        if not isinstance(techs, list):
            raise ProtocolError("expected list for known_techs")
        tech_mask = 0
        seen_techs = set()
        for tech in techs:
            if type(tech) is not int or tech not in SPECIALIST_TECH_BITS:
                raise ProtocolError(f"unknown specialist tech id: {tech!r}")
            if tech in seen_techs:
                raise ProtocolError(f"duplicate specialist tech id: {tech!r}")
            seen_techs.add(tech)
            tech_mask |= SPECIALIST_TECH_BITS[tech]

        jobs = data["jobs"]
        if not isinstance(jobs, list) or len(jobs) > 16:
            raise ProtocolError("expected 0..16 specialist jobs")
        job_codes = [_enum(role, SPECIALIST_ROLES, "specialist role") for role in jobs]

        edited = data["edited_slot"]
        if edited is None:
            has_edited, edited_slot = 0, 0
        else:
            has_edited = 1
            edited_slot = _integer(edited, 0, 126)

        operation = "specialists"
        values = [
            tech_mask,
            _integer(data["population"], 1, 127),
            _integer(data["minimum_size"], 1, 16),
            _integer(data["overflow"], 0, 127),
            _integer(data["difficulty"], 0, 5),
            _integer(data["social_talent"], -8, 8),
            has_edited,
            edited_slot,
            len(job_codes),
            *job_codes,
        ]

    elif algorithm == "base_lifecycle.ranked_commerce.v1":
        _fields(data, {
            "bases", "current_base", "convoy_energy", "commerce_tech_count",
            "factions", "relations", "governor", "trade_passes",
            "trade_repeals", "empath_guild_base", "planetary_energy_grid_base",
        })
        bases = data["bases"]
        if not isinstance(bases, list) or not 1 <= len(bases) <= 32:
            raise ProtocolError("expected 1..32 bases")
        base_values = []
        for entry in bases:
            if not isinstance(entry, list) or len(entry) != 2:
                raise ProtocolError("expected [owner, gross_energy] base entry")
            base_values.extend([
                _integer(entry[0], 1, 7),
                _integer(entry[1], 0, 16384),
            ])
        current_base = _integer(data["current_base"], 0, len(bases) - 1)

        factions = data["factions"]
        if not isinstance(factions, list) or not 1 <= len(factions) <= 7:
            raise ProtocolError("expected 1..7 factions")
        seen_slots = set()
        faction_values = []
        for fac in factions:
            _fields(fac, {
                "slot", "rule_commerce", "pending_economy",
                "owned_commerce_techs", "sanction_turns", "alien",
            })
            slot = _integer(fac["slot"], 1, 7)
            if slot in seen_slots:
                raise ProtocolError(f"duplicate faction slot: {slot}")
            seen_slots.add(slot)
            faction_values.extend([
                slot,
                _integer(fac["rule_commerce"], 0, 10),
                _integer(fac["pending_economy"], -8, 10),
                _integer(fac["owned_commerce_techs"], 0, 8),
                _integer(fac["sanction_turns"], 0, 100),
                _boolean(fac["alien"]),
            ])

        relations = data["relations"]
        if not isinstance(relations, list) or len(relations) > 6:
            raise ProtocolError("expected 0..6 relations")
        seen_peers = set()
        rel_values = []
        for rel in relations:
            _fields(rel, {"peer", "forward", "reverse", "atrocity_victim"})
            peer = _integer(rel["peer"], 1, 7)
            if peer in seen_peers:
                raise ProtocolError(f"duplicate relation peer: {peer}")
            seen_peers.add(peer)
            rel_values.extend([
                peer,
                _enum(rel["forward"], DIPLOMATIC_STATUS, "forward relation"),
                _enum(rel["reverse"], DIPLOMATIC_STATUS, "reverse relation"),
                _boolean(rel["atrocity_victim"]),
            ])

        operation = "ranked_commerce"
        values = [
            current_base,
            _integer(data["convoy_energy"], 0, 1024),
            _integer(data["commerce_tech_count"], 0, 8),
            _integer(data["governor"], -1, 7),
            _integer(data["trade_passes"], 0, 16),
            _integer(data["trade_repeals"], 0, 16),
            _integer(data["empath_guild_base"], -1, 31),
            _integer(data["planetary_energy_grid_base"], -1, 31),
            len(bases),
            *base_values,
            len(factions),
            *faction_values,
            len(relations),
            *rel_values,
        ]

    elif algorithm == "base_lifecycle.capture.v1":
        _fields(data, {
            "population", "other_base_pops", "defender_credits", "captor_credits",
            "market_reserve", "market_deadline", "facilities", "rng_seed",
            "visible", "probe", "recapture", "objective", "host_project",
            "protected_home", "shared_techs", "defender_only_techs",
            "spoils_of_war", "faction_techsteal", "follow_acquisition",
        })
        other_pops = data["other_base_pops"]
        if not isinstance(other_pops, list) or len(other_pops) > 2:
            raise ProtocolError("expected 0..2 other_base_pops")
        other_values = [_integer(pop, 1, 127) for pop in other_pops]

        facilities = data["facilities"]
        if not isinstance(facilities, list) or len(facilities) > 41:
            raise ProtocolError("expected 0..41 facilities")
        fac_values = []
        prev_fid = 0
        for fid in facilities:
            val = _integer(fid, 1, 41)
            if val <= prev_fid:
                raise ProtocolError("capture facilities must be strictly ascending")
            prev_fid = val
            fac_values.append(val)

        operation = "capture"
        values = [
            _integer(data["population"], 1, 127),
            _integer(data["defender_credits"], -100000, 100000),
            _integer(data["captor_credits"], 0, 1000000),
            _integer(data["market_reserve"], 0, 100000),
            _integer(data["market_deadline"], 0, 1000),
            _integer(data["rng_seed"], 0, 4294967295),
            _boolean(data["visible"]),
            _boolean(data["probe"]),
            _boolean(data["recapture"]),
            _enum(data["objective"], CAPTURE_OBJECTIVES, "capture objective"),
            _boolean(data["host_project"]),
            _boolean(data["protected_home"]),
            _integer(data["shared_techs"], 0, 64),
            _integer(data["defender_only_techs"], 0, 64),
            _boolean(data["spoils_of_war"]),
            _boolean(data["faction_techsteal"]),
            _boolean(data["follow_acquisition"]),
            len(other_values),
            *other_values,
            len(fac_values),
            *fac_values,
        ]

    elif algorithm == "base_lifecycle.growth_and_upkeep.v1":
        if not isinstance(data, dict) or "operation" not in data:
            raise ProtocolError("expected growth_and_upkeep dict with 'operation'")
        op = data["operation"]
        if op == "growth":
            _fields(data, {
                "operation", "social_growth", "creche", "golden_age",
                "hab_complex", "hab_dome", "objective", "cloning_vats",
                "population", "nutrient_storage", "nutrient_intake",
            })
            operation = "growth_lifecycle"
            values = [
                _integer(data["social_growth"], -8, 10),
                _boolean(data["creche"]),
                _boolean(data["golden_age"]),
                _boolean(data["hab_complex"]),
                _boolean(data["hab_dome"]),
                _boolean(data["objective"]),
                _enum(data["cloning_vats"], GROWTH_PROJECT_HOSTS, "cloning_vats host"),
                _integer(data["population"], 1, 127),
                _integer(data["nutrient_storage"], -1000, 4096),
                _integer(data["nutrient_intake"], 0, 1024),
            ]
        elif op == "happiness":
            _fields(data, {
                "operation", "population", "talents", "drones",
                "prior_age", "prior_riot", "staple_turns", "telepathic_matrix",
            })
            pop = _integer(data["population"], 1, 127)
            operation = "happiness"
            values = [
                pop,
                _integer(data["talents"], 0, pop),
                _integer(data["drones"], 0, pop),
                _boolean(data["prior_age"]),
                _boolean(data["prior_riot"]),
                _integer(data["staple_turns"], 0, 100),
                _enum(data["telepathic_matrix"], GROWTH_PROJECT_HOSTS, "telepathic_matrix host"),
            ]
        elif op == "stockpile":
            _fields(data, {
                "operation", "mineral_surplus", "prior_economy",
                "queued", "was_queued", "energy_grid",
            })
            operation = "stockpile"
            values = [
                _integer(data["mineral_surplus"], -1024, 4096),
                _integer(data["prior_economy"], 0, 4096),
                _boolean(data["queued"]),
                _boolean(data["was_queued"]),
                _enum(data["energy_grid"], GROWTH_PROJECT_HOSTS, "energy_grid host"),
            ]
        elif op == "colony":
            _fields(data, {
                "operation", "population", "difficulty",
                "nutrient_storage", "objective", "colony_plan",
            })
            operation = "colony"
            values = [
                _integer(data["population"], 1, 127),
                _integer(data["difficulty"], 0, 5),
                _integer(data["nutrient_storage"], -1000, 4096),
                _boolean(data["objective"]),
                _boolean(data["colony_plan"]),
            ]
        else:
            raise ProtocolError(f"unknown growth_and_upkeep operation: {op!r}")

    elif algorithm == "base.nutrient_growth_decision.v1":
        _fields(data, {
            "population", "hab_complex", "habitation_dome", "hab_limit",
            "dome_limit", "population_rule", "ascetic_virtues", "cloning_vats",
            "creche", "growth", "state", "intake", "stock",
        })
        operation = "nutrient_growth_decision"
        values = [
            _integer(data["population"], 1, 127),
            _boolean(data["hab_complex"]),
            _boolean(data["habitation_dome"]),
            _integer(data["hab_limit"], 1, 32),
            _integer(data["dome_limit"], 1, 64),
            _integer(data["population_rule"], -8, 8),
            _enum(data["ascetic_virtues"], DECISION_PROJECT_SITES, "ascetic_virtues site"),
            _enum(data["cloning_vats"], DECISION_PROJECT_SITES, "cloning_vats site"),
            _boolean(data["creche"]),
            _integer(data["growth"], -8, 10),
            _enum(data["state"], MOOD_STATES, "base mood state"),
            _integer(data["intake"], 0, 1024),
            _integer(data["stock"], -1000, 4096),
        ]

    elif algorithm == "base.facility_upkeep.v1":
        if not isinstance(data, dict):
            raise ProtocolError("expected dict for base.facility_upkeep.v1")
        if "query" in data:
            if data["query"] != "availability":
                raise ProtocolError(f"unknown facility_upkeep query: {data['query']!r}")
            _fields(data, {
                "query", "facility", "prerequisite", "installed", "queue",
                "queue_count", "site", "expansion", "alien", "project", "host",
            })
            installed = data["installed"]
            if not isinstance(installed, list) or len(installed) > 8:
                raise ProtocolError("expected 0..8 installed facilities")
            inst_values = [_integer(fid, 1, 41) for fid in installed]

            queue = data["queue"]
            if not isinstance(queue, list) or len(queue) > 8:
                raise ProtocolError("expected 0..8 queued facilities")
            queue_values = [_integer(fid, 1, 41) for fid in queue]
            queue_count = _integer(data["queue_count"], 0, len(queue_values))

            operation = "facility_availability"
            values = [
                _integer(data["facility"], 1, 41),
                _enum(data["prerequisite"], AVAIL_PREREQUISITES, "prerequisite"),
                _enum(data["site"], AVAIL_SITES, "site"),
                _boolean(data["expansion"]),
                _boolean(data["alien"]),
                _enum(data["project"], AVAIL_PROJECTS, "project"),
                _enum(data["host"], AVAIL_HOSTS, "host"),
                queue_count,
                len(inst_values),
                *inst_values,
                len(queue_values),
                *queue_values,
            ]
        else:
            _fields(data, {
                "owner", "base_id", "facilities", "bonuses", "has_prerequisite",
                "best_reactor", "difficulty", "project", "carry", "credits",
                "current_item", "industry",
            })
            facilities = data["facilities"]
            if not isinstance(facilities, list) or len(facilities) > 8:
                raise ProtocolError("expected 0..8 upkeep facilities")
            fac_values = []
            prev_fid = 0
            for fac in facilities:
                _fields(fac, {"id", "upkeep", "cost_rows"})
                fid = _integer(fac["id"], 1, 41)
                if fid <= prev_fid:
                    raise ProtocolError("upkeep facilities must be strictly ascending")
                prev_fid = fid
                fac_values.extend([
                    fid,
                    _integer(fac["upkeep"], 0, 16),
                    _integer(fac["cost_rows"], 1, 64),
                ])

            bonuses = data["bonuses"]
            if not isinstance(bonuses, list) or len(bonuses) > 8:
                raise ProtocolError("expected 0..8 bonuses")
            bonus_values = []
            for bonus in bonuses:
                _fields(bonus, {"kind", "facility"})
                bonus_values.extend([
                    _enum(bonus["kind"], UPKEEP_BONUS_KINDS, "bonus kind"),
                    _integer(bonus["facility"], 1, 41),
                ])

            operation = "facility_upkeep"
            values = [
                _integer(data["owner"], 1, 7),
                _integer(data["base_id"], 0, 7),
                _boolean(data["has_prerequisite"]),
                _integer(data["best_reactor"], 1, 4),
                _integer(data["difficulty"], 0, 5),
                _enum(data["project"], UPKEEP_PROJECT_SITES, "upkeep project site"),
                _boolean(data["carry"]),
                _integer(data["credits"], 0, 1000),
                _integer(data["current_item"], -41, 63),
                _integer(data["industry"], -3, 5),
                len(facilities),
                *fac_values,
                len(bonuses),
                *bonus_values,
            ]

    else:  # unit.base_production_quote.v1
        if not isinstance(data, dict) or "unit_id" not in data:
            raise ProtocolError("expected dict with unit_id")
        unit_id = _integer(data["unit_id"], 0, 511)
        if unit_id < 64:
            _fields(data, {"unit_id", "base_id", "stored_rows", "plan", "offense", "brood_pit"})
            prototyped = 0
            free_prototypes = 0
            skunkworks = 0
            difficulty = 0
            triad = 0
            reactor = 1
            component_cost = 1
            surcharge_percent = 50
        else:
            _fields(data, {
                "unit_id", "base_id", "stored_rows", "plan", "offense", "brood_pit",
                "prototyped", "free_prototypes", "skunkworks", "difficulty",
                "triad", "reactor", "component_cost", "surcharge_percent",
            })
            prototyped = _boolean(data["prototyped"])
            free_prototypes = _boolean(data["free_prototypes"])
            skunkworks = _boolean(data["skunkworks"])
            difficulty = _integer(data["difficulty"], 0, 5)
            triad = _integer(data["triad"], 0, 2)
            reactor = _integer(data["reactor"], 1, 4)
            component_cost = _integer(data["component_cost"], 1, 32)
            surcharge_percent = _integer(data["surcharge_percent"], 0, 200)

        operation = "production_quote"
        values = [
            unit_id,
            _integer(data["base_id"], 0, 7),
            _integer(data["stored_rows"], 0, 255),
            _integer(data["plan"], 0, 14),
            _integer(data["offense"], -1, 16),
            _boolean(data["brood_pit"]),
            prototyped,
            free_prototypes,
            skunkworks,
            difficulty,
            triad,
            reactor,
            component_cost,
            surcharge_percent,
        ]

    return operation + " " + " ".join(str(v) for v in values) + "\n"


def run_cases(cases, target):
    rows = "".join(encode_input(case["algorithm"], case["input"]) for case in cases)
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"candidate-base-lifecycle-{target}-", dir=build) as temporary:
        executable = Path(temporary) / (
            "candidate_base_lifecycle.cjs" if target == "wasm" else "candidate_base_lifecycle"
        )
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler,
            str(DIRECTORY / "candidate_base_lifecycle.cpp"),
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
                "reason": f"Unknown base-lifecycle candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-base-lifecycle",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/base/OrbitalOutputRules.h",
            "src/game/backend/base/SpecialistRules.h",
            "src/game/backend/base/CommerceRules.h",
            "src/game/backend/base/BaseCaptureRules.h",
            "src/game/backend/base/BaseGrowthLifecycleRules.h",
            "src/game/backend/base/FacilityUpkeepRules.h",
            "src/game/backend/base/BaseProductionQuoteRules.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": (
            "Clean-room C++23 base lifecycle rules for orbital output, specialists, "
            "ranked commerce, base capture, growth/upkeep/happiness/stockpile/colony, "
            "nutrient growth decisions, facility upkeep/availability, and base production quotes"
        ),
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Base-lifecycle candidate adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
