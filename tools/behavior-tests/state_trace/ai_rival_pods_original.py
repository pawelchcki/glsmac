#!/usr/bin/env python3
"""Observe rival Colony Pod production and travel on a declared farm/resource map."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_rival_expansion_stock_original as stock, original
from state_trace import world_locations_original as locations
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "ai-rival-pods.json"
PROFILE = "ai-rival-pods-v1"
MAP_RECORD_START = 15 + 0xAA4
MAP_ITEM_OFFSET = 8
FARM = 0x8000
BONUS_RESOURCE = 0x400
NUTRIENT_RESOURCE = 0x20000000
MINERAL_RESOURCE = 0x20000
RAINY = 0x10


def fingerprint():
    digest = hashlib.sha256(stock.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, Path(locations.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def farm_resource_map(mineral_sites):
    data = bytearray(original.base.arid_map())
    for index in range(1600):
        y, column = divmod(index, 20)
        x = 2 * column + y % 2
        address = MAP_RECORD_START + locations.MAP_RECORD_BYTES * index
        resource = MINERAL_RESOURCE if (x, y) in mineral_sites else NUTRIENT_RESOURCE
        data[address] |= RAINY
        struct.pack_into("<I", data, address + MAP_ITEM_OFFSET, FARM | BONUS_RESOURCE | resource)
    return bytes(data)


def read_initial_census(driver, raw, mineral_sites):
    tiles = locations.tiles_at_checkpoint(driver, raw["map"])["tiles"]
    mineral_tiles = {(tile[1], tile[2]) for tile in tiles if tile[9] & MINERAL_RESOURCE}
    occupied_centers = {(base["x"], base["y"]) for base in raw["bases"]}
    counts = {
        "map_tiles": len(tiles),
        "rainy_tiles": sum(bool(tile[3] & RAINY) for tile in tiles),
        "farm_tiles": sum(bool(tile[9] & FARM) for tile in tiles),
        "nutrient_resource_tiles": sum(bool(tile[9] & NUTRIENT_RESOURCE) for tile in tiles),
        "mineral_resource_tiles": len(mineral_tiles),
    }
    expected = {"map_tiles": 1600, "rainy_tiles": 0, "farm_tiles": 1600,
                "nutrient_resource_tiles": 1593, "mineral_resource_tiles": 7}
    if counts != expected or mineral_tiles != mineral_sites or occupied_centers != mineral_sites:
        raise ProtocolError("original farm/resource fixture failed native tile or initial base readback")
    counts["mineral_sites_xy"] = [list(site) for site in sorted(mineral_tiles)]
    return counts


class ColonyVision(stock.ColonyVision):
    def close_known_prompt(self, driver, image):
        if super().close_known_prompt(driver, image):
            return True
        try:
            self.require_text(image, (315, 127, 525, 145), "GAIAN SCIENTISTS DISCOVER BIOGENETICS")
            if self.monuments_button(image) != "BACK":
                return False
        except VisionError:
            return False
        driver.click(920, 758)
        self.monuments_open = True
        return True


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = ColonyVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        maps = driver.work / "game/maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        fixture = case["input"]["fixture"]
        mineral_sites = {tuple(site) for site in fixture["mineral_resource_sites"]}
        map_data = farm_resource_map(mineral_sites)
        (maps / "PLANET.MP").write_bytes(map_data)
        raw = original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        first_census = read_initial_census(driver, raw, mineral_sites)
        turn = raw["turn"]
        declared = {point["after_action"]: point["id"] for point in case["input"]["checkpoints"]}
        actions = case["input"]["actions"]
        starting_bases = {(city["owner"], city["x"], city["y"]) for city in raw["bases"]}
        if len(starting_bases) != 7:
            raise ProtocolError("original rival Colony Pod fixture requires seven initial bases")
        output = {"checkpoints": []}
        for action in actions:
            identifier = action["id"]
            if action["kind"] == "hold-human-and-end-turn":
                turn += 1
                raw = stock.advance_round(driver, vision, directory, identifier, turn)
            current_bases = {(city["owner"], city["x"], city["y"]) for city in raw["bases"]}
            if current_bases != starting_bases or len(current_bases) != len(raw["bases"]):
                raise ProtocolError("original rival Colony Pod trace changed the base inventory")
            state = stock.colony_state(driver, raw)
            if identifier == "first-city":
                state["initial_tile_census"] = first_census
            if identifier in declared:
                output["checkpoints"].append({"id": declared[identifier], "after_action": identifier, "state": state})
                (directory / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
            (directory / f"{identifier}.native.json").write_text(json.dumps(raw, indent=2) + "\n")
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
    if cases != read_json(CASES)["cases"]:
        raise ProtocolError("undeclared original rival Colony Pod trace input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ai-rival-pods-", dir=args.artifacts))
    case, = cases
    directory = work / case["id"]
    directory.mkdir()
    metadata, output = capture(case, args, directory)
    if fingerprint() != initial:
        raise ProtocolError("original rival Colony Pod recorder changed during execution")
    write_response(dict(metadata, contract=ALGORITHM, profile=PROFILE, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"original AI rival Colony Pod capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
