#!/usr/bin/env python3
"""Link two painted world landmarks to observed original native cell locations."""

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
from state_trace import original
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from state_trace.world_locations_original import MAP_HALF_WIDTH, MAP_RECORD_BYTES, MAP_TILE_POINTER
from ui import spatial
from ui.vision import VisionError, consensus


CASES = Path(__file__).with_name("cases") / "rendered-world-anchors.json"
PROFILE = "rendered-world-anchors-v1"
HUMAN = "player:1"
MAP_CONSOLE = 0x009156B0
CAMERA_FIELDS = 0x1DD98
VIEWPORT = (1024, 768)
MAP_IMAGE = (0, 0, 1024, 510)
BASE_NAME_BAND = (0, 329, 1024, 342)
BASE_LABEL_COLOR = (16, 228, 0)
SCOUT_HIGHLIGHT_COLOR = (235, 235, 235)
BASES_ADDRESS = 0x0097D040
BASE_RECORD_BYTES = 308
BASE_NAME_OFFSET = 19


def fingerprint():
    digest = hashlib.sha256(original.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, Path(spatial.__file__),
                 Path(__file__).with_name("world_locations_original.py")):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def native_scene(driver, raw, state):
    own_base, = [base for base in raw["bases"] if base["owner"] == 1]
    base, = [base for base in state["bases"] if base["owner"] == HUMAN]
    unit, = [unit for unit in state["units"] if unit["owner"] == HUMAN]
    if unit["prototype"] != "scout-patrol":
        raise ProtocolError("original map anchor fixture requires the single human Scout Patrol")
    memory = original.NativeMemory(driver)
    try:
        start = memory.address(MAP_CONSOLE + CAMERA_FIELDS)
        camera = struct.unpack("<11i", memory.read(start, 44))
        half_width = memory.image_word(MAP_HALF_WIDTH)
        if half_width * 2 != state["map"]["width"]:
            raise ProtocolError("original map-anchor grid has inconsistent native width")
        tile_pointer = memory.image_word(MAP_TILE_POINTER)
        name_address = BASES_ADDRESS + own_base["runtime_id"] * BASE_RECORD_BYTES + BASE_NAME_OFFSET
        name = memory.text(memory.address(name_address))
        for kind, entities in (("bases", state["bases"]), ("units", state["units"])):
            for actor in entities:
                offset = (half_width * actor["y"] + actor["x"] // 2) * MAP_RECORD_BYTES
                actor["tile_offset_bytes"] = offset
                visible = bool(memory.read(tile_pointer + offset + 4, 1)[0] & 2)
                if visible != (actor["owner"] == HUMAN):
                    raise ProtocolError(f"original {kind} visibility differs from the declared one-local-actor scope")
        return base, unit, name, {
            "zoom_factor": camera[0],
            "target_tile_xy": list(camera[1:3]),
            "top_left_tile_xy": list(camera[3:5]),
            "pixel_origin_xy": list(camera[5:7]),
            "pixels_per_tile_xy": [camera[7], camera[9]],
            "pixels_per_half_tile_xy": [camera[8], camera[10]],
        }
    finally:
        memory.close()


def read_name(image, ocr, bbox):
    crop = image.crop(bbox)
    mask = ocr.Image.new("L", crop.size, 255)
    mask.putdata([0 if pixel == BASE_LABEL_COLOR else 255 for pixel in crop.getdata()])
    mask = ocr.ImageOps.expand(mask, 8, 255)
    return consensus([
        ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.NEAREST))
        for scale in (3, 4, 5)
    ])


def anchors(image, ocr, base, unit, native_name):
    if image.size != VIEWPORT:
        raise ProtocolError("original map-anchor case requires a 1024x768 viewport")
    base_bounds = spatial.measure_bounds(image, BASE_NAME_BAND, lambda pixel: pixel == BASE_LABEL_COLOR)
    display_name = read_name(image, ocr, base_bounds)
    if display_name != native_name.upper():
        raise VisionError("original painted city name did not match the observed native city")
    scout_bounds = spatial.measure_bounds(image, MAP_IMAGE, lambda pixel: pixel == SCOUT_HIGHLIGHT_COLOR)
    if scout_bounds[2] - scout_bounds[0] > 30 or scout_bounds[3] - scout_bounds[1] > 40:
        raise VisionError("original map has more than the bounded Scout highlight region")
    return {
        "pixel_space": spatial.VIEWPORT_SPACE,
        "viewport_size": list(VIEWPORT),
        "elements": [
            {"kind": "base-name-glyphs", "entity_id": base["id"], "text": display_name,
             "tile_xy": [base["x"], base["y"]], "tile_offset_bytes": base["tile_offset_bytes"],
             "bounds": base_bounds},
            {"kind": "scout-highlight-pixels", "entity_id": unit["id"],
             "tile_xy": [unit["x"], unit["y"]], "tile_offset_bytes": unit["tile_offset_bytes"],
             "bounds": scout_bounds},
        ],
    }


def observe(driver, vision, identities, frame, expected_x):
    previous, error = None, None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = original.native(driver)
        if raw["turn"] != 1:
            raise ProtocolError("original map-anchor case advanced beyond Mission Year 2101")
        state = identities.state(raw, "core")
        base, unit, name, camera = native_scene(driver, raw, state)
        if (unit["x"], unit["y"]) != (expected_x, 67):
            previous = None
            time.sleep(.25)
            continue
        with vision.Image.open(frame) as screenshot:
            try:
                observed = anchors(screenshot.convert("RGB"), vision.vision, base, unit, name)
            except VisionError as failure:
                previous, error = None, failure
                time.sleep(.25)
                continue
        state["rendered_map"] = dict(observed, native_camera=camera)
        if state == previous:
            return state
        previous = state
        time.sleep(.35)
    raise ProtocolError(f"original map-anchor checkpoint did not settle at {frame}: {error}")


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
        initial = original.setup(driver, observer, vision, path, fixture["reference_rng_seed"])
        identities = original.Identity(initial)
        output = {"checkpoints": []}
        for action in case["input"]["actions"]:
            kind, identifier = action["kind"], action["id"]
            if kind == "move-scout-east":
                original.base.raw_key(driver, "KP_Right")
            state = observe(driver, vision, identities, path / f"{identifier}.png",
                            19 if kind == "snapshot" else 21)
            output["checkpoints"].append({"id": identifier, "after_action": identifier, "state": state})
            (path / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
        validate_reference_output(output, case["input"])
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output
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
        raise ProtocolError("undeclared original painted map-anchor input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="map-anchors-", dir=args.artifacts))
    case, = cases
    path = root / case["id"]
    path.mkdir()
    metadata, output = capture(case, args, path)
    if fingerprint() != initial:
        raise ProtocolError("original map-anchor recorder changed during execution")
    write_response(dict(metadata, contract=PROFILE, algorithm=ALGORITHM, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"original painted map-anchor capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
