#!/usr/bin/env python3
"""Run clean-room GLSMAC chained scenario C++23 orchestrators through the probe protocol."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, decode_json, load_request, write_response


ALGORITHMS = {
    "chained_scenarios.economy.v1": "economy",
    "chained_scenarios.combat.v1": "combat",
    "chained_scenarios.diplomacy_council.v1": "diplomacy_council",
    "chained_scenarios.base_lifecycle.v1": "base_lifecycle",
}

LIFECYCLE_BACKGROUNDS = {"arid", "rainy"}
LIFECYCLE_LANDS = {"arid", "farm", "forest", "borehole"}

DIPLOMACY_TREATIES = {"remove_treaty", "add_treaty", "add_pact"}
DIPLOMACY_EVENTS = {"ordinary", "major"}

COMBAT_ATTACKERS = {"line", "rover", "psi"}
COMBAT_DEFENDERS = {"garrison", "line", "jammer", "fusion", "trance", "scout"}
COMBAT_SITES = {"land", "bunker", "land_base"}

ECONOMY_FACILITIES = {
    "bare": 0,
    "bank_theatre": 1,
    "tree_node": 2,
}

GARRISON_UNITS = {
    "infantry": 0,
    "police_infantry": 1,
    "clean_infantry": 2,
    "aircraft": 3,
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
    """Validate the full JSON contract before encoding tokens for C++."""
    if algorithm not in ALGORITHMS:
        raise ProtocolError(f"unsupported algorithm: {algorithm}")
    operation = ALGORITHMS[algorithm]

    if operation == "economy":
        _fields(data, {
            "models", "difficulty", "payment", "facilities",
            "intake", "psych_tenths", "units",
        })
        models = data["models"]
        if not isinstance(models, list) or len(models) != 4:
            raise ProtocolError("expected 4-element models list")
        model_values = [_integer(v, 0, 1) for v in models]
        difficulty = _integer(data["difficulty"], 0, 5)
        payment = data["payment"]
        if payment == "full":
            partial_mode, partial_payment = 0, 0
        else:
            partial_mode = 1
            partial_payment = _integer(payment, 0, 1_000_000)
        facilities = _enum(data["facilities"], ECONOMY_FACILITIES, "economy facilities")
        intake = _integer(data["intake"], 0, 12000)
        psych_tenths = _integer(data["psych_tenths"], 0, 7)
        units = data["units"]
        if not isinstance(units, list) or len(units) > 16:
            raise ProtocolError("expected 0..16 garrison units")
        unit_codes = [_enum(u, GARRISON_UNITS, "garrison unit") for u in units]
        values = [
            *model_values, difficulty, partial_mode, partial_payment,
            facilities, intake, psych_tenths, len(unit_codes), *unit_codes,
        ]
    elif operation == "combat":
        _fields(data, {
            "attacker", "defenders", "site", "first_damage",
            "reverse", "morale", "seed",
        })
        attacker = data["attacker"]
        if not isinstance(attacker, str) or attacker not in COMBAT_ATTACKERS:
            raise ProtocolError(f"unknown combat attacker: {attacker!r}")
        defenders = data["defenders"]
        if not isinstance(defenders, list) or len(defenders) != 2:
            raise ProtocolError("expected 2-element defenders list")
        for d in defenders:
            if not isinstance(d, str) or d not in COMBAT_DEFENDERS:
                raise ProtocolError(f"unknown combat defender: {d!r}")
        site = data["site"]
        if not isinstance(site, str) or site not in COMBAT_SITES:
            raise ProtocolError(f"unknown combat site: {site!r}")
        first_damage = _integer(data["first_damage"], 0, 19)
        reverse = _boolean(data["reverse"])
        morale = _integer(data["morale"], 0, 6)
        seed = _integer(data["seed"], 0, 0xFFFFFFFF)
        values = [
            attacker, defenders[0], defenders[1], site,
            first_damage, reverse, morale, seed,
        ]
    elif operation == "diplomacy_council":
        _fields(data, {
            "treaty", "event", "prior_atrocities", "charter_repeals",
            "friction_delta", "proposal", "target_population", "probe_tech",
        })
        treaty = data["treaty"]
        if not isinstance(treaty, str) or treaty not in DIPLOMACY_TREATIES:
            raise ProtocolError(f"unknown diplomacy treaty action: {treaty!r}")
        event = data["event"]
        if not isinstance(event, str) or event not in DIPLOMACY_EVENTS:
            raise ProtocolError(f"unknown diplomacy atrocity event: {event!r}")
        prior_atrocities = _integer(data["prior_atrocities"], 0, 100)
        charter_repeals = _integer(data["charter_repeals"], 0, 10)
        friction_delta = _integer(data["friction_delta"], -100, 100)
        proposal = _integer(data["proposal"], 0, 9)
        target_population = _integer(data["target_population"], 1, 127)
        probe_tech = _boolean(data["probe_tech"])
        values = [
            treaty, event, prior_atrocities, charter_repeals,
            friction_delta, proposal, target_population, probe_tech,
        ]
    elif operation == "base_lifecycle":
        _fields(data, {
            "background", "land", "population", "food_store",
            "saved_specialists", "psych_tenths", "social_talent", "seed",
            "orbitals", "aerospace_complex", "stockpile", "probe_capture",
        })
        background = data["background"]
        if not isinstance(background, str) or background not in LIFECYCLE_BACKGROUNDS:
            raise ProtocolError(f"unknown lifecycle background: {background!r}")
        land = data["land"]
        if not isinstance(land, str) or land not in LIFECYCLE_LANDS:
            raise ProtocolError(f"unknown lifecycle land: {land!r}")
        population = _integer(data["population"], 1, 127)
        food_store = _integer(data["food_store"], -1000, 10000)
        saved_specialists = _integer(data["saved_specialists"], 0, population)
        psych_tenths = _integer(data["psych_tenths"], 0, 8)
        social_talent = _integer(data["social_talent"], -8, 8)
        seed = _integer(data["seed"], 0, 0xFFFFFFFF)
        orbitals = _integer(data["orbitals"], 0, 100)
        aerospace_complex = _boolean(data["aerospace_complex"])
        stockpile = _boolean(data["stockpile"])
        probe_capture = _boolean(data["probe_capture"])
        values = [
            background, land, population, food_store,
            saved_specialists, psych_tenths, social_talent, seed,
            orbitals, aerospace_complex, stockpile, probe_capture,
        ]
    else:
        raise ProtocolError(f"unhandled operation: {operation}")

    return operation + " " + " ".join(str(v) for v in values) + "\n"


def run_cases(cases, target):
    rows = "".join(encode_input(case["algorithm"], case["input"]) for case in cases)
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"candidate-chained-{target}-", dir=build) as temporary:
        executable = Path(temporary) / (
            "candidate_chained_scenarios.cjs" if target == "wasm" else "candidate_chained_scenarios"
        )
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler,
            str(DIRECTORY / "candidate_chained_scenarios.cpp"),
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
                "reason": f"Unknown chained scenarios candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-chained-scenarios",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/rules/ChainedEconomyScenario.h",
            "src/game/backend/rules/ChainedCombatScenario.h",
            "src/game/backend/rules/ChainedDiplomacyScenario.h",
            "src/game/backend/rules/ChainedBaseLifecycleScenario.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": "Clean-room C++23 multi-step chained scenario orchestrators",
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Chained scenarios candidate adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
