#!/usr/bin/env python3
"""Run clean-room GLSMAC map elevation/climate/pod, AI tech valuation/selection, and faction action/score rules."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, decode_json, load_request, write_response


ALGORITHMS = (
    "world.probe_success.v1",
    "world.base_mind_control_cost.v1",
    "world.council_votes.v1",
    "score.endgame_rating.v1",
    "score.scenario_objective_count.v1",
    "technology.ai_valuation_and_selection.v1",
    "map.tile_elevation.v1",
    "map.tile_climate_edit.v1",
    "map.seeded_bonus_pod.v1",
)
ALGORITHM_SET = frozenset(ALGORITHMS)

DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent.parent

PROBE_BASE_MAP = {"absent": 0, "ordinary": 1, "covert_ops": 2}
HQ_MAP = {"absent": 0, "target": 1, "near": 2, "far": 3, "seam": 4}
GARRISON_MAP = {"empty": 0, "combat": 1, "encrypted_combat": 2, "encrypted_former": 3}
STATE_MAP = {"normal": 0, "riots": 1, "golden_age": 2}
GRIEVANCE_MAP = {"none": 0, "revenge": 1, "atrocity": 2}
VALID_MC_FACILITIES = frozenset({"creche", "genejack", "punishment"})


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
    return int(value)


def choice(value, mapping, label):
    if not isinstance(value, str) or value not in mapping:
        raise ProtocolError(f"invalid {label}: {value!r}")
    return mapping[value]


def int_list(value, length, minimum, maximum, label):
    if not isinstance(value, list) or len(value) != length:
        raise ProtocolError(f"expected {length} integers for {label}")
    return [integer(v, minimum, maximum) for v in value]


def encode_probe_success(data):
    fields(data, {
        "target_faction", "morale", "difficulty", "probe_rating",
        "base", "enhanced", "hunter_seeker",
    })
    tokens = [
        "probe_success",
        integer(data["target_faction"], 1, 7),
        integer(data["morale"], 0, 6),
        integer(data["difficulty"], -1, 10),
        integer(data["probe_rating"], -16, 16),
        choice(data["base"], PROBE_BASE_MAP, "base"),
        boolean(data["enhanced"]),
        boolean(data["hunter_seeker"]),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_base_mind_control_cost(data):
    fields(data, {
        "population", "energy", "prior_control", "difficulty",
        "human_attacker", "hq", "garrison", "facilities",
        "stapled", "former_owner", "state", "pact", "grievance",
    })
    facs = data["facilities"]
    if not isinstance(facs, list) or len(facs) > 3:
        raise ProtocolError("invalid facilities list")
    seen_facs = set()
    for fac in facs:
        if not isinstance(fac, str) or fac not in VALID_MC_FACILITIES or fac in seen_facs:
            raise ProtocolError("invalid or duplicate facility")
        seen_facs.add(fac)

    tokens = [
        "base_mind_control_cost",
        integer(data["population"], 1, 127),
        integer(data["energy"], 0, 1_000_000),
        integer(data["prior_control"], 0, 1_000_000),
        integer(data["difficulty"], 0, 5),
        boolean(data["human_attacker"]),
        choice(data["hq"], HQ_MAP, "hq"),
        choice(data["garrison"], GARRISON_MAP, "garrison"),
        int("creche" in seen_facs),
        int("genejack" in seen_facs),
        int("punishment" in seen_facs),
        boolean(data["stapled"]),
        boolean(data["former_owner"]),
        choice(data["state"], STATE_MAP, "state"),
        boolean(data["pact"]),
        choice(data["grievance"], GRIEVANCE_MAP, "grievance"),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_world_council_votes(data):
    fields(data, {
        "faction", "bases", "guild_base", "immortality_base",
        "expansion", "alien", "vote_bonus",
    })
    bases = data["bases"]
    if not isinstance(bases, list) or len(bases) > 64:
        raise ProtocolError("invalid bases list")
    base_tokens = [len(bases)]
    for base in bases:
        fields(base, {"owner", "population"})
        base_tokens.extend([
            integer(base["owner"], 1, 7),
            integer(base["population"], 1, 127),
        ])
    max_idx = len(bases) - 1
    tokens = [
        "world_council_votes",
        integer(data["faction"], 1, 7),
        boolean(data["expansion"]),
        boolean(data["alien"]),
        integer(data["vote_bonus"], -1, 16),
        *base_tokens,
        integer(data["guild_base"], -1, max_idx),
        integer(data["immortality_base"], -1, max_idx),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_endgame_rating(data):
    fields(data, {"faction_id", "difficulty", "intense_rivalry", "score_points"})
    tokens = [
        "endgame_rating",
        integer(data["faction_id"], 1, 7),
        integer(data["difficulty"], 0, 5),
        boolean(data["intense_rivalry"]),
        integer(data["score_points"], 0, 10_000_000),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_scenario_objective_count(data):
    fields(data, {
        "faction_id", "alive", "energy_credits", "all_bases",
        "count_population", "count_credits", "bases", "vehicles",
    })
    bases = data["bases"]
    if not isinstance(bases, list) or len(bases) > 64:
        raise ProtocolError("invalid bases list")
    base_tokens = [len(bases)]
    for base in bases:
        fields(base, {"owner", "population", "objective"})
        base_tokens.extend([
            integer(base["owner"], 0, 7),
            integer(base["population"], 1, 127),
            boolean(base["objective"]),
        ])
    vehicles = data["vehicles"]
    if not isinstance(vehicles, list) or len(vehicles) > 64:
        raise ProtocolError("invalid vehicles list")
    veh_tokens = [len(vehicles)]
    for veh in vehicles:
        fields(veh, {"owner", "objective"})
        veh_tokens.extend([
            integer(veh["owner"], 0, 7),
            boolean(veh["objective"]),
        ])
    tokens = [
        "scenario_objective_count",
        integer(data["faction_id"], 1, 7),
        boolean(data["alive"]),
        integer(data["energy_credits"], 0, 10_000_000),
        boolean(data["all_bases"]),
        boolean(data["count_population"]),
        boolean(data["count_credits"]),
        *base_tokens,
        *veh_tokens,
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_tech_ai(data):
    if not isinstance(data, dict) or not isinstance(data.get("mode"), str):
        raise ProtocolError("technology contract requires string mode")
    mode = data["mode"]
    if mode == "value":
        fields(data, {
            "mode", "faction", "tech", "weights", "priorities", "human", "blind",
            "owners", "vendettas", "tech_flags", "turn", "regional_bases",
            "psi_rule", "population_rule",
        })
        weights = int_list(data["weights"], 4, 0, 255, "weights")
        priorities = int_list(data["priorities"], 4, 0, 1, "priorities")
        tokens = [
            "tech_value",
            integer(data["faction"], 1, 7),
            integer(data["tech"], 0, 88),
            *weights,
            *priorities,
            boolean(data["human"]),
            boolean(data["blind"]),
            integer(data["owners"], 0, 255),
            integer(data["vendettas"], 0, 255),
            integer(data["tech_flags"], 0, 0xFFFFFFFF),
            integer(data["turn"], 0, 100_000),
            integer(data["regional_bases"], 0, 512),
            integer(data["psi_rule"], -1000, 1000),
            integer(data["population_rule"], -100, 100),
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    if mode in ("select", "select-computer"):
        fields(data, {
            "mode", "faction", "blind", "expansion", "priorities",
            "former_tech", "seed", "choices",
        })
        priorities = int_list(data["priorities"], 4, 0, 1, "priorities")
        choices = data["choices"]
        if not isinstance(choices, list) or len(choices) > 89:
            raise ProtocolError("invalid choices list")
        seen_ids = set()
        choice_tokens = [len(choices)]
        for ch in choices:
            fields(ch, {"id", "owned", "weights"})
            tid = integer(ch["id"], 0, 88)
            if tid in seen_ids:
                raise ProtocolError("duplicate choice tech id")
            seen_ids.add(tid)
            w = int_list(ch["weights"], 4, 0, 255, "choice.weights")
            choice_tokens.extend([tid, boolean(ch["owned"]), *w])
        tokens = [
            "tech_select",
            int(mode == "select"),
            integer(data["faction"], 1, 7),
            boolean(data["blind"]),
            boolean(data["expansion"]),
            *priorities,
            integer(data["former_tech"], -2, 88),
            integer(data["seed"], 0, 0xFFFFFFFF),
            *choice_tokens,
        ]
        return " ".join(str(t) for t in tokens) + "\n"
    raise ProtocolError(f"unsupported technology mode: {mode!r}")


def encode_tile_elevation(data):
    fields(data, {"x", "y", "climate", "contour", "sea_level"})
    x = integer(data["x"], 0, 255)
    y = integer(data["y"], 0, 255)
    if x % 2 != y % 2:
        raise ProtocolError("tile coordinates must have equal parity")
    tokens = [
        "tile_elevation",
        x,
        y,
        integer(data["climate"], 0, 255),
        integer(data["contour"], 0, 255),
        integer(data["sea_level"], -255, 255),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_tile_climate_edit(data):
    fields(data, {
        "x", "y", "climate", "rocky_flags", "region", "landmarks",
        "draw_state", "rain_to", "rock_to", "region_to",
    })
    x = integer(data["x"], 0, 255)
    y = integer(data["y"], 0, 255)
    if x % 2 != y % 2:
        raise ProtocolError("tile coordinates must have equal parity")
    tokens = [
        "tile_climate_edit",
        x,
        y,
        integer(data["climate"], 0, 255),
        integer(data["rocky_flags"], 0, 255),
        integer(data["region"], 0, 255),
        integer(data["landmarks"], 0, 0xFFFFFFFF),
        integer(data["draw_state"], 0, 0xFFFFFFFF),
        integer(data["rain_to"], 0, 3),
        integer(data["rock_to"], 0, 3),
        integer(data["region_to"], 0, 255),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


def encode_seeded_bonus_pod(data):
    fields(data, {"x", "y", "altitude", "items", "map_seed", "no_scattering"})
    x = integer(data["x"], 0, 255)
    y = integer(data["y"], 0, 255)
    if x % 2 != y % 2:
        raise ProtocolError("tile coordinates must have equal parity")
    tokens = [
        "seeded_bonus_pod",
        x,
        y,
        integer(data["altitude"], 0, 7),
        integer(data["items"], 0, 0xFFFFFFFF),
        integer(data["map_seed"], 0, 0xFFFFFFFF),
        boolean(data["no_scattering"]),
    ]
    return " ".join(str(t) for t in tokens) + "\n"


ENCODERS = {
    "world.probe_success.v1": encode_probe_success,
    "world.base_mind_control_cost.v1": encode_base_mind_control_cost,
    "world.council_votes.v1": encode_world_council_votes,
    "score.endgame_rating.v1": encode_endgame_rating,
    "score.scenario_objective_count.v1": encode_scenario_objective_count,
    "technology.ai_valuation_and_selection.v1": encode_tech_ai,
    "map.tile_elevation.v1": encode_tile_elevation,
    "map.tile_climate_edit.v1": encode_tile_climate_edit,
    "map.seeded_bonus_pod.v1": encode_seeded_bonus_pod,
}


def encode_input(algorithm, data):
    if algorithm not in ENCODERS:
        raise ProtocolError(f"Unsupported algorithm: {algorithm}")
    return ENCODERS[algorithm](data)


def run_cases(cases, target):
    rows = "".join(encode_input(case["algorithm"], case["input"]) for case in cases)
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"map-tech-score-{target}-", dir=build) as temporary:
        executable = Path(temporary) / (
            "candidate_map_tech_score.cjs" if target == "wasm" else "candidate_map_tech_score"
        )
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler,
            str(DIRECTORY / "candidate_map_tech_score.cpp"),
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
            raise ProtocolError(
                f"Candidate executable returned {len(lines)} lines for {len(cases)} cases"
            )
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
                "reason": f"Out-of-scope map/tech/score candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-map-tech-score",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/map/MapClimateElevationRules.h",
            "src/game/backend/map/SeededBonusPodRules.h",
            "src/game/backend/technology/TechAiValuationRules.h",
            "src/game/backend/rules/FactionActionScoreRules.h",
            "src/game/backend/council/VoteRules.h",
            "src/game/backend/map/tile/Geometry.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": (
            "Clean-room C++23 tile elevation/climate/seeded-bonus/supply-pod rules, "
            "AI tech valuation and seeded research selection, and probe/mind-control/council/score rules"
        ),
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Map/tech/score candidate adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
