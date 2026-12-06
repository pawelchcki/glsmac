#!/usr/bin/env python3
"""Run clean-room GLSMAC C++23 combat rule modules through the probe protocol."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, decode_json, load_request, write_response


ALGORITHMS = {
    "combat.strategic_psi.v1": "strategic_psi",
    "combat.terrain_defense.v1": "terrain_defense",
    "combat.base_morale_modifiers.v1": "base_morale_modifiers",
    "combat.artillery_strengths.v1": "artillery_strengths",
    "combat.interceptor_dispatch.v1": "interceptor_dispatch",
}

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent.parent

TERRAIN_SURFACES = {"clear", "forest", "fungus"}
TERRAIN_FEATURES = {"none", "base", "river", "bunker", "sensor"}
TERRAIN_DEFENDERS = {"infantry", "custom_psi", "mind_worms", "foil"}
TERRAIN_ATTACKERS = {"infantry", "foil", "aircraft", "custom_psi", "mind_worms", "wild_worms", "none"}

FACILITY_BITS = {
    "childrens_creche": 1 << 0,
    "biology_lab": 1 << 1,
    "command_center": 1 << 2,
    "naval_yard": 1 << 3,
    "aerospace_complex": 1 << 4,
    "bioenhancement_center": 1 << 5,
    "centauri_preserve": 1 << 6,
    "temple_of_planet": 1 << 7,
    "brood_pit": 1 << 8,
}

PROJECT_BITS = {
    "command_nexus": 1 << 0,
    "maritime_control_center": 1 << 1,
    "cloudbase_academy": 1 << 2,
    "cyborg_factory": 1 << 3,
    "xenoempathy_dome": 1 << 4,
    "pholus_mutagen": 1 << 5,
    "voice_of_planet": 1 << 6,
    "dream_twister": 1 << 7,
    "neural_amplifier": 1 << 8,
}

ARTILLERY_MODES = {"duel", "bombardment"}
ARTILLERY_TRIADS = {"land", "sea"}
ARTILLERY_SENSORS = {"none", "target", "near", "distant"}

INTERCEPTOR_SITES = {"base", "airbase", "open_ocean"}
INTERCEPTOR_TRIADS = {"land", "sea", "air"}
INTERCEPTOR_STATE_MASK = 0x03004304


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


def optional_faction(value):
    if value is None:
        return -1
    return integer(value, 1, 7)


def coord_16x8(value):
    if not isinstance(value, list) or len(value) != 2:
        raise ProtocolError("expected [x, y] coordinate pair")
    x = integer(value[0], 0, 15)
    y = integer(value[1], 0, 7)
    if x % 2 != y % 2:
        raise ProtocolError("staggered coordinates must have matching parity")
    return x, y


def encode_artillery_unit(unit):
    fields(unit, {"triad", "altitude", "weapon", "armor", "morale"})
    triad = enum_string(unit["triad"], ARTILLERY_TRIADS)
    altitude = integer(unit["altitude"], 3, 7) if triad == "land" else integer(unit["altitude"], 0, 2)
    weapon = integer(unit["weapon"], 1, 24)
    armor = integer(unit["armor"], 1, 12)
    morale = integer(unit["morale"], 0, 6)
    return [triad, altitude, weapon, armor, morale]


def encode_input(algorithm, data):
    """Strictly validate contract inputs and serialize to one line for C++."""
    if algorithm not in ALGORITHMS:
        raise ProtocolError(f"unsupported combat contract: {algorithm}")
    operation = ALGORITHMS[algorithm]

    if operation == "strategic_psi":
        fields(data, {
            "faction", "faction_psi_percent", "enemy_best_weapon", "enemy_best_armor",
            "land_psi_offense", "land_psi_defense", "dream_twister_owner", "neural_amplifier_owner",
        })
        tokens = [
            integer(data["faction"], 1, 7),
            integer(data["faction_psi_percent"], -100, 100),
            integer(data["enemy_best_weapon"], 0, 99),
            integer(data["enemy_best_armor"], 0, 99),
            integer(data["land_psi_offense"], 1, 8),
            integer(data["land_psi_defense"], 1, 8),
            optional_faction(data["dream_twister_owner"]),
            optional_faction(data["neural_amplifier_owner"]),
        ]
    elif operation == "terrain_defense":
        fields(data, {
            "altitude", "rockiness", "surface", "feature", "defender", "attacker", "pholus_owner",
        })
        altitude = integer(data["altitude"], 0, 7)
        rockiness = integer(data["rockiness"], 0, 2)
        surface = enum_string(data["surface"], TERRAIN_SURFACES)
        feature = enum_string(data["feature"], TERRAIN_FEATURES)
        defender = enum_string(data["defender"], TERRAIN_DEFENDERS)
        attacker = enum_string(data["attacker"], TERRAIN_ATTACKERS)
        pholus = data["pholus_owner"]
        if type(pholus) is not int or (pholus != -1 and not 1 <= pholus <= 7):
            raise ProtocolError("pholus_owner must be -1 or integer in [1, 7]")
        if altitude < 3:
            if rockiness != 0 or surface not in ("clear", "fungus") or feature not in ("none", "base"):
                raise ProtocolError("invalid ocean terrain fixture")
        tokens = [altitude, rockiness, surface, feature, defender, attacker, pholus]
    elif operation == "base_morale_modifiers":
        fields(data, {
            "base_slot", "faction_id", "pending_morale", "faction_psi", "facilities", "projects",
        })
        base_slot = integer(data["base_slot"], 0, 2)
        faction_id = integer(data["faction_id"], 1, 7)
        pending_morale = integer(data["pending_morale"], -4, 4)
        faction_psi = integer(data["faction_psi"], -50, 50)
        fac_list = data["facilities"]
        if not isinstance(fac_list, list):
            raise ProtocolError("facilities must be a list")
        fac_mask = 0
        seen_fac = set()
        for fac in fac_list:
            name = enum_string(fac, FACILITY_BITS)
            if name in seen_fac:
                raise ProtocolError(f"duplicate facility: {name}")
            seen_fac.add(name)
            fac_mask |= FACILITY_BITS[name]
        proj_map = data["projects"]
        if not isinstance(proj_map, dict):
            raise ProtocolError("projects must be an object")
        owned_mask = 0
        for name, ownership in proj_map.items():
            enum_string(name, PROJECT_BITS)
            status = enum_string(ownership, {"own", "rival"})
            if status == "own":
                owned_mask |= PROJECT_BITS[name]
        tokens = [base_slot, faction_id, pending_morale, faction_psi, fac_mask, owned_mask]
    elif operation == "artillery_strengths":
        fields(data, {
            "mode", "attacker", "defender", "bunker", "sensor",
            "altitude_percent", "land_guns_percent", "sensor_percent",
        })
        mode = enum_string(data["mode"], ARTILLERY_MODES)
        att_tokens = encode_artillery_unit(data["attacker"])
        def_tokens = encode_artillery_unit(data["defender"])
        bunker = boolean(data["bunker"])
        sensor = enum_string(data["sensor"], ARTILLERY_SENSORS)
        if mode == "duel" and (bunker or sensor != "none"):
            raise ProtocolError("duel mode requires bunker=false and sensor='none'")
        alt_pct = integer(data["altitude_percent"], 0, 100)
        guns_pct = integer(data["land_guns_percent"], 0, 100)
        sens_pct = integer(data["sensor_percent"], 0, 100)
        tokens = [mode, *att_tokens, *def_tokens, int(bunker), sensor, alt_pct, guns_pct, sens_pct]
    else:  # interceptor_dispatch
        fields(data, {"flat", "target", "units"})
        flat = boolean(data["flat"])
        tx, ty = coord_16x8(data["target"])
        units = data["units"]
        if not isinstance(units, list) or len(units) > 64:
            raise ProtocolError("units must be a list of at most 64 vehicles")
        tokens = [int(flat), tx, ty, len(units)]
        tile_meta = {}
        for unit in units:
            fields(unit, {
                "position", "site", "owner", "triad", "air_superiority",
                "carrier_deck", "offense", "reactor", "damage", "state", "order",
            })
            ux, uy = coord_16x8(unit["position"])
            site = enum_string(unit["site"], INTERCEPTOR_SITES)
            owner = integer(unit["owner"], 1, 2)
            triad = enum_string(unit["triad"], INTERCEPTOR_TRIADS)
            air_sup = boolean(unit["air_superiority"])
            carrier = boolean(unit["carrier_deck"])
            offense = integer(unit["offense"], 1, 16)
            reactor = integer(unit["reactor"], 1, 4)
            damage = integer(unit["damage"], 0, 10 * reactor - 1)
            state = integer(unit["state"], 0, 0xFFFFFFFF)
            if state & ~INTERCEPTOR_STATE_MASK:
                raise ProtocolError("state contains unsupported bits")
            order = integer(unit["order"], 0, 2)
            key = (ux, uy)
            if key in tile_meta and tile_meta[key] != (site, owner):
                raise ProtocolError("stacked vehicles must share station type and owner")
            tile_meta[key] = (site, owner)
            tokens.extend([
                ux, uy, site, owner, triad, int(air_sup), int(carrier),
                offense, reactor, damage, state, order,
            ])

    return operation + " " + " ".join(str(token) for token in tokens) + "\n"


def run_cases(cases, target):
    rows = "".join(encode_input(case["algorithm"], case["input"]) for case in cases)
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"candidate-combat-{target}-", dir=build) as temporary:
        executable = Path(temporary) / ("candidate_combat.cjs" if target == "wasm" else "candidate_combat")
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler, str(DIRECTORY / "candidate_combat.cpp"),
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
            raise ProtocolError("Candidate combat executable returned wrong number of lines")
        outputs = []
        for line in lines:
            parsed = decode_json(line)
            if not isinstance(parsed, dict):
                raise ProtocolError("Candidate combat output must be a JSON object")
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
                "reason": f"Unknown combat candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-combat",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/combat/StrategicPsiRules.h",
            "src/game/backend/combat/TerrainDefenseRules.h",
            "src/game/backend/combat/BaseMoraleRules.h",
            "src/game/backend/combat/ArtilleryRules.h",
            "src/game/backend/combat/InterceptorRules.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": "Clean-room combat rule modules for strategic psi, terrain defense, base morale/lifecycle modifiers, artillery duel/bombardment strengths, and stationed interceptor dispatch",
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"GLSMAC combat adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
