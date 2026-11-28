#!/usr/bin/env python3
"""Observe painted base and Scout locations during original map zoom controls."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, write_response
from state_trace import original, rendered_world_original as anchor
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "map-zoom-locations.json"
PROFILE = "rendered-map-zoom-v1"


def fingerprint():
    digest = hashlib.sha256(anchor.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def name_glyph_bounds(image, ocr, native_name):
    left, top, right, bottom = anchor.MAP_IMAGE
    color = anchor.BASE_LABEL_COLOR
    pixels = image.load()
    start = None
    name_bounds = []
    for y in range(top, bottom + 1):
        if y < bottom and any(pixels[x, y] == color for x in range(left, right)):
            if start is None:
                start = y
        elif start is not None:
            bounds = spatial.measure_bounds(image, (left, start, right, y), lambda rgb: rgb == color)
            start = None
            try:
                if anchor.read_name(image, ocr, bounds) == native_name.upper():
                    name_bounds.append(bounds)
            except VisionError:
                continue
    if len(name_bounds) != 1:
        raise VisionError("original map zoom frame did not have a unique matching painted city name")
    return name_bounds[0]


def measurement(image, ocr, base, unit, name, camera):
    if image.size != anchor.VIEWPORT:
        raise ProtocolError("original map zoom requires a 1024x768 viewport")
    base_bounds = name_glyph_bounds(image, ocr, name)
    scout_bounds = spatial.measure_bounds(
        image, anchor.MAP_IMAGE, lambda rgb: rgb == anchor.SCOUT_HIGHLIGHT_COLOR,
    )
    if scout_bounds[2] - scout_bounds[0] > 40 or scout_bounds[3] - scout_bounds[1] > 50:
        raise VisionError("original map zoom frame has excess white highlight pixels")
    return {
        "pixel_space": spatial.VIEWPORT_SPACE,
        "viewport_size": list(image.size),
        "native_camera": camera,
        "elements": [
            {"kind": "base-name-glyphs", "entity_id": base["id"], "text": name.upper(),
             "tile_xy": [base["x"], base["y"]], "tile_offset_bytes": base["tile_offset_bytes"],
             "bounds": base_bounds},
            {"kind": "scout-highlight-pixels", "entity_id": unit["id"],
             "tile_xy": [unit["x"], unit["y"]], "tile_offset_bytes": unit["tile_offset_bytes"],
             "bounds": scout_bounds},
        ],
    }


def observe(driver, vision, identities, frame, previous_zoom):
    previous, error = None, None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = original.native(driver)
        state = identities.state(raw, "core")
        base, unit, name, camera = anchor.native_scene(driver, raw, state)
        if previous_zoom is not None and camera["zoom_factor"] == previous_zoom:
            previous = None
            time.sleep(.25)
            continue
        with vision.Image.open(frame) as screenshot:
            try:
                observed = measurement(screenshot.convert("RGB"), vision.vision, base, unit, name, camera)
            except VisionError as failure:
                previous, error = None, failure
                time.sleep(.25)
                continue
        current = dict(state, rendered_map=observed)
        if previous == current:
            return current
        previous = current
        time.sleep(.35)
    raise ProtocolError(f"original map zoom checkpoint did not settle at {frame}: {error}")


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
        initial = original.setup(driver, observer, vision, path, case["input"]["fixture"]["reference_rng_seed"])
        identities = original.Identity(initial)
        output = {"checkpoints": []}
        initial_world = None
        previous_zoom = None
        for action in case["input"]["actions"]:
            identifier = action["id"]
            if action["kind"] == "map-zoom":
                original.base.raw_key(driver, action["args"]["key"])
            state = observe(driver, vision, identities, path / f"{identifier}.png", previous_zoom)
            previous_zoom = state["rendered_map"]["native_camera"]["zoom_factor"]
            world = {key: value for key, value in state.items() if key != "rendered_map"}
            if initial_world is None:
                initial_world = world
            elif world != initial_world:
                raise ProtocolError("original zoom input changed the observed all-player world state")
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
    if cases != read_json(CASES)["cases"]:
        raise ProtocolError("undeclared original painted map zoom input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="map-zoom-", dir=args.artifacts))
    case, = cases
    path = root / case["id"]
    path.mkdir()
    metadata, output = capture(case, args, path)
    if fingerprint() != initial:
        raise ProtocolError("original map zoom recorder changed during execution")
    write_response(dict(metadata, contract=PROFILE, algorithm=ALGORITHM, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"original map zoom capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
