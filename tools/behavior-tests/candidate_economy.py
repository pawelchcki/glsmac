#!/usr/bin/env python3
"""Run clean-room GLSMAC economy C++23 rule modules through the probe protocol."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from protocol import ProtocolError, decode_json, load_request, write_response


ALGORITHMS = {
    "economy.base_hurry.v1": "base_hurry",
    "economy.stock_social_ratings_and_upheaval.v1": "stock_social",
    "economy.base_energy_allocation.v1": "base_energy",
    "economy.base_eco_damage.v1": "base_eco_damage",
    "economy.garrison_support_psych.v1": "garrison_psych",
}

STOCK_FACTIONS = {
    name: idx
    for idx, name in enumerate((
        "gaians", "hive", "univ", "morgan", "spartans", "believe", "peace",
        "cyborg", "pirates", "drone", "angels", "fungboy", "caretake", "usurper",
    ))
}

ENERGY_FACILITIES = {
    name: 1 << idx
    for idx, name in enumerate((
        "childrens_creche",
        "energy_bank",
        "network_node",
        "biology_lab",
        "hologram_theatre",
        "tree_farm",
        "hybrid_forest",
        "fusion_lab",
        "quantum_lab",
        "research_hospital",
        "nanohospital",
    ))
}

ECO_FACILITIES = {
    name: 1 << idx
    for idx, name in enumerate((
        "tree_farm",
        "hybrid_forest",
        "robotic_assembly_plant",
        "nanoreplicator",
        "quantum_converter",
        "genejack_factory",
        "centauri_preserve",
        "temple_of_planet",
    ))
}

ECO_TILE_ITEMS = {
    name: 1 << idx
    for idx, name in enumerate((
        "road",
        "magtube",
        "mine",
        "solar",
        "farm",
        "soil_enricher",
        "forest",
        "condenser",
        "echelon_mirror",
        "thermal_borehole",
    ))
}

PSYCH_FACILITIES = {
    name: 1 << idx
    for idx, name in enumerate((
        "recreation_commons",
        "hologram_theatre",
        "paradise_garden",
        "research_hospital",
        "punishment_sphere",
        "brood_pit",
    ))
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


def _unique_bitmask(items, mapping, label):
    if not isinstance(items, list):
        raise ProtocolError(f"expected list for {label}")
    mask = 0
    seen = set()
    for item in items:
        if not isinstance(item, str) or item not in mapping:
            raise ProtocolError(f"unknown {label} entry: {item!r}")
        if item in seen:
            raise ProtocolError(f"duplicate {label} entry: {item!r}")
        seen.add(item)
        mask |= mapping[item]
    return mask


def _coord_pair(value, width):
    if not isinstance(value, list) or len(value) != 2:
        raise ProtocolError("expected [x, y] coordinate pair")
    x = _integer(value[0], 0, width - 1)
    y = _integer(value[1], 0, 127)
    if x % 2 != y % 2:
        raise ProtocolError("coordinates must have matching parity")
    return x, y


def encode_input(algorithm, data):
    """Validate the full JSON contract before encoding integers for C++."""
    if algorithm not in ALGORITHMS:
        raise ProtocolError(f"unsupported algorithm: {algorithm}")
    operation = ALGORITHMS[algorithm]

    if operation == "base_hurry":
        _fields(data, {
            "item", "cost_rows", "minerals", "industry", "map_size_level",
            "faction_id", "difficulty", "early_threshold", "faction_hurry_percent",
            "voice_built", "credits", "payment",
        })
        payment = data["payment"]
        if payment is None:
            payment_mode, partial_payment = 0, 0
        elif payment == "full":
            payment_mode, partial_payment = 1, 0
        else:
            payment_mode = 2
            partial_payment = _integer(payment, 0, 1_000_000)
        values = [
            _integer(data["item"], -133, 511),
            _integer(data["cost_rows"], 1, 32),
            _integer(data["minerals"], 0, 1024),
            _integer(data["industry"], -8, 8),
            _integer(data["map_size_level"], 0, 4),
            _integer(data["faction_id"], 1, 7),
            _integer(data["difficulty"], 0, 5),
            _integer(data["early_threshold"], 0, 40),
            _integer(data["faction_hurry_percent"], 10, 300),
            _boolean(data["voice_built"]),
            _integer(data["credits"], 0, 1_000_000),
            payment_mode,
            partial_payment,
        ]
    elif operation == "stock_social":
        _fields(data, {"faction", "current", "proposed", "human", "difficulty"})
        faction = data["faction"]
        if not isinstance(faction, str) or faction not in STOCK_FACTIONS:
            raise ProtocolError(f"unknown stock faction: {faction!r}")
        models = []
        for field in ("current", "proposed"):
            vec = data[field]
            if not isinstance(vec, list) or len(vec) != 4:
                raise ProtocolError(f"expected 4-element model list for {field}")
            models.extend(_integer(item, 0, 3) for item in vec)
        values = [
            STOCK_FACTIONS[faction],
            *models,
            _boolean(data["human"]),
            _integer(data["difficulty"], 0, 5),
        ]
    elif operation == "base_energy":
        _fields(data, {
            "width", "flat", "base_xy", "hq_xy", "faction_id", "efficiency",
            "intake", "convoy_in", "convoy_out", "psych_tenths", "labs_tenths",
            "facilities",
        })
        width = _integer(data["width"], 16, 256)
        if width % 2 != 0:
            raise ProtocolError("expected even map width")
        flat = _boolean(data["flat"])
        bx, by = _coord_pair(data["base_xy"], width)
        if data["hq_xy"] is None:
            has_hq, hx, hy = 0, 0, 0
        else:
            has_hq = 1
            hx, hy = _coord_pair(data["hq_xy"], width)
        psych_tenths = _integer(data["psych_tenths"], 0, 10)
        labs_tenths = _integer(data["labs_tenths"], 0, 10)
        if psych_tenths + labs_tenths > 10:
            raise ProtocolError("psych_tenths + labs_tenths must be at most 10")
        fac_mask = _unique_bitmask(data["facilities"], ENERGY_FACILITIES, "energy facility")
        values = [
            width, flat, bx, by, has_hq, hx, hy,
            _integer(data["faction_id"], 1, 7),
            _integer(data["efficiency"], -6, 8),
            _integer(data["intake"], 0, 12000),
            _integer(data["convoy_in"], 0, 128),
            _integer(data["convoy_out"], 0, 128),
            psych_tenths, labs_tenths, fac_mask,
        ]
    elif operation == "base_eco_damage":
        _fields(data, {
            "minerals", "clean_mineral_modifier", "planet", "difficulty",
            "native_life", "tech_ranking", "transcendent_techs",
            "convoy_in", "convoy_out", "unit_upkeep", "facilities", "tiles",
        })
        tech_ranking = _integer(data["tech_ranking"], 0, 180)
        transcendent_techs = _integer(data["transcendent_techs"], 0, 89)
        if transcendent_techs > tech_ranking:
            raise ProtocolError("transcendent_techs cannot exceed tech_ranking")
        fac_mask = _unique_bitmask(data["facilities"], ECO_FACILITIES, "ecology facility")
        tiles = data["tiles"]
        if not isinstance(tiles, list) or len(tiles) > 21:
            raise ProtocolError("expected at most 21 radius tiles")
        tile_values = [len(tiles)]
        seen_slots = set()
        for tile in tiles:
            _fields(tile, {"slot", "worked", "items"})
            slot = _integer(tile["slot"], 0, 20)
            if slot in seen_slots:
                raise ProtocolError(f"duplicate tile slot: {slot}")
            seen_slots.add(slot)
            worked = _boolean(tile["worked"])
            item_mask = _unique_bitmask(tile["items"], ECO_TILE_ITEMS, "tile item")
            tile_values.extend([slot, worked, item_mask])
        values = [
            _integer(data["minerals"], 0, 200),
            _integer(data["clean_mineral_modifier"], 0, 64),
            _integer(data["planet"], -6, 6),
            _integer(data["difficulty"], 0, 5),
            _integer(data["native_life"], 0, 2),
            tech_ranking, transcendent_techs,
            _integer(data["convoy_in"], 0, 16),
            _integer(data["convoy_out"], 0, 16),
            _integer(data["unit_upkeep"], 0, 32),
            fac_mask,
            *tile_values,
        ]
    else:  # garrison_psych
        _fields(data, {
            "population", "support", "police", "talent", "difficulty",
            "psych", "faction_base_count", "units", "facilities",
        })
        fac_mask = _unique_bitmask(data["facilities"], PSYCH_FACILITIES, "psych facility")
        units = data["units"]
        if not isinstance(units, list) or len(units) > 16:
            raise ProtocolError("expected 0..16 garrison units")
        unit_codes = []
        for unit in units:
            if not isinstance(unit, str) or unit not in GARRISON_UNITS:
                raise ProtocolError(f"unknown garrison unit kind: {unit!r}")
            unit_codes.append(GARRISON_UNITS[unit])
        values = [
            _integer(data["population"], 1, 16),
            _integer(data["support"], -6, 6),
            _integer(data["police"], -6, 6),
            _integer(data["talent"], -4, 4),
            _integer(data["difficulty"], 0, 5),
            _integer(data["psych"], 0, 80),
            _integer(data["faction_base_count"], 1, 96),
            fac_mask,
            len(unit_codes),
            *unit_codes,
        ]

    return operation + " " + " ".join(str(v) for v in values) + "\n"


def run_cases(cases, target):
    rows = "".join(encode_input(case["algorithm"], case["input"]) for case in cases)
    build = DIRECTORY / ".build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"candidate-economy-{target}-", dir=build) as temporary:
        executable = Path(temporary) / ("candidate_economy.cjs" if target == "wasm" else "candidate_economy")
        compiler = os.environ.get("EMXX", "em++") if target == "wasm" else os.environ.get("CXX", "c++")
        command = [
            compiler,
            str(DIRECTORY / "candidate_economy.cpp"),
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
                "reason": f"Unknown economy candidate contract: {case['algorithm']}",
            })
    write_response({
        "name": "glsmac-economy",
        "kind": "candidate",
        "target": args.target,
        "sources": [
            "src/game/backend/base/HurryCostRules.h",
            "src/game/backend/faction/SocialEngineeringRules.h",
            "src/game/backend/base/EnergyAllocationRules.h",
            "src/game/backend/ecology/EcoDamageRules.h",
            "src/game/backend/base/GarrisonPsychRules.h",
        ],
        "algorithms": list(ALGORITHMS),
        "scope": "Clean-room C++23 economy rules for base hurry, stock social ratings/upheaval, base energy allocation, base eco-damage, and garrison support/psych",
    }, results)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Economy candidate adapter failed: {error}", file=sys.stderr)
        sys.exit(1)
