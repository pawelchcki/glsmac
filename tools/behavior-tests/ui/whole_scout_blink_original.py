#!/usr/bin/env python3
"""Measure original selected Scout animation before and after Whole Unit Blinks."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time

from PIL import ImageChops

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from state_trace import rendered_world_original as rendered
from ui import audio_visual_locations_original as preferences, spatial


UI = Path(__file__).resolve().parent
CASES = UI / "cases/whole-scout-blink.json"
DOCUMENT = UI / "whole-scout-blink.md"
ALGORITHM = "ui.whole_scout_blink.v1"
SCOUT_SEARCH = (460, 240, 593, 331)


def fingerprint():
    digest = sha256(preferences.fingerprint().encode() + rendered.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_cycle(driver, vision, directory, name, original_world, seconds):
    start = time.monotonic()
    images = {}
    samples = []
    while time.monotonic() - start < seconds:
        frame = directory / f"{name}-{len(samples):03d}.png"
        driver.snapshot(frame)
        with vision.Image.open(frame) as screenshot:
            if screenshot.size != rendered.VIEWPORT:
                raise ProtocolError("Original blink frame does not use the declared viewport")
            image = screenshot.convert("RGB").crop(rendered.MAP_IMAGE)
        digest = sha256(image.tobytes()).hexdigest()
        images.setdefault(digest, image)
        samples.append([round(time.monotonic() - start, 4), digest])
        time.sleep(.045)
    (directory / f"{name}-samples.json").write_text(json.dumps(samples, indent=2) + "\n")
    if original.native(driver) != original_world:
        raise ProtocolError("The original selected Scout or another actor changed during frame sampling")
    transitions = sum(a[1] != b[1] for a, b in zip(samples, samples[1:]))
    if len(images) != 2 or transitions < 4:
        raise ProtocolError(f"Original Scout animation did not show two recurring map frames at {name}")
    return images


def observed_frame(frame, digest):
    left, top, right, bottom = SCOUT_SEARCH
    pixels = frame.load()
    points = [(x, y) for x in range(left, right) for y in range(top, bottom)
              if pixels[x, y] == rendered.SCOUT_HIGHLIGHT_COLOR]
    highlight = None
    if points:
        highlight = [min(x for x, _ in points), min(y for _, y in points),
                     max(x for x, _ in points) + 1, max(y for _, y in points) + 1]
    return {"map_frame_sha256": digest, "highlight_pixels": len(points), "highlight_bounds": highlight}


def changed_pixels(first, second):
    changed = ImageChops.difference(first, second)
    bounds = changed.getbbox()
    if not bounds:
        raise ProtocolError("Original Scout animation frames did not change")
    left, top, right, bottom = bounds
    x1, y1, x2, y2 = SCOUT_SEARCH
    if not x1 <= left < right <= x2 or not y1 <= top < bottom <= y2:
        raise ProtocolError("Original map changes extend outside the declared Scout region")
    values = changed.crop(bounds).tobytes()
    count = sum(any(rgb) for rgb in zip(values[::3], values[1::3], values[2::3], strict=True))
    return {"bounds": list(bounds), "pixel_count": count}


def capture(case, args, directory):
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        config = case["input"]
        world = original.setup(driver, observer, vision, directory, config["reference_rng_seed"])
        identity = original.Identity(world)
        base, scout, _, camera = rendered.native_scene(driver, world, identity.state(world, "core"))
        if (camera["target_tile_xy"] != config["selected_tile"] or [scout["x"], scout["y"]] != config["selected_tile"]
                or [base["x"], base["y"]] != config["selected_tile"]):
            raise ProtocolError("Original blink fixture does not select the expected Scout on the home tile")
        trace = []

        def sample(name, enabled):
            frames = read_cycle(driver, vision, directory, name, world, config["sample_seconds"])
            current = rendered.native_scene(driver, world, identity.state(world, "core"))[-1]
            if current != camera:
                raise ProtocolError("Original map camera changed during selected Scout sampling")
            point = {"id": name, "whole_unit_blinks": enabled, "map_bounds": list(rendered.MAP_IMAGE),
                     "camera": current}
            trace.append(point)
            return point, frames

        def panel(name, state):
            observation = preferences.observe(driver, directory / f"{name}.png", vision, state, world)
            trace.append({"id": name, "panel": observation["panel"]})
            return observation["panel"]

        def toggle(control):
            row, = [row for row in control["checkbox_list"]["rows"] if row["label"] == "WHOLE UNIT BLINKS."]
            preferences.click_center(driver, row["checkbox_paint"])

        stock, stock_frames = sample("stock-map", False)
        original.base.raw_key(driver, "ctrl+i")
        toggle(panel("open-preferences", "open"))
        enabled = panel("enable-whole-unit", "toggle-blinks")
        preferences.click_center(driver, enabled["buttons"]["OK"]["painted_bounds"])
        panel("apply-on", "cancel")
        active, active_frames = sample("enabled-map", True)
        original.base.raw_key(driver, "ctrl+i")
        toggle(panel("reopen-enabled", "toggle-blinks"))
        default = panel("disable-whole-unit", "open")
        preferences.click_center(driver, default["buttons"]["OK"]["painted_bounds"])
        panel("apply-off", "cancel")
        restored, restored_frames = sample("restored-map", False)
        shared, = stock_frames.keys() & active_frames.keys()
        if stock_frames.keys() != restored_frames.keys():
            raise ProtocolError("Restoring original blink preference changed the two stock map frames")
        for point, frames in ((stock, stock_frames), (active, active_frames), (restored, restored_frames)):
            alternate, = frames.keys() - {shared}
            common_frame = observed_frame(frames[shared], shared)
            alternate_frame = observed_frame(frames[alternate], alternate)
            expected_visible = not point["whole_unit_blinks"]
            if not common_frame["highlight_pixels"] or bool(alternate_frame["highlight_pixels"]) != expected_visible:
                raise ProtocolError("Original Scout highlight visibility does not match the two observed modes")
            point.update(common_frame=common_frame, alternate_frame=alternate_frame,
                         changed_pixels=changed_pixels(frames[shared], frames[alternate]))
        if [point["id"] for point in trace] != config["checkpoints"]:
            raise ProtocolError("The original blink trace differs from the declared checkpoint plan")
        metadata = dict(driver.metadata, map_sha256=sha256(terrain).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": list(rendered.VIEWPORT), "world": world, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Whole Unit Blinks case")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="whole-scout-blink-", dir=args.artifacts))
    case, = request["cases"]
    metadata, output = capture(case, args, directory)
    if fingerprint() != initial:
        raise ProtocolError("Original Scout animation recorder changed during execution")
    write_response(dict(metadata, contract=ALGORITHM, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
