#!/usr/bin/env python3
"""Inventory native original map-tile and entity locations without viewport projection."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_opening_original as opening
from state_trace import original
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "world-locations.json"
PROFILE = "native-world-locations-v1"
MAP_HALF_WIDTH = 0x0068FAF0
MAP_TILE_COUNT = 0x00949884
MAP_TILE_POINTER = 0x0094A30C
MAP_RECORD_BYTES = 44
TILES_PER_READ = 11  # Keep every owned-mapping read inside the 512-byte guard.
TILE_COLUMNS = (
    "address_offset_bytes", "x", "y", "climate", "contour", "region", "visibility_mask",
    "territory_owner_slot", "occupant_slot", "items", "landmarks",
)
BASE_PRESENT = 1
VEHICLE_PRESENT = 2


def fingerprint():
    digest = hashlib.sha256(opening.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def tiles_at_checkpoint(driver, geometry):
    width, height = geometry["width"], geometry["height"]
    memory = original.NativeMemory(driver)
    tiles = []
    try:
        half_width = memory.image_word(MAP_HALF_WIDTH)
        tile_count = memory.image_word(MAP_TILE_COUNT)
        if (width, height) != (40, 80) or width != 2 * half_width or tile_count != half_width * height:
            raise ProtocolError("original world location map dimensions differ from the declared native grid")
        base = memory.image_word(MAP_TILE_POINTER)
        if base == 0:
            raise ProtocolError("original map tile array is absent")
        for start in range(0, tile_count, TILES_PER_READ):
            size = min(TILES_PER_READ, tile_count - start)
            block = memory.read(base + start * MAP_RECORD_BYTES, size * MAP_RECORD_BYTES)
            for index in range(size):
                offset = index * MAP_RECORD_BYTES
                position = start + index
                y, column = divmod(position, half_width)
                x = column * 2 + y % 2
                climate, contour, occupants, region, visibility, _, _, owner, items, landmarks = (
                    struct.unpack_from("<7BbII", block, offset)
                )
                tiles.append([
                    position * MAP_RECORD_BYTES, x, y, climate, contour, region, visibility, owner,
                    occupants & 15, items, landmarks,
                ])
        if memory.image_word(MAP_TILE_POINTER) != base:
            raise ProtocolError("original map tile storage changed during observation")
        return {
            "native_half_width": half_width, "native_tile_count": tile_count,
            "tile_record_bytes": MAP_RECORD_BYTES, "tile_columns": list(TILE_COLUMNS), "tiles": tiles,
        }
    finally:
        memory.close()


def locate(state, locations):
    tiles = locations["tiles"]
    by_xy = {(tile[1], tile[2]): tile for tile in tiles}
    factions = {
        player["id"]: {"base_ids": [], "unit_ids": [], "territory_tile_offsets_bytes": []}
        for player in state["players"]
    }
    for tile in tiles:
        owner = factions.get(f"player:{tile[7]}")
        if owner is not None:
            owner["territory_tile_offsets_bytes"].append(tile[0])

    checks = {
        "players": len(state["players"]), "unique_tile_coordinates": len(by_xy),
        "native_tiles_read": len(tiles),
    }
    for field, identity, flag in (("bases", "base_ids", BASE_PRESENT), ("units", "unit_ids", VEHICLE_PRESENT)):
        entities = state[field]
        offsets = set()
        for entity in entities:
            tile = by_xy.get((entity["x"], entity["y"]))
            if tile is None:
                raise ProtocolError("original entity position does not resolve to a valid tile")
            entity["tile_offset_bytes"] = tile[0]
            factions[entity["owner"]][identity].append(entity["id"])
            offsets.add(tile[0])
        flagged = {tile[0] for tile in tiles if tile[9] & flag}
        checks[f"{field}_located"] = len(entities)
        checks[f"{field}_flagged_tile_matches"] = len(offsets & flagged)
        checks[f"{field}_tiles_missing_native_flag"] = sorted(offsets - flagged)
        checks[f"{field}_tiles_with_only_native_flag"] = sorted(flagged - offsets)
    if len(by_xy) != locations["native_tile_count"]:
        raise ProtocolError("original map tile coordinate census did not cover the native grid")
    locations["factions"] = factions
    locations["coverage_counts"] = checks
    state["world_locations"] = locations
    return state


def stable_census(driver, identities, expected_turn):
    previous = None
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        raw = original.native(driver)
        if raw["turn"] != expected_turn:
            raise ProtocolError("unexpected original turn during world location census")
        state = opening.opening_state(driver, raw, identities)
        observed = locate(state, tiles_at_checkpoint(driver, state["map"]))
        if observed == previous:
            return observed
        previous = observed
        time.sleep(.35)
    raise ProtocolError("original world and tile census did not settle")


def capture(case, args, path):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, path)
        maps = driver.work / "game/maps"
        for candidate in maps.glob("*"):
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        fixture = case["input"]["fixture"]
        first = original.setup(driver, observer, vision, path, fixture["reference_rng_seed"])
        identities = original.Identity(first)
        output = {"checkpoints": []}
        turn = first["turn"]
        for action in case["input"]["actions"]:
            kind, identifier = action["kind"], action["id"]
            if kind == "hold-all-ready-human-units":
                original.timing.hold_units(driver)
                opening.wait_turn_complete(driver, vision, path / f"{identifier}.png")
            elif kind == "end-turn":
                turn += 1
                opening.next_turn(driver, vision, path, identifier, turn)
            state = stable_census(driver, identities, turn)
            output["checkpoints"].append({"id": identifier, "after_action": identifier, "state": state})
            (path / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
        validate_reference_output(output, case["input"])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    cases = load_request()["cases"]
    declared = read_json(CASES)["cases"]
    if any(case not in declared for case in cases):
        raise ProtocolError("undeclared original world location input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="world-locations-", dir=args.artifacts))
    metadata = None
    results = []
    for case in cases:
        path = root / case["id"]
        path.mkdir()
        current, output = capture(case, args, path)
        if metadata is not None and current != metadata:
            raise ProtocolError("original world location runtime or sources changed across cases")
        metadata = current
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("original world location recorder changed during execution")
    write_response(dict(metadata, contract=PROFILE, algorithm=ALGORITHM, adapter_sha256=initial), results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"original world location capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
