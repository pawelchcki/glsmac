#!/usr/bin/env python3
"""Run GLSMAC world, terraforming, design/upgrade, movement, mobility and repair rule helpers through the probe protocol."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, load_request, write_response


ALGORITHMS = (
    "world.tile_yields.v1",
    "world.former_work_estimate.v1",
    "world.elevation_fee.v1",
    "unit.prototype_ability_cost.v1",
    "unit.upgrade_energy_quote.v1",
    "world.movement_step_cost.v1",
    "unit.mobility_capacity_range.v1",
    "units_facilities.repair.v1",
)
ALGORITHM_SET = set(ALGORITHMS)

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent.parent

TILE_SURFACES = {
    "bare": 0,
    "fungus": 1,
    "monolith": 2,
    "base": 3,
    "road": 4,
    "farm": 5,
    "mine": 6,
    "road-mine": 7,
    "farm-mine": 8,
    "road-farm-mine": 9,
    "solar": 10,
    "farm-solar": 11,
    "forest": 12,
    "farm-soil": 13,
    "farm-condenser": 14,
    "farm-soil-condenser": 15,
    "borehole": 16,
    "mirror": 17,
    "kelp": 18,
    "platform": 19,
    "tidal": 20,
    "kelp-platform": 21,
    "kelp-tidal": 22,
}

TILE_BONUSES = {
    "none": 0,
    "nutrient": 1,
    "mineral": 2,
    "energy": 3,
}

TILE_LANDMARKS = {
    "none": 0,
    "crater": 1,
    "volcano": 2,
    "jungle": 3,
    "uranium": 4,
    "sargasso": 5,
    "ruins": 6,
    "dunes": 7,
    "freshwater": 8,
    "mesa": 9,
    "canyon": 10,
    "geothermal": 11,
    "ridge": 12,
    "borehole-cluster": 13,
    "nexus": 14,
    "unity": 15,
    "fossil": 16,
}

TILE_FACILITIES = {
    "none": 0,
    "hq": 1,
    "tanks": 2,
    "hq-tanks": 3,
    "forest": 4,
    "sea": 5,
}

FORMER_ITEMS = {"farm", "road", "river", "forest", "fungus"}
MOVEMENT_ITEMS = {"base", "road", "tube", "fungus", "river", "forest"}
MOVEMENT_STEPS = {"diagonal": True, "seam": True, "east": False, "north": False}

SPEED_ABILITIES = {"air_superiority", "antigrav", "fuel_nanocells", "heavy_transport", "slow"}
TRANSPORT_ABILITIES = {"heavy_transport", "slow"}

FUEL_SITES = {
    "open": 0,
    "escort": 1,
    "base": 2,
    "airbase": 3,
    "carrier": 4,
}
FUEL_UPKEEP_CHECKPOINTS = ("next_vehicle", "incremented_before_return", "before_vehicle_destruction")
FUEL_ARRIVAL_CHECKPOINTS = ("refuelled_before_skip", "before_home_order", "continue_order")

REPAIR_UNITS = {
    "land": 0,
    "sea": 1,
    "air": 2,
    "colony": 3,
    "worms": 4,
    "isle": 5,
    "locusts": 6,
    "ogre1": 7,
    "ogre2": 8,
    "ogre3": 9,
}
REPAIR_SITES = {
    "open": 0,
    "fungus": 1,
    "deep_fungus": 2,
    "bunker": 3,
    "airbase": 4,
    "monolith": 5,
    "base": 6,
    "rioting_base": 7,
}
REPAIR_FACILITIES = {
    "none": 0,
    "command_center": 1,
    "naval_yard": 2,
    "aerospace_complex": 3,
    "bioenhancement_center": 4,
    "biology_lab": 5,
    "brood_pit": 6,
    "centauri_preserve": 7,
    "temple_of_planet": 8,
}
REPAIR_PROJECTS = {
    "none": 0,
    "cloudbase_academy": 1,
    "command_nexus": 2,
    "cyborg_factory": 3,
    "maritime_control_center": 4,
    "nano_factory": 5,
    "pholus_mutagen": 6,
    "voice_of_planet": 7,
    "xenoempathy_dome": 8,
}
PROJECT_HOSTS = {
    "absent": 0,
    "own": 1,
    "rival": 2,
}
MONOLITH_CHECKPOINTS = ("encounter_exit", "before_unit_skip", "before_upgrade")


def fields(data, required):
    if not isinstance(data, dict) or set(data) != set(required):
        raise ProtocolError(f"expected input fields {sorted(required)}")


def integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ProtocolError(f"expected integer in [{minimum}, {maximum}]")
    return value


def boolean(value):
    if type(value) is not bool:
        raise ProtocolError("expected boolean flag")
    return value


def optional_faction(value, minimum=1, maximum=7):
    if value is None:
        return -1
    return integer(value, minimum, maximum)


def enum_value(value, mapping, label):
    if not isinstance(value, str) or value not in mapping:
        raise ProtocolError(f"invalid {label}: {value!r}")
    return mapping[value]


def unique_string_set(value, allowed, label, require_sorted=False):
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ProtocolError(f"expected list of strings for {label}")
    if len(set(value)) != len(value):
        raise ProtocolError(f"duplicate entry in {label}")
    if require_sorted and value != sorted(value):
        raise ProtocolError(f"{label} must be sorted")
    invalid = set(value) - allowed
    if invalid:
        raise ProtocolError(f"invalid {label} entries: {sorted(invalid)}")
    return set(value)


def encode_input(algorithm, data):
    """Validate the entire JSON contract before passing integers to native/WASM code."""
    if algorithm == "world.tile_yields.v1":
        fields(data, {
            "altitude", "rainfall", "rockiness", "surface", "bonus", "river",
            "landmark", "landmark_code", "landmark_disabled", "techs",
            "planet", "economy", "facilities", "mirror_neighbors", "manifold_project",
        })
        techs = data["techs"]
        if not isinstance(techs, list):
            raise ProtocolError("expected list of tech ids")
        validated_techs = [integer(t, 0, 88) for t in techs]
        if len(set(validated_techs)) != len(validated_techs):
            raise ProtocolError("duplicate tech id")
        values = [
            integer(data["altitude"], 0, 7),
            integer(data["rainfall"], 0, 2),
            integer(data["rockiness"], 0, 2),
            enum_value(data["surface"], TILE_SURFACES, "surface"),
            enum_value(data["bonus"], TILE_BONUSES, "bonus"),
            int(boolean(data["river"])),
            enum_value(data["landmark"], TILE_LANDMARKS, "landmark"),
            integer(data["landmark_code"], 0, 20),
            int(boolean(data["landmark_disabled"])),
            integer(data["planet"], -10, 10),
            integer(data["economy"], -10, 10),
            enum_value(data["facilities"], TILE_FACILITIES, "facilities"),
            integer(data["mirror_neighbors"], 0, 8),
            int(boolean(data["manifold_project"])),
            len(validated_techs),
            *validated_techs,
        ]
        return "tile_yields", values

    if algorithm == "world.former_work_estimate.v1":
        fields(data, {
            "action", "altitude", "rockiness", "items", "rule_turns",
            "advanced_rule_turns", "moves_spent", "work_done",
            "super_former", "fungicidal", "weather_paradigm", "xenoempathy_dome",
        })
        items = unique_string_set(data["items"], FORMER_ITEMS, "items")
        values = [
            integer(data["action"], 0, 23),
            integer(data["altitude"], 0, 7),
            integer(data["rockiness"], 0, 2),
            int("farm" in items),
            int("road" in items),
            int("river" in items),
            int("forest" in items),
            int("fungus" in items),
            integer(data["rule_turns"], 1, 255),
            integer(data["advanced_rule_turns"], 1, 255),
            int(boolean(data["super_former"])),
            int(boolean(data["fungicidal"])),
            int(boolean(data["weather_paradigm"])),
            int(boolean(data["xenoempathy_dome"])),
            integer(data["moves_spent"], 0, 255),
            integer(data["work_done"], 0, 255),
        ]
        return "former_work", values

    if algorithm == "world.elevation_fee.v1":
        fields(data, {
            "altitude", "bases", "flat_map", "fungus",
            "doctrine_air_known", "discount", "pact",
        })
        bases = data["bases"]
        if not isinstance(bases, list) or len(bases) > 512:
            raise ProtocolError("expected list of at most 512 bases")
        encoded_bases = []
        for base in bases:
            fields(base, {"x", "y", "owner", "population"})
            bx = integer(base["x"], 0, 255)
            by = integer(base["y"], 0, 255)
            if bx % 2 != by % 2:
                raise ProtocolError("base coordinates must have equal parity")
            encoded_bases.extend([
                bx,
                by,
                integer(base["owner"], 0, 7),
                integer(base["population"], 0, 255),
            ])
        values = [
            integer(data["altitude"], 0, 7),
            int(boolean(data["fungus"])),
            int(boolean(data["flat_map"])),
            int(boolean(data["doctrine_air_known"])),
            int(boolean(data["discount"])),
            int(boolean(data["pact"])),
            len(bases),
            *encoded_bases,
        ]
        return "elevation_fee", values

    if algorithm == "unit.prototype_ability_cost.v1":
        fields(data, {"components", "abilities"})
        comp = data["components"]
        fields(comp, {
            "chassis_id", "weapon_id", "armor_id", "triad", "chassis_cost",
            "missile", "offense", "weapon_mode", "weapon_cost", "armor_cost", "reactor",
        })
        integer(comp["chassis_id"], 0, 8)
        integer(comp["weapon_id"], 0, 25)
        integer(comp["armor_id"], 0, 13)
        abilities = data["abilities"]
        if not isinstance(abilities, list) or len(abilities) > 32:
            raise ProtocolError("expected list of at most 32 abilities")
        seen_slots = set()
        encoded_abilities = []
        for ability in abilities:
            fields(ability, {"slot", "cost_code", "land_surcharge"})
            slot = integer(ability["slot"], 0, 31)
            if slot in seen_slots:
                raise ProtocolError("duplicate ability slot")
            seen_slots.add(slot)
            encoded_abilities.extend([
                slot,
                integer(ability["cost_code"], -7, 255),
                int(boolean(ability["land_surcharge"])),
            ])
        values = [
            integer(comp["chassis_cost"], 1, 255),
            integer(comp["triad"], 0, 2),
            int(boolean(comp["missile"])),
            integer(comp["offense"], -1, 127),
            integer(comp["weapon_mode"], 0, 14),
            integer(comp["weapon_cost"], 1, 255),
            integer(comp["armor_cost"], 1, 255),
            integer(comp["reactor"], 1, 4),
            len(abilities),
            *encoded_abilities,
        ]
        return "prototype_ability_cost", values

    if algorithm == "unit.upgrade_energy_quote.v1":
        fields(data, {"faction_id", "nano_factory", "source", "target"})
        faction_id = integer(data["faction_id"], 1, 7)
        nano = data["nano_factory"]
        if nano is None:
            nano_owner = -1
        else:
            fields(nano, {"base_id", "owner"})
            integer(nano["base_id"], 0, 511)
            nano_owner = integer(nano["owner"], 1, 7)
        src = data["source"]
        tgt = data["target"]
        fields(src, {"design_id", "chassis_speed", "weapon_cost", "armor_cost"})
        fields(tgt, {"design_id", "chassis_speed", "weapon_cost", "armor_cost", "stored_rows", "prototyped"})
        values = [
            integer(src["design_id"], 0, 511),
            integer(src["chassis_speed"], 0, 255),
            integer(src["weapon_cost"], 0, 255),
            integer(src["armor_cost"], 0, 255),
            integer(tgt["design_id"], 0, 511),
            integer(tgt["chassis_speed"], 0, 255),
            integer(tgt["weapon_cost"], 0, 255),
            integer(tgt["armor_cost"], 0, 255),
            integer(tgt["stored_rows"], 0, 255),
            int(boolean(tgt["prototyped"])),
            int(nano_owner == faction_id),
        ]
        return "upgrade_energy_quote", values

    if algorithm == "world.movement_step_cost.v1":
        fields(data, {
            "source", "destination", "step", "chassis", "chassis_speed",
            "unit_slot", "offense", "plan", "faction", "planet",
            "xeno_owner", "antigrav", "toggle", "road_rate",
        })
        def encode_tile(tile):
            fields(tile, {"altitude", "rockiness", "items"})
            items = unique_string_set(tile["items"], MOVEMENT_ITEMS, "tile.items")
            return [
                integer(tile["altitude"], 0, 7),
                integer(tile["rockiness"], 0, 2),
                int("base" in items),
                int("road" in items),
                int("tube" in items),
                int("fungus" in items),
                int("river" in items),
                int("forest" in items),
            ]
        is_diag = enum_value(data["step"], MOVEMENT_STEPS, "step")
        values = [
            *encode_tile(data["source"]),
            *encode_tile(data["destination"]),
            int(is_diag),
            integer(data["chassis"], 0, 8),
            integer(data["chassis_speed"], 1, 127),
            integer(data["unit_slot"], 0, 511),
            integer(data["offense"], -1, 127),
            integer(data["plan"], 0, 15),
            integer(data["faction"], 0, 7),
            integer(data["planet"], -10, 10),
            integer(data["xeno_owner"], -1, 7),
            int(boolean(data["antigrav"])),
            int(boolean(data["toggle"])),
            integer(data["road_rate"], 1, 12),
        ]
        return "movement_step_cost", values

    if algorithm == "unit.mobility_capacity_range.v1":
        if not isinstance(data, dict) or "query" not in data:
            raise ProtocolError("expected mobility query field")
        query = data["query"]
        if query == "speed":
            fields(data, {
                "query", "design", "faction", "chassis", "chassis_speed",
                "reactor", "damage", "morale", "road_rate", "abilities",
                "transport_mode", "psi_offense", "cloudbase_owner", "maritime_owner",
            })
            abilities = unique_string_set(data["abilities"], SPEED_ABILITIES, "abilities", require_sorted=True)
            values = [
                integer(data["design"], 0, 511),
                integer(data["faction"], 1, 7),
                integer(data["chassis"], 0, 8),
                integer(data["chassis_speed"], 1, 127),
                integer(data["reactor"], 1, 4),
                integer(data["damage"], 0, 255),
                integer(data["morale"], 0, 6),
                integer(data["road_rate"], 1, 12),
                int("air_superiority" in abilities),
                int("antigrav" in abilities),
                int("fuel_nanocells" in abilities),
                int("heavy_transport" in abilities),
                int("slow" in abilities),
                int(boolean(data["transport_mode"])),
                int(boolean(data["psi_offense"])),
                optional_faction(data["cloudbase_owner"], 1, 7),
                optional_faction(data["maritime_owner"], 1, 7),
            ]
            return "mobility_speed", values
        if query == "transport":
            fields(data, {"query", "chassis", "chassis_cargo", "reactor", "abilities"})
            abilities = unique_string_set(data["abilities"], TRANSPORT_ABILITIES, "abilities", require_sorted=True)
            values = [
                integer(data["chassis"], 0, 8),
                integer(data["chassis_cargo"], 0, 255),
                integer(data["reactor"], 1, 4),
                int("heavy_transport" in abilities),
                int("slow" in abilities),
            ]
            return "mobility_transport", values
        if query == "cargo":
            fields(data, {"query", "design", "stored_capacity", "morale", "psi_offense"})
            values = [
                integer(data["design"], 0, 511),
                integer(data["stored_capacity"], 0, 255),
                integer(data["morale"], 0, 6),
                int(boolean(data["psi_offense"])),
            ]
            return "mobility_cargo", values
        if query == "drop":
            fields(data, {
                "query", "faction", "width", "height", "ordinary_range",
                "orbital_tech", "tech_owners", "elevator_owner",
            })
            width = integer(data["width"], 4, 512)
            if width % 2:
                raise ProtocolError("expected even map width")
            values = [
                integer(data["faction"], 1, 7),
                width,
                integer(data["height"], 2, 512),
                integer(data["ordinary_range"], 1, 500),
                integer(data["orbital_tech"], -2, 88),
                integer(data["tech_owners"], 0, 255),
                optional_faction(data["elevator_owner"], 1, 7),
            ]
            return "mobility_drop", values
        if query == "fuel":
            fields(data, {
                "query", "chassis", "range_turns", "movement_turns",
                "moves_spent", "site", "reactor", "damage",
            })
            values = [
                integer(data["chassis"], 5, 8),
                integer(data["range_turns"], 0, 255),
                integer(data["movement_turns"], 0, 255),
                integer(data["moves_spent"], 0, 255),
                enum_value(data["site"], FUEL_SITES, "site"),
                integer(data["reactor"], 1, 4),
                integer(data["damage"], 0, 255),
            ]
            return "mobility_fuel", values
        raise ProtocolError(f"invalid mobility query: {query!r}")

    if algorithm == "units_facilities.repair.v1":
        if not isinstance(data, dict) or "action" not in data:
            raise ProtocolError("expected repair action field")
        action = data["action"]
        if action == "repair_phase":
            fields(data, {
                "action", "unit", "reactor", "damage", "sentry",
                "site", "friendly", "facility", "project", "host", "moved",
            })
            reactor = integer(data["reactor"], 1, 4)
            values = [
                enum_value(data["unit"], REPAIR_UNITS, "unit"),
                reactor,
                integer(data["damage"], 0, 10 * reactor - 1),
                int(boolean(data["sentry"])),
                enum_value(data["site"], REPAIR_SITES, "site"),
                int(boolean(data["friendly"])),
                enum_value(data["facility"], REPAIR_FACILITIES, "facility"),
                enum_value(data["project"], REPAIR_PROJECTS, "project"),
                enum_value(data["host"], PROJECT_HOSTS, "host"),
                int(boolean(data["moved"])),
            ]
            return "repair_phase", values
        if action == "monolith":
            fields(data, {
                "action", "unit", "reactor", "damage", "sentry",
                "prior_upgrade", "multiplayer_active",
            })
            reactor = integer(data["reactor"], 1, 4)
            values = [
                enum_value(data["unit"], REPAIR_UNITS, "unit"),
                reactor,
                integer(data["damage"], 0, 10 * reactor - 1),
                int(boolean(data["sentry"])),
                int(boolean(data["prior_upgrade"])),
                int(boolean(data["multiplayer_active"])),
            ]
            return "repair_monolith", values
        raise ProtocolError(f"invalid repair action: {action!r}")

    raise ProtocolError(f"unsupported algorithm: {algorithm}")


def parse_int_tokens(line, expected_count):
    parts = line.split()
    if len(parts) != expected_count:
        raise ProtocolError(f"expected {expected_count} tokens, got {len(parts)}")
    try:
        return [int(p) for p in parts]
    except ValueError as error:
        raise ProtocolError(f"invalid integer token in candidate response: {error}") from error


def decode_snapshot(tokens):
    return {
        "damage": tokens[0],
        "flags": tokens[1],
        "iterations": tokens[2],
        "moves_spent": tokens[3],
        "order": tokens[4],
        "owner": tokens[5],
        "state": tokens[6],
    }


def decode_output(op, line):
    if op == "tile_yields":
        t = parse_int_tokens(line, 11)
        return {
            "bonus_type": t[0],
            "fungus_potential": {"nutrients": t[1], "minerals": t[2], "energy": t[3]},
            "yields": {"nutrients": t[4], "minerals": t[5], "energy": t[6]},
            "reduction": {"nutrients": t[7], "minerals": t[8], "energy": t[9]},
            "base_energy_cache": t[10],
        }
    if op == "former_work":
        t = parse_int_tokens(line, 2)
        return {"contribution_points": t[0], "remaining_turns": t[1]}
    if op == "elevation_fee":
        t = parse_int_tokens(line, 2)
        return {"energy_credits": t[0], "final_base_search_distance": t[1]}
    if op == "prototype_ability_cost":
        t = parse_int_tokens(line, 1)
        return {"rows": t[0]}
    if op == "upgrade_energy_quote":
        t = parse_int_tokens(line, 1)
        return {"energy_credits": t[0]}
    if op == "movement_step_cost":
        t = parse_int_tokens(line, 1)
        return {"movement_subunits": t[0]}
    if op == "mobility_speed":
        t = parse_int_tokens(line, 3)
        return {
            "prototype_subunits": t[0],
            "vehicle_subunits": t[1],
            "vehicle_without_elite_subunits": t[2],
        }
    if op == "mobility_transport":
        t = parse_int_tokens(line, 1)
        return {"design_capacity": t[0]}
    if op == "mobility_cargo":
        t = parse_int_tokens(line, 1)
        return {"vehicle_capacity": t[0]}
    if op == "mobility_drop":
        t = parse_int_tokens(line, 1)
        return {"drop_range": t[0]}
    if op == "mobility_fuel":
        t = parse_int_tokens(line, 8)
        if t[0] not in range(len(FUEL_UPKEEP_CHECKPOINTS)) or t[4] not in range(len(FUEL_ARRIVAL_CHECKPOINTS)):
            raise ProtocolError("invalid fuel checkpoint ordinal")
        return {
            "turn_upkeep": {
                "checkpoint": FUEL_UPKEEP_CHECKPOINTS[t[0]],
                "damage": t[1],
                "movement_turns": t[2],
                "state_flags": t[3],
            },
            "order_arrival": {
                "checkpoint": FUEL_ARRIVAL_CHECKPOINTS[t[4]],
                "damage": t[5],
                "movement_turns": t[6],
                "state_flags": t[7],
            },
        }
    if op == "repair_phase":
        t = parse_int_tokens(line, 15)
        return {
            "checkpoint": "before_message_pump",
            "odp_deployed": t[0],
            "unit": decode_snapshot(t[1:8]),
            "rival": decode_snapshot(t[8:15]),
        }
    if op == "repair_monolith":
        t = parse_int_tokens(line, 15)
        if t[0] not in range(len(MONOLITH_CHECKPOINTS)):
            raise ProtocolError("invalid monolith checkpoint ordinal")
        return {
            "checkpoint": MONOLITH_CHECKPOINTS[t[0]],
            "unit": decode_snapshot(t[1:8]),
            "rival": decode_snapshot(t[8:15]),
        }
    raise ProtocolError(f"unknown internal op: {op}")


def run_cases(cases, target):
    encoded = [encode_input(case["algorithm"], case["input"]) for case in cases]
    rows = "".join(
        f"{op} {' '.join(str(v) for v in values)}\n"
        for op, values in encoded
    )
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"world-unit-{target}-", dir=build) as temporary:
        executable = Path(temporary) / ("candidate_world_unit.cjs" if target == "wasm" else "candidate_world_unit")
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler,
            str(DIRECTORY / "candidate_world_unit.cpp"),
            f"-I{ROOT / 'src'}",
            "-std=c++23",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
        ]
        if target == "wasm":
            command.extend(["-sENVIRONMENT=node", "-sEXIT_RUNTIME=1", "-sALLOW_MEMORY_GROWTH=1"])
        command.extend(["-o", str(executable)])
        subprocess.run(command, check=True, stdout=sys.stderr, timeout=120)
        run_cmd = ["node", str(executable)] if target == "wasm" else [str(executable)]
        completed = subprocess.run(
            run_cmd,
            input=rows,
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        if completed.stderr:
            sys.stderr.write(completed.stderr)
        lines = completed.stdout.splitlines()
        if len(lines) != len(cases):
            raise ProtocolError(
                f"Candidate executable returned {len(lines)} lines for {len(cases)} cases"
            )
        return [decode_output(op, line) for (op, _), line in zip(encoded, lines)]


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
                "reason": f"Out-of-scope world/unit candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-world-unit",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/map/TileYieldRules.h",
            "src/game/backend/map/TerraformingCostRules.h",
            "src/game/backend/map/MovementStepRules.h",
            "src/game/backend/map/tile/Geometry.h",
            "src/game/backend/unit/PrototypeCost.h",
            "src/game/backend/unit/PrototypeAbilityCost.h",
            "src/game/backend/unit/UnitMobilityRules.h",
            "src/game/backend/unit/UnitRepairRules.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": (
            "Tile yields, former work estimates, elevation fees, prototype ability costs, "
            "unit upgrade quotes, adjacent movement step costs, unit speed/transport/cargo/drop/fuel, "
            "and unit repair phase + monolith encounter rules"
        ),
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"World/unit candidate adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
