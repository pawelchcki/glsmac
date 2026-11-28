#!/usr/bin/env python3
"""Observe original map clicks and their native tile and viewport effects."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import map_zoom_original as zoom, original, rendered_world_original as anchor
from ui import spatial, workshop_production_original as production
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "map-pick-locations.json"


def settled(driver, vision, ids, screenshot, accepts_target):
    previous = None
    last_error = "waiting for camera target"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(screenshot)
        live = original.native(driver)
        world = ids.state(live, "core")
        base, _, name, camera = anchor.native_scene(driver, live, world)
        if camera["zoom_factor"] != 0:
            raise ProtocolError("original map picking requires its initial zoom")
        if not accepts_target(camera["target_tile_xy"]):
            previous = None
            last_error = f"unexpected camera target {camera['target_tile_xy']}"
            time.sleep(.25)
            continue
        try:
            with vision.Image.open(screenshot) as image:
                if image.size != anchor.VIEWPORT:
                    raise ProtocolError("original map pick requires the declared viewport size")
                label_bounds = zoom.name_glyph_bounds(image.convert("RGB"), vision.vision, name)
                rendered = {
                    "pixel_space": spatial.VIEWPORT_SPACE,
                    "viewport_size": list(image.size),
                    "native_camera": camera,
                    "base_label": {"entity_id": base["id"], "tile_xy": [base["x"], base["y"]],
                                   "tile_offset_bytes": base["tile_offset_bytes"], "bounds": label_bounds},
                }
        except VisionError as error:
            previous = None
            last_error = str(error)
            time.sleep(.25)
            continue
        memory = original.NativeMemory(driver)
        try:
            selection = {
                "mode": memory.image_word(production.MAP_MODE, signed=True),
                "unit_runtime_id": memory.image_word(production.MAP_SELECTION, signed=True),
            }
        finally:
            memory.close()
        state = {"world": world, "map": rendered, "selection": selection}
        if state == previous:
            return state
        previous = state
        time.sleep(.25)
    raise VisionError(f"original map picking did not settle at {screenshot.name}: {last_error}")


def capture(driver, observer, vision, case, path):
    fixture = case["input"]["fixture"]
    maps = driver.work / "game/maps"
    for map_path in maps.iterdir():
        if map_path.is_file() and map_path.suffix.lower() == ".mp":
            map_path.unlink()
    map_data = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)
    first = original.setup(driver, observer, vision, path, fixture["seed"])
    if first["map"] != {"width": fixture["width"], "height": fixture["height"]}:
        raise ProtocolError("original map pointing fixture did not initialize")
    ids = original.Identity(first)
    trace = []

    def checkpoint(identity, accepts_target, **details):
        state = settled(driver, vision, ids, path / f"{identity}.png", accepts_target)
        if trace and state["world"] != trace[0]["world"]:
            raise ProtocolError("an original map action changed the all-player world")
        trace.append({"id": identity, **details, **state})
        (path / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        return state["map"]["native_camera"]["target_tile_xy"]

    home = checkpoint("first-city", lambda target: True)
    for pick in case["input"]["picks"]:
        name, xy = pick["id"], pick["pixel_xy"]
        driver.click(*xy)
        destination = checkpoint(f"{name}-picked", lambda target: target != home, input_xy=xy)
        original.base.raw_key(driver, "BackSpace")
        checkpoint(f"{name}-previous-cursor", lambda target: target == destination)
        original.base.raw_key(driver, "c")
        checkpoint(f"{name}-centered", lambda target: target == home)
    return {"trace": trace}, hashlib.sha256(map_data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original map picking case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix="map-pick-", dir=args.artifacts))
    fingerprint = hashlib.sha256(Path(__file__).read_bytes() + CASES.read_bytes() + zoom.fingerprint().encode()
                                 + production.fingerprint().encode()).hexdigest()
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, path)
        try:
            output, map_hash = capture(driver, observer, vision, case, path)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint, map_sha256=map_hash,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    finally:
        vision.vision.close()
        observer.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
