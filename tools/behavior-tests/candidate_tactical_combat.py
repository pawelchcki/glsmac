#!/usr/bin/env python3
"""Run clean-room GLSMAC C++23 tactical combat rule modules through the probe protocol."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, decode_json, load_request, write_response


ALGORITHMS = {
    "combat.tactical_strength.v1": "tactical_strength",
    "combat_tactical.best_defender.v1": "best_defender",
    "combat.tactical_promotion.v1": "tactical_promotion",
    "combat.tactical_resolution.v1": "tactical_resolution",
    "combat.tactical_planetary.v1": "tactical_planetary",
}

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent.parent

CHASSIS_SET = {"infantry", "rover", "foil", "jet"}
WEAPON_SET = {"conventional", "psi", "resonance_laser", "resonance_bolt"}
ARMOR_SET = {"conventional", "psi", "resonance_3", "resonance_8"}
TERRAIN_SET = {"clear", "forest", "rocky", "fungus"}
PROJECT_SET = {"none", "dream_twister", "neural_amplifier", "pholus_mutagen", "defense_force"}
WILD_SET = {"none", "attacker", "defender"}
MODE_SET = {"direct", "intercept", "air_defense", "air_defense_intercept"}

ABILITY_BITS = {
    "empath": 1 << 0,
    "trance": 1 << 1,
    "jammer": 1 << 2,
    "aaa": 1 << 3,
    "sam": 1 << 4,
    "blink": 1 << 5,
    "amphibious": 1 << 6,
    "nerve_gas": 1 << 7,
    "soporific_gas": 1 << 8,
    "dissociative_wave": 1 << 9,
}

FACILITY_BITS = {
    "hq": 1 << 0,
    "creche": 1 << 1,
    "perimeter": 1 << 2,
    "tachyon": 1 << 3,
    "naval": 1 << 4,
    "aerospace": 1 << 5,
}

DEFENDER_PROFILES = {
    "scout", "garrison", "line", "rover", "artillery", "trance", "empath",
    "jammer", "aaa", "psi", "psi_armor", "foil", "carrier", "jet", "fighter",
    "fusion", "probe",
}
DEFENDER_SITES = {"land", "airbase", "bunker", "land_base", "ocean", "sea_base"}

PROMO_HOMES = {"none", "plain", "creche", "riot", "riot_creche"}
PROMO_WEAPONS = {"conventional", "psi", "unarmed"}
PROMO_PLANS = {"combat", "transport", "colony", "artifact"}
PROMO_PROJ_OWNERS = {"absent", "own", "rival"}
RETREAT_CHASSIS = {"infantry", "speeder", "hovertank", "foil", "cruiser", "needlejet"}
RETREAT_TERRAINS = {"open", "base", "bunker", "airbase"}
WITHDRAWAL_OBSTACLES = {"water", "supply_pod", "fungus"}

RES_TRIADS = {"land", "sea", "air"}
RES_PLANS = {"combat", "former", "probe", "colony", "supply", "artifact"}
PSI_SOURCES = {"none", "weapon", "armor"}
BOMBARD_SITES = {"clear", "bunker", "base"}
COLLATERAL_SITES = {"land", "ocean", "sea_base"}
BASE_PROTECTIONS = {"none", "perimeter", "tachyon", "citizens"}
HUMAN_SIDES = {"neither", "attacker", "defender"}
GAS_POLICIES = {"neutral", "retaliation", "revenge", "vendetta", "wanton"}
ELIM_OPS = {"unit", "stack"}
ELIM_LAYOUTS = {"attacker_first", "interleaved", "attacker_last"}
ELIM_PROFILES = {"combat", "former", "probe", "native"}
AMPHIB_GATES = {"destination", "origin"}
AMPHIB_PLANS = {"combat", "probe"}
AMPHIB_FEEDBACK = {"local", "remote", "quiet"}

FLECHETTE_SET = {"absent", "target", "neighbor", "edge", "other_side", "beyond"}
BLAST_PLANS = {"buster", "conventional"}
BLAST_OCCUPANTS = {"empty", "vehicle", "base"}


def fields(data, required):
    if not isinstance(data, dict) or set(data) != set(required):
        raise ProtocolError(f"expected input fields {sorted(required)}")


def integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ProtocolError(f"expected integer in [{minimum}, {maximum}]")
    return value


def boolean(value):
    if type(value) is not bool:
        raise ProtocolError("expected boolean value")
    return value


def enum_string(value, allowed):
    if type(value) is not str or value not in allowed:
        raise ProtocolError(f"expected one of {sorted(allowed)}")
    return value


def bitmask_list(values, table, label):
    if not isinstance(values, list):
        raise ProtocolError(f"{label} must be a list")
    mask = 0
    seen = set()
    for item in values:
        name = enum_string(item, table)
        if name in seen:
            raise ProtocolError(f"duplicate {label} entry: {name}")
        seen.add(name)
        mask |= table[name]
    return mask


def coord_pair(value, max_x, max_y, require_parity=True):
    if not isinstance(value, list) or len(value) != 2:
        raise ProtocolError("expected [x, y] coordinate pair")
    x = integer(value[0], 0, max_x)
    y = integer(value[1], 0, max_y)
    if require_parity and x % 2 != y % 2:
        raise ProtocolError("staggered coordinates must have matching parity")
    return x, y


def encode_tactical_unit(unit):
    fields(unit, {
        "chassis", "weapon", "armor", "reactor", "morale", "social_morale",
        "faction_psi", "planet", "altitude", "abilities",
    })
    return [
        enum_string(unit["chassis"], CHASSIS_SET),
        enum_string(unit["weapon"], WEAPON_SET),
        enum_string(unit["armor"], ARMOR_SET),
        integer(unit["reactor"], 1, 4),
        integer(unit["morale"], 0, 6),
        integer(unit["social_morale"], -4, 4),
        integer(unit["faction_psi"], -100, 100),
        integer(unit["planet"], -4, 4),
        integer(unit["altitude"], 0, 7),
        bitmask_list(unit["abilities"], ABILITY_BITS, "abilities"),
    ]


def encode_defender_unit(unit):
    fields(unit, {"profile", "morale", "damage", "designated"})
    return [
        enum_string(unit["profile"], DEFENDER_PROFILES),
        integer(unit["morale"], 0, 6),
        integer(unit["damage"], 0, 39),
        int(boolean(unit["designated"])),
    ]


def encode_resolution_unit(unit):
    fields(unit, {"triad", "plan", "reactor", "damage"})
    reactor = integer(unit["reactor"], 1, 4)
    return [
        enum_string(unit["triad"], RES_TRIADS),
        enum_string(unit["plan"], RES_PLANS),
        reactor,
        integer(unit["damage"], 0, 10 * reactor - 1),
    ]


def encode_input(algorithm, data):
    """Strictly validate contract inputs and serialize to one line for C++."""
    if algorithm not in ALGORITHMS:
        raise ProtocolError(f"unsupported tactical combat contract: {algorithm}")
    family = ALGORITHMS[algorithm]

    if family == "tactical_strength":
        fields(data, {
            "attacker", "defender", "terrain", "bunker", "sensor",
            "base_population", "facilities", "project", "fanatic",
            "elevation_rule", "turn", "difficulty", "wild", "mode",
        })
        tokens = [
            "tactical_strength",
            enum_string(data["wild"], WILD_SET),
            *encode_tactical_unit(data["attacker"]),
            *encode_tactical_unit(data["defender"]),
            enum_string(data["terrain"], TERRAIN_SET),
            int(boolean(data["bunker"])),
            int(boolean(data["sensor"])),
            integer(data["base_population"], 0, 100),
            bitmask_list(data["facilities"], FACILITY_BITS, "facilities"),
            enum_string(data["project"], PROJECT_SET),
            int(boolean(data["fanatic"])),
            integer(data["elevation_rule"], 0, 100),
            integer(data["turn"], 0, 10000),
            integer(data["difficulty"], 0, 5),
            enum_string(data["mode"], MODE_SET),
        ]
    elif family == "best_defender":
        fields(data, {"attacker", "stack", "chain", "start", "site", "prefer_artillery"})
        stack = data["stack"]
        chain = data["chain"]
        if not isinstance(stack, list) or not 1 <= len(stack) <= 3:
            raise ProtocolError("stack must have 1..3 units")
        if not isinstance(chain, list) or len(chain) != len(stack):
            raise ProtocolError("chain must match stack length")
        n = len(stack)
        if sorted(integer(v, 1, n) for v in chain) != list(range(1, n + 1)):
            raise ProtocolError("chain must be a permutation of 1..N")
        tokens = [
            "best_defender",
            enum_string(data["site"], DEFENDER_SITES),
            int(boolean(data["prefer_artillery"])),
            integer(data["start"], 1, n),
            *encode_defender_unit(data["attacker"]),
            n,
        ]
        for u in stack:
            tokens.extend(encode_defender_unit(u))
        tokens.extend(chain)
    elif family == "tactical_promotion":
        if not isinstance(data, dict) or "action" not in data:
            raise ProtocolError("missing promotion action field")
        action = data["action"]
        if action == "promote":
            fields(data, {
                "action", "morale", "social", "faction_morale", "home",
                "weapon", "plan", "missile", "armor", "command_nexus",
                "citizens_defense", "seed",
            })
            tokens = [
                "promo_promote",
                integer(data["morale"], 0, 6),
                integer(data["social"], -4, 4),
                integer(data["faction_morale"], -3, 3),
                enum_string(data["home"], PROMO_HOMES),
                enum_string(data["weapon"], PROMO_WEAPONS),
                enum_string(data["plan"], PROMO_PLANS),
                int(boolean(data["missile"])),
                integer(data["armor"], 1, 99),
                enum_string(data["command_nexus"], PROMO_PROJ_OWNERS),
                enum_string(data["citizens_defense"], PROMO_PROJ_OWNERS),
                integer(data["seed"], 0, 0xFFFFFFFF),
            ]
        elif action == "monolith":
            fields(data, {
                "action", "morale", "social", "faction_morale", "home",
                "weapon", "already_upgraded", "damage", "visited", "turn", "seed",
            })
            tokens = [
                "promo_monolith",
                integer(data["morale"], 0, 6),
                integer(data["social"], -4, 4),
                integer(data["faction_morale"], -3, 3),
                enum_string(data["home"], PROMO_HOMES),
                enum_string(data["weapon"], PROMO_WEAPONS),
                int(boolean(data["already_upgraded"])),
                integer(data["damage"], 0, 9),
                int(boolean(data["visited"])),
                integer(data["turn"], 0, 10000),
                integer(data["seed"], 0, 0xFFFFFFFF),
            ]
        elif action == "retreat":
            fields(data, {
                "action", "attacker", "defender", "reactor", "damage",
                "weapon", "hold", "state_40", "jammer", "wave", "terrain",
                "stack_size", "combat_type",
            })
            reactor = integer(data["reactor"], 1, 4)
            tokens = [
                "promo_retreat",
                enum_string(data["attacker"], RETREAT_CHASSIS),
                enum_string(data["defender"], RETREAT_CHASSIS),
                reactor,
                integer(data["damage"], 0, 10 * reactor - 1),
                enum_string(data["weapon"], PROMO_WEAPONS),
                int(boolean(data["hold"])),
                int(boolean(data["state_40"])),
                int(boolean(data["jammer"])),
                int(boolean(data["wave"])),
                enum_string(data["terrain"], RETREAT_TERRAINS),
                integer(data["stack_size"], 1, 3),
                integer(data["combat_type"], 0, 3),
            ]
        elif action == "withdrawal":
            fields(data, {
                "action", "defender", "damage", "offense_strength",
                "defense_strength", "obstacle", "blocked", "seed",
            })
            tokens = [
                "promo_withdrawal",
                enum_string(data["defender"], {"infantry", "speeder", "hovertank"}),
                integer(data["damage"], 0, 9),
                integer(data["offense_strength"], 1, 100000),
                integer(data["defense_strength"], 1, 100000),
                enum_string(data["obstacle"], WITHDRAWAL_OBSTACLES),
                integer(data["blocked"], 0, 7),
                integer(data["seed"], 0, 0xFFFFFFFF),
            ]
        elif action == "stack_order":
            fields(data, {"action", "order", "selected"})
            order = data["order"]
            if not isinstance(order, list) or not 1 <= len(order) <= 4:
                raise ProtocolError("stack_order order must have 1..4 entries")
            n = len(order)
            if sorted(integer(v, 0, n - 1) for v in order) != list(range(n)):
                raise ProtocolError("stack_order order must be a permutation of 0..N-1")
            tokens = ["promo_stack_order", n, *order, integer(data["selected"], 0, n - 1)]
        else:
            raise ProtocolError(f"unsupported promotion action: {action}")
    elif family == "tactical_resolution":
        if not isinstance(data, dict) or "stage" not in data:
            raise ProtocolError("missing resolution stage field")
        stage = data["stage"]
        if stage == "round":
            fields(data, {"stage", "attacker", "defender", "offense", "defense", "psi_source", "seed"})
            tokens = [
                "res_round",
                *encode_resolution_unit(data["attacker"]),
                *encode_resolution_unit(data["defender"]),
                integer(data["offense"], 1, 100000),
                integer(data["defense"], 1, 100000),
                enum_string(data["psi_source"], PSI_SOURCES),
                integer(data["seed"], 0, 0xFFFFFFFF),
            ]
        elif stage == "bombard":
            fields(data, {"stage", "defender", "site", "caps", "offense", "defense", "seed"})
            caps = data["caps"]
            if not isinstance(caps, list) or len(caps) != 3:
                raise ProtocolError("bombard caps must have 3 elements")
            tokens = [
                "res_bombard",
                *encode_resolution_unit(data["defender"]),
                enum_string(data["site"], BOMBARD_SITES),
                integer(caps[0], 0, 100),
                integer(caps[1], 0, 100),
                integer(caps[2], 0, 100),
                integer(data["offense"], 1, 100000),
                integer(data["defense"], 1, 100000),
                integer(data["seed"], 0, 0xFFFFFFFF),
            ]
        elif stage == "collateral":
            fields(data, {"stage", "attacker", "stack", "primary", "site", "psi_source", "owner"})
            stack = data["stack"]
            if not isinstance(stack, list) or not 1 <= len(stack) <= 16:
                raise ProtocolError("collateral stack must have 1..16 units")
            tokens = ["res_collateral", *encode_resolution_unit(data["attacker"]), len(stack)]
            for u in stack:
                tokens.extend(encode_resolution_unit(u))
            tokens.extend([
                integer(data["primary"], 1, len(stack)),
                enum_string(data["site"], COLLATERAL_SITES),
                enum_string(data["psi_source"], PSI_SOURCES),
                integer(data["owner"], 0, 7),
            ])
        elif stage == "base":
            fields(data, {
                "stage", "population", "gas", "protection", "objective",
                "occupied", "launch_water", "difficulty",
            })
            tokens = [
                "res_base",
                integer(data["population"], 1, 100),
                int(boolean(data["gas"])),
                enum_string(data["protection"], BASE_PROTECTIONS),
                int(boolean(data["objective"])),
                int(boolean(data["occupied"])),
                int(boolean(data["launch_water"])),
                integer(data["difficulty"], 0, 5),
            ]
        elif stage == "adjust":
            fields(data, {
                "stage", "attacker_owner", "defender_owner", "former", "visible",
                "human", "difficulty", "turn", "base", "hq", "bases", "gas",
                "offense", "defense",
            })
            tokens = [
                "res_adjust",
                integer(data["attacker_owner"], 0, 7),
                integer(data["defender_owner"], 0, 7),
                int(boolean(data["former"])),
                int(boolean(data["visible"])),
                enum_string(data["human"], HUMAN_SIDES),
                integer(data["difficulty"], 0, 5),
                integer(data["turn"], 0, 10000),
                int(boolean(data["base"])),
                int(boolean(data["hq"])),
                integer(data["bases"], 0, 100),
                int(boolean(data["gas"])),
                integer(data["offense"], 1, 100000),
                integer(data["defense"], 1, 100000),
            ]
        elif stage == "gas_decision":
            fields(data, {
                "stage", "ability", "policy", "weapon_psi", "armor_psi",
                "base", "repealed", "apply",
            })
            tokens = [
                "res_gas_decision",
                int(boolean(data["ability"])),
                enum_string(data["policy"], GAS_POLICIES),
                int(boolean(data["weapon_psi"])),
                int(boolean(data["armor_psi"])),
                int(boolean(data["base"])),
                int(boolean(data["repealed"])),
                int(boolean(data["apply"])),
            ]
        elif stage == "air_battle":
            fields(data, {"stage", "attacker", "defenders", "site", "damage", "morale", "seed"})
            defs = data["defenders"]
            if not isinstance(defs, list) or not 1 <= len(defs) <= 3:
                raise ProtocolError("air_battle defenders must have 1..3 profiles")
            tokens = [
                "res_air_battle",
                enum_string(data["attacker"], DEFENDER_PROFILES),
                len(defs),
                *(enum_string(p, DEFENDER_PROFILES) for p in defs),
                enum_string(data["site"], DEFENDER_SITES),
                integer(data["damage"], 0, 39),
                integer(data["morale"], 0, 6),
                integer(data["seed"], 0, 0xFFFFFFFF),
            ]
        elif stage == "elimination":
            fields(data, {"stage", "operation", "layout", "profiles", "target", "reverse", "turn"})
            profs = data["profiles"]
            if not isinstance(profs, list) or not 1 <= len(profs) <= 5:
                raise ProtocolError("elimination profiles must have 1..5 entries")
            tokens = [
                "res_elimination",
                enum_string(data["operation"], ELIM_OPS),
                enum_string(data["layout"], ELIM_LAYOUTS),
                len(profs),
                *(enum_string(p, ELIM_PROFILES) for p in profs),
                integer(data["target"], 0, len(profs) - 1),
                int(boolean(data["reverse"])),
                integer(data["turn"], 0, 10000),
            ]
        elif stage == "amphibious":
            fields(data, {
                "stage", "gate", "origin_altitude", "target_altitude",
                "source_base", "target_base", "plan", "pods", "feedback",
            })
            tokens = [
                "res_amphibious",
                enum_string(data["gate"], AMPHIB_GATES),
                integer(data["origin_altitude"], 0, 7),
                integer(data["target_altitude"], 0, 7),
                int(boolean(data["source_base"])),
                int(boolean(data["target_base"])),
                enum_string(data["plan"], AMPHIB_PLANS),
                int(boolean(data["pods"])),
                enum_string(data["feedback"], AMPHIB_FEEDBACK),
            ]
        else:
            raise ProtocolError(f"unsupported resolution stage: {stage}")
    else:  # tactical_planetary
        if not isinstance(data, dict) or "stage" not in data:
            raise ProtocolError("missing planetary stage field")
        stage = data["stage"]
        if stage == "interception":
            fields(data, {"stage", "pods", "used", "flechette", "owner", "center", "wrap", "seed"})
            cx, cy = coord_pair(data["center"], 15, 15)
            tokens = [
                "plan_interception",
                integer(data["pods"], 0, 100),
                integer(data["used"], 0, 100),
                enum_string(data["flechette"], FLECHETTE_SET),
                integer(data["owner"], 1, 7),
                cx, cy,
                int(boolean(data["wrap"])),
                integer(data["seed"], 0, 0xFFFFFFFF),
            ]
        elif stage == "blast":
            fields(data, {"stage", "reactor", "plan", "center", "wrap", "occupant", "owner", "offset"})
            cx, cy = coord_pair(data["center"], 15, 15)
            off = data["offset"]
            if not isinstance(off, list) or len(off) != 2:
                raise ProtocolError("blast offset must be [dx, dy]")
            ox = integer(off[0], -16, 16)
            oy = integer(off[1], -16, 16)
            tokens = [
                "plan_blast",
                integer(data["reactor"], 1, 4),
                enum_string(data["plan"], BLAST_PLANS),
                cx, cy,
                int(boolean(data["wrap"])),
                enum_string(data["occupant"], BLAST_OCCUPANTS),
                integer(data["owner"], 1, 7),
                ox, oy,
            ]
        elif stage == "atrocity":
            fields(data, {"stage", "base_owner", "unit_owner", "prior_major", "repealed", "difficulty"})
            bo = data["base_owner"]
            uo = data["unit_owner"]
            if type(bo) is not int or (bo != -1 and not 1 <= bo <= 7):
                raise ProtocolError("base_owner must be -1 or 1..7")
            if type(uo) is not int or (uo != -1 and not 1 <= uo <= 7):
                raise ProtocolError("unit_owner must be -1 or 1..7")
            tokens = [
                "plan_atrocity",
                bo, uo,
                integer(data["prior_major"], 0, 100),
                int(boolean(data["repealed"])),
                integer(data["difficulty"], 0, 5),
            ]
        elif stage == "crater":
            fields(data, {"stage", "level", "surrounding", "steps", "center", "wrap", "seed"})
            cx, cy = coord_pair(data["center"], 11, 7)
            tokens = [
                "plan_crater",
                integer(data["level"], 0, 6),
                integer(data["surrounding"], 0, 6),
                integer(data["steps"], 0, 4),
                cx, cy,
                int(boolean(data["wrap"])),
                integer(data["seed"], 0, 0xFFFFFFFF),
            ]
        else:
            raise ProtocolError(f"unsupported planetary stage: {stage}")

    return " ".join(str(t) for t in tokens) + "\n"


def run_cases(cases, target):
    rows = "".join(encode_input(case["algorithm"], case["input"]) for case in cases)
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"candidate-tactical-combat-{target}-", dir=build) as temporary:
        executable = Path(temporary) / (
            "candidate_tactical_combat.cjs" if target == "wasm" else "candidate_tactical_combat"
        )
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler, str(DIRECTORY / "candidate_tactical_combat.cpp"),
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
            raise ProtocolError("Candidate tactical combat executable returned wrong number of lines")
        outputs = []
        for line in lines:
            parsed = decode_json(line)
            if not isinstance(parsed, dict):
                raise ProtocolError("Candidate tactical combat output must be a JSON object")
            outputs.append(parsed)
        return outputs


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
                "id": case["id"], "status": "unsupported",
                "reason": f"Unknown tactical combat candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-tactical-combat",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/combat/TacticalStrengthRules.h",
            "src/game/backend/combat/BestDefenderRules.h",
            "src/game/backend/combat/TacticalPromotionRules.h",
            "src/game/backend/combat/TacticalResolutionRules.h",
            "src/game/backend/combat/PlanetaryWeaponRules.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": "Clean-room tactical combat rule modules covering strength pipeline, stack defender selection, promotion/monolith/withdrawal, battle resolution/elimination/amphibious gates, and planetary weapons/craters",
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"GLSMAC tactical combat adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
