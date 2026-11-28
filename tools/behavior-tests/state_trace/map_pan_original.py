#!/usr/bin/env python3
"""Observe original rendered map anchors during a single edge pan and recenter."""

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
from state_trace import map_zoom_original as zoom, original, rendered_world_original as anchor
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "map-pan-locations.json"
PROFILE = "rendered-map-pan-v1"


def fingerprint():
    digest = hashlib.sha256(zoom.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def move_pointer(driver, xy):
    subprocess.run(["xdotool", "mousemove", *map(str, xy)], env=driver.env, check=True, timeout=5)


def scroll_at_edge(driver, args):
    memory = original.NativeMemory(driver)
    try:
        # The two signed camera target coordinates follow the zoom field.
        target_address = memory.address(anchor.MAP_CONSOLE + anchor.CAMERA_FIELDS + 4)
        before = memory.read(target_address, 8)
        try:
            move_pointer(driver, args["edge_xy"])
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                if memory.read(target_address, 8) != before:
                    return
                time.sleep(.002)
            raise ProtocolError("original edge pointer did not move the native camera target")
        finally:
            move_pointer(driver, args["park_xy"])
    finally:
        memory.close()


def observe(driver, vision, identities, frame, previous_target):
    previous, error = None, None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = original.native(driver)
        state = identities.state(raw, "core")
        base, unit, name, camera = anchor.native_scene(driver, raw, state)
        if camera["zoom_factor"] != 0:
            raise ProtocolError("original edge pan requires fixed zoom zero")
        if previous_target is not None and camera["target_tile_xy"] == previous_target:
            previous = None
            time.sleep(.25)
            continue
        with vision.Image.open(frame) as screenshot:
            try:
                observed = zoom.measurement(screenshot.convert("RGB"), vision.vision, base, unit, name, camera)
            except VisionError as failure:
                previous, error = None, failure
                time.sleep(.25)
                continue
        current = dict(state, rendered_map=observed)
        if previous == current:
            return current
        previous = current
        time.sleep(.35)
    raise ProtocolError(f"original map pan checkpoint did not settle at {frame}: {error}")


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
        previous_target = None
        for action in case["input"]["actions"]:
            identifier = action["id"]
            if action["kind"] == "pointer-edge":
                scroll_at_edge(driver, action["args"])
            elif action["kind"] == "recenter":
                original.base.raw_key(driver, action["args"]["key"])
            state = observe(driver, vision, identities, path / f"{identifier}.png", previous_target)
            previous_target = state["rendered_map"]["native_camera"]["target_tile_xy"]
            world = {key: value for key, value in state.items() if key != "rendered_map"}
            if initial_world is None:
                initial_world = world
            elif world != initial_world:
                raise ProtocolError("original pan input changed the observed all-player world state")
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
        raise ProtocolError("undeclared original painted map pan input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="map-pan-", dir=args.artifacts))
    case, = cases
    path = root / case["id"]
    path.mkdir()
    metadata, output = capture(case, args, path)
    if fingerprint() != initial:
        raise ProtocolError("original map pan recorder changed during execution")
    write_response(dict(metadata, contract=PROFILE, algorithm=ALGORITHM, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"original map pan capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
