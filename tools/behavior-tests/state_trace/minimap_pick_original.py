#!/usr/bin/env python3
"""Measure original lower map input, native camera, and painted viewport markers."""

import argparse
import hashlib
from itertools import groupby
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import map_zoom_original as zoom, original, rendered_world_original as anchors
from ui import lower_hud_widget_tree_original as hud
from ui import spatial
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "minimap-pick-locations.json"
SIZE = (1024, 768)
WHITE = (255, 255, 255)
DETAIL_GRID = (13, 28, 48)


def painted_world_frame(image, viewport):
    """Follow the long top stroke and its left edge within the native surface."""
    x1, y1, x2, y2 = viewport
    pixels = image.load()
    for top in range(y1, y2):
        for white, run in groupby(range(x1, x2), lambda x: pixels[x, top] == WHITE):
            if not white:
                continue
            stroke = list(run)
            if len(stroke) < 100:
                continue
            left, right = stroke[0], stroke[-1] + 1
            bottom = top + 1
            while bottom < y2 and pixels[left, bottom] == WHITE:
                bottom += 1
            if bottom - top >= 25:
                return [left, top, right, bottom]
    raise VisionError("Original World Map viewport frame is not painted")


def settled(driver, path, context, ids, widget_roles, stage, world, accepts_target):
    previous = None
    last_error = "waiting for original lower map"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(path)
        live = original.native(driver)
        if live != world:
            raise ProtocolError("Original lower map action changed the observed all-player world")
        state = ids.state(live, "core")
        base, _, name, camera = anchors.native_scene(driver, live, state)
        if camera["zoom_factor"] != 0 or not accepts_target(camera["target_tile_xy"]):
            previous = None
            last_error = f"unexpected native camera {camera['target_tile_xy']}"
            time.sleep(.25)
            continue
        tree = hud.read_tree(driver, widget_roles)
        visible = [node for node in tree if node["id"] in ("world-map", "detail-map") and node["subtree_visible"]]
        try:
            if [node["id"] for node in visible] != [stage["surface"]]:
                raise VisionError("Original lower map surface has not switched")
            window = visible[0]["viewport_bounds"]
            with context.Image.open(path) as frame:
                image = frame.convert("RGB")
            if image.size != SIZE:
                raise ProtocolError("Original lower map viewport size differs")
            context.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
            if stage["surface"] == "world-map":
                pixels = painted_world_frame(image, window)
                measurement = "viewport-frame-pixels"
            else:
                pixels = spatial.measure_bounds(image, window, lambda pixel: pixel == DETAIL_GRID)
                measurement = "grid-line-pixels"
            try:
                label = zoom.name_glyph_bounds(image, context.vision, name)
            except VisionError:
                label = None
            if (label is not None) != stage["base_label_visible"]:
                raise VisionError("Original base label presence has not settled")
            result = {
                "camera": camera,
                "surface": {"id": stage["surface"], "native_bounds": window,
                            "painted_bounds": pixels, "measurement": measurement},
                "base_label": {"entity": base["id"], "tile_xy": [base["x"], base["y"]], "bounds": label},
            }
            if result == previous:
                return result
            previous = result
            last_error = "Original lower map geometry has not settled"
        except VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(.25)
    raise VisionError(f"Original lower map checkpoint {path.name} timed out: {last_error}")


def capture(driver, observer, context, case, path):
    maps = driver.work / "game/maps"
    for old_map in maps.iterdir():
        if old_map.is_file() and old_map.suffix.lower() == ".mp":
            old_map.unlink()
    map_data = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)
    world = original.setup(driver, observer, context, path, case["input"]["seed"])
    ids, widget_roles = original.Identity(world), {}
    trace = []
    home = None
    for stage in case["input"]["steps"]:
        identity, action = stage["id"], stage.get("input")
        if isinstance(action, list):
            driver.click(*action)
        elif action:
            original.base.raw_key(driver, action)
        def accepts_target(target):
            return home is None or (target != home) == stage["camera_moves"]

        data = settled(driver, path / f"{identity}.png", context, ids, widget_roles,
                       stage, world, accepts_target)
        if home is None:
            home = data["camera"]["target_tile_xy"]
        trace.append({"id": identity, **data})
    output = {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "world": world, "trace": trace}
    return output, hashlib.sha256(map_data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original lower map location case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original lower map location captures: {path}", file=sys.stderr, flush=True)
    sources = (Path(__file__), CASES, Path(spatial.__file__))
    fingerprint = hashlib.sha256(b"".join(source.read_bytes() for source in sources) + zoom.fingerprint().encode()
                                 + hud.fingerprint().encode()).hexdigest()
    observer = original.base.FactionVision()
    context = original.transport.base.ContextVision()
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, path)
        try:
            output, map_hash = capture(driver, observer, context, case, path)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint, map_sha256=map_hash,
                        ocr_version=context.vision.version, ocr_model_sha256=context.vision.model_sha256)
    finally:
        context.vision.close()
        observer.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
