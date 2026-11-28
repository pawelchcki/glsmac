#!/usr/bin/env python3
"""Capture original Workshop Chassis and Armor picker paint and selection."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import spatial
from ui import workshop_component_locations_contract as contract
from ui import workshop_nested_locations_original as nested
from ui import workshop_trace_original as stock
from ui.save_load_locations_original import element
from ui.vision import VisionError, consensus


STARTUP = stock.startup
CASES = Path(__file__).resolve().parent / "cases/design-workshop-component-locations.json"
DARK_OUTLINE = (35, 59, 34)
SILHOUETTE = (17, 50, 79)


def fingerprint():
    digest = hashlib.sha256(nested.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES, Path(element.__code__.co_filename)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def painted_frame(pixels):
    hits = [(y, left, right) for y in range(162, 173) for left, right in nested.runs(
        range(230, 790), lambda x: pixels[x, y] == DARK_OUTLINE, (520, 550)
    )]
    if len(hits) != 1:
        raise VisionError("Original Workshop picker has no distinct exterior top stroke")
    top, x1, x2 = hits[0]
    left, right = x1 - 1, x2
    bottom = top
    while bottom < 555 and pixels[left, bottom] in nested.FRAME and pixels[right, bottom] in nested.FRAME:
        bottom += 1
    if not 370 <= bottom - top <= 380:
        raise VisionError("Original Workshop picker has no continuous exterior side strokes")
    return [left, top, right + 1, bottom]


def cell_frames(pixels, frame):
    x1, y1, x2, y2 = frame
    tops = {}
    for y in range(y1 + 1, y2 - 1):
        for start, end in nested.runs(range(x1 + 1, x2 - 1), lambda x: pixels[x, y] in nested.FRAME, (103, 103)):
            left, right = start - 1, end
            if pixels[left, y + 1] in nested.FRAME and pixels[right, y + 1] in nested.FRAME:
                tops.setdefault(y, []).append((left, right))
    for row, (top, edges) in enumerate(tops.items()):
        for column, (left, right) in enumerate(edges):
            last_side = top + 1
            while (last_side < y2 and pixels[left, last_side] in nested.FRAME
                   and pixels[right, last_side] in nested.FRAME):
                last_side += 1
            if not 85 <= last_side - top <= 92 or not all(
                pixels[x, last_side] in nested.FRAME for x in range(left + 1, right)
            ):
                raise VisionError("Original Workshop picker cell has no complete painted stroke")
            yield row, column, [left, top, right + 1, last_side + 1]


def read_ink(image, box, color, ocr):
    mask = stock.label_mask(image, box, color, ocr)
    if mask is None:
        return None, None
    label = consensus([ocr.text(mask.resize((mask.width * scale, mask.height * scale),
                                            ocr.Image.Resampling.LANCZOS)) for scale in (4, 5, 6)])
    return label, spatial.measure_bounds(image, box, lambda pixel: pixel == color)


def locate(image, ocr, kind, draft):
    if image.size != tuple(contract.SIZE):
        raise ProtocolError("Original Workshop component picker requires the unscaled viewport")
    location = {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": []}
    if kind is None:
        return location
    pixels = image.load()
    frame = painted_frame(pixels)
    elements = [element("picker-frame", "panel", f"{kind.title()} picker", frame, "visible-painted-frame")]
    for row, column, box in cell_frames(pixels, frame):
        left, top, right, bottom = box
        identity = f"cell-{row}-{column}"
        name_region = (left + 3, top + 2, right - 3, top + 20)
        label, name = read_ink(image, name_region, stock.PICKER_LABEL, ocr)
        elements.append(element(
            identity, "option", label, box, "visible-painted-frame", "picker-frame",
            row=row, column=column, highlighted=pixels[left + 1, top] == spatial.FRAME_GREEN,
            selected=(row, column) == (0, 0) and draft[f"{kind}_id"] == 0,
        ))
        if name:
            elements.append(element(f"{identity}-label", "text", label, name, "glyph-pixels", identity))
            for suffix, region in (
                ("category", (left + 2, bottom - 18, right - 20, bottom - 2)),
                ("value", (right - 13, bottom - 18, right - 2, bottom - 2)),
            ):
                metric, ink = read_ink(image, region, stock.WORKSHOP_TEXT, ocr)
                if ink is None:
                    raise VisionError("Original Workshop picker metric has no foreground pixels")
                elements.append(element(f"{identity}-{suffix}", "text", metric, ink, "glyph-pixels", identity))
        elif kind == "armor":
            # These designs show stable dark silhouettes while chassis illustrations animate.
            icon = spatial.measure_bounds(image, (left + 3, top + 20, right - 3, bottom - 18),
                                          lambda pixel: pixel == SILHOUETTE)
            elements.append(element(f"{identity}-silhouette", "image", "Armor silhouette", icon,
                                    "painted-illustration-pixels", identity))
    location["elements"] = elements
    return location


def observe(driver, frame, vision, action, modal, kind, baseline):
    deadline = time.monotonic() + 30
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        state = stock.live_state(driver)
        if state["modal_state"] != modal or state["workshop_open"] is not bool(modal):
            previous = None
            time.sleep(.25)
            continue
        if baseline and (state["prototypes"] != baseline["prototypes"] or state["world"] != baseline["world"]):
            raise ProtocolError("Original Workshop component peek changed the prototypes or all-player world")
        try:
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
                if (stock.read_render(image, modal, vision.vision) is not None) is not bool(modal):
                    raise VisionError("Original Workshop component checkpoint rendered the wrong modal")
                locations = locate(image, vision.vision, kind, state["draft"])
            point = {"action": action, "modal_state": modal, "picker": kind, "draft": state["draft"],
                     "designs_unchanged": True, "locations": locations}
            contract.validate_picker(point)
        except (ProtocolError, VisionError, ValueError) as error:
            last_error = error
            previous = None
            time.sleep(.25)
            continue
        if point == previous:
            return state, point
        previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original Workshop component locations did not settle at {action}: {last_error}")


def send_control(driver, control):
    if isinstance(control, str):
        STARTUP.base.raw_key(driver, control)
    elif control and control[0] == "move":
        subprocess.run(["xdotool", "mousemove", str(control[1]), str(control[2])], env=driver.env,
                       check=True, timeout=5)
    elif control:
        driver.click(*control)


def capture(driver, observer, vision, directory, seed):
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = STARTUP.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, seed)
    baseline = None
    points = []
    for action, control, modal, kind in contract.STEPS:
        send_control(driver, control)
        state, point = observe(driver, directory / f"{action}.png", vision, action, modal, kind, baseline)
        if baseline is None:
            baseline = state
        points.append(point)
    output = {"world": baseline["world"], "initial_prototypes": baseline["prototypes"], "trace": points}
    contract.validate_output(output)
    (directory / "measured-locations.json").write_text(json.dumps(output, indent=2) + "\n")
    return terrain, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    case, = load_request()["cases"]
    contract.validate_case(case)
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="component-locations-", dir=args.artifacts))
    print(f"Original Workshop component locations: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, output = capture(driver, observer, vision, directory, case["input"]["fixture"]["reference_rng_seed"])
        if fingerprint() != initial:
            raise ProtocolError("Original Workshop component recorder changed during capture")
        write_response(dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                            map_sha256=hashlib.sha256(terrain).hexdigest(), ocr_version=vision.vision.version,
                            ocr_model_sha256=vision.vision.model_sha256),
                       [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop component trace failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
