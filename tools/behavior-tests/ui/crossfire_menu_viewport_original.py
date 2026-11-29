#!/usr/bin/env python3
"""Measure the original Alien Crossfire title and multiplayer setup at 800×600."""

import argparse
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import multiplayer_locations_original as large
from ui import spatial
from ui.drivers import OriginalDriver
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-menu-viewport.json"
BASELINE = UI / "observations/smacx-gog-2.0-multiplayer-locations.json"
CONTRACT = "ui.crossfire_menu_viewport.v1"
SIZE = (800, 600)
LARGE_SIZE = (1024, 768)
ORIGIN = tuple(full - small for full, small in zip(LARGE_SIZE, SIZE, strict=True))
PHASES = (
    "title", "transport", "transport-after-end", "host-default", "join-selected",
    "title-after-cancel", "transport-reopened", "hotseat-selected", "hotseat-submenu", "title-after-escape",
)
BLUE = (92, 124, 188)
BLACK = (0, 0, 0)
HIGHLIGHT = {(120, 164, 212), (104, 140, 196)}

# Search rectangles and clear center samples in the actual small viewport.
MODALS = {
    "transport": {
        "frame": (212, 192, 587, 407),
        "caption": (290, 208, 510, 228),
        "lines": ((237, 238, 400, 258),),
        "rows": (270, 289, 308, 327, 346),
        "footer": 371,
    },
    "host-or-join": {
        "frame": (212, 208, 587, 396),
        "caption": (280, 223, 527, 244),
        "lines": ((237, 253, 554, 273), (237, 273, 554, 290)),
        "rows": (305, 327),
        "footer": 356,
    },
}


def fingerprint():
    sources = (Path(__file__), CASES, BASELINE, Path(large.__file__),
               Path(large.setup.__file__), Path(spatial.__file__))
    digest = sha256(large.setup.adapter_fingerprint().encode("ascii"))
    for path in sources:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def start_small(args, folder):
    launch = subprocess.Popen

    def private_xvfb(command, *positional, **keywords):
        if isinstance(command, list) and command[0] == "Xvfb":
            if command.count("1024x768x24") != 1:
                raise ProtocolError("original driver no longer declares one 1024px private screen")
            command = ["800x600x24" if arg == "1024x768x24" else arg for arg in command]
        return launch(command, *positional, **keywords)

    lock_path = Path(os.environ.get("GLSMAC_CONTEXT_BOOTSTRAP_LOCK",
                                    "/tmp/wasmsmac-original-tracing-bootstrap.lock"))
    with lock_path.open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with patch.object(subprocess, "Popen", private_xvfb):
            return OriginalDriver(args.assets, args.wine, folder)


def device(driver):
    output = subprocess.check_output(["xrandr", "--current"], env=driver.env, text=True, timeout=10)
    matches = re.findall(r"current (\d+) x (\d+), maximum (\d+) x (\d+)", output)
    if matches != [("800", "600", "800", "600")]:
        raise ProtocolError("original capture requires the physically small private X display")
    return {"current": [800, 600], "maximum": [800, 600]}


def launch_original(driver, mode):
    if mode != 800:
        raise ProtocolError("original small viewport fixture requires Video Mode=800")
    game = driver.work / "game"
    (game / "Alpha Centauri.Ini").write_text(
        "[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=800\n"
        "[PREFERENCES]\nForceOldVoxelAlgorithm=1\n"
    )
    driver.process = subprocess.Popen([str(driver.wine), str(game / "terranx.exe")],
                                      cwd=game, env=driver.env, stdout=driver.log, stderr=driver.log)


def to_small(bounds):
    return [value - ORIGIN[index % 2] for index, value in enumerate(bounds)]


def read_sliding(image, vision, path):
    # The established reader searches right-anchored labels in a larger
    # coordinate system. Translate every unscaled pixel to use that search.
    canvas = vision.Image.new("RGB", LARGE_SIZE)
    canvas.paste(image, ORIGIN)
    state, rows = vision.read_image(canvas, path)
    elements = []
    if state["caption"] is not None:
        bounds = to_small(large.sliding_caption_bounds(canvas, rows))
        elements.append(large.element("caption", "caption", state["caption"], bounds, "glyph-pixels"))
    for index, row in enumerate(rows):
        area = to_small((685, row["y"] - 14, 985, min(LARGE_SIZE[1], row["y"] + 15)))
        bounds = spatial.measure_bounds(image, area, spatial.SLIDING_LABEL.__contains__)
        element = large.element(f"row-{index}", "option", row["text"], bounds, "glyph-pixels")
        element["selected"] = row["selected"]
        elements.append(element)
    return state, elements


def glyph(image, vision, region, color):
    label = large.setup.contrasted(vision, image, region, dark=color == BLACK)
    bounds = spatial.measure_bounds(image, region, lambda pixel: pixel == color)
    return label, bounds


def combine_bounds(rectangles):
    return [min(box[0] for box in rectangles), min(box[1] for box in rectangles),
            max(box[2] for box in rectangles), max(box[3] for box in rectangles)]


def read_modal(image, vision, kind):
    profile = MODALS[kind]
    frame = spatial.measure_modal_outline(image, profile["frame"])
    caption, caption_bounds = glyph(image, vision, profile["caption"], BLUE)
    prompt_lines = [glyph(image, vision, region, BLUE) for region in profile["lines"]]
    prompt = " ".join(text for text, _ in prompt_lines)
    elements = [
        large.element("window", "window", caption, frame, "painted-frame"),
        large.element("caption", "caption", caption, caption_bounds, "glyph-pixels", "window"),
        large.element("prompt", "prompt", prompt, combine_bounds([box for _, box in prompt_lines]),
                      "glyph-pixels", "window"),
    ]
    if len(prompt_lines) > 1:
        elements.extend(large.element(f"prompt-line-{index}", "text", text, bounds, "glyph-pixels", "prompt")
                        for index, (text, bounds) in enumerate(prompt_lines))
    left, _, right, _ = frame
    entries, selected, buttons = [], [], []
    for index, y in enumerate(profile["rows"]):
        bounds = large.measure_filled_control(image, left + 5, right - 5, y, (y - 12, y + 13))
        x1, y1, x2, y2 = bounds
        label, text_bounds = glyph(image, vision, (x1 + 5, y1 + 1, x2 - 4, y2 - 1), BLACK)
        item = large.element(f"row-{index}", "option", label, bounds, "painted-control", "window")
        item["selected"] = image.getpixel((x2 - 9, y)) in HIGHLIGHT
        item["label_bounds"] = text_bounds
        if item["selected"]:
            selected.append(label)
        entries.append(label)
        elements.append(item)
    if len(selected) != 1:
        raise VisionError("original 800px modal did not paint exactly one selected option")
    center = (left + right) // 2
    y = profile["footer"]
    for index, (start, end) in enumerate(((left + 5, center), (center, right - 5))):
        bounds = large.measure_filled_control(image, start, end, y, (y - 13, y + 13))
        x1, y1, x2, y2 = bounds
        label, text_bounds = glyph(image, vision, (x1 + 15, y1 + 2, x2 - 15, y2 - 2), BLACK)
        item = large.element(f"button-{index}", "button", label, bounds, "painted-control", "window")
        item["label_bounds"] = text_bounds
        elements.append(item)
        buttons.append(label)
    state = {"kind": kind, "caption": caption, "prompt": prompt, "entries": entries,
             "selected": selected, "buttons": buttons}
    return state, elements


def read_frame(path, vision, expected):
    with vision.Image.open(path) as shot:
        if shot.size != SIZE:
            raise ProtocolError("original screenshot is not an unscaled 800×600 viewport")
        image = shot.convert("RGB")
    kind = expected["kind"]
    if kind == "sliding-menu":
        state, elements = read_sliding(image, vision, path)
    else:
        state, elements = read_modal(image, vision, kind)
    if state != expected:
        raise VisionError(f"original 800px {kind} content/focus differs: {state}")
    return {"state": state, "locations": {"space": spatial.VIEWPORT_SPACE,
                                          "size": list(SIZE), "elements": elements}}


def settled(driver, vision, path, expected):
    previous = None
    last_issue = "no original frame"
    deadline = time.monotonic() + 65
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            observation = read_frame(path, vision, expected)
            if observation == previous:
                return observation
            previous = observation
        except VisionError as error:
            last_issue, previous = str(error), None
        time.sleep(0.25)
    raise ProtocolError(f"original 800px checkpoint did not settle at {path.name}: {last_issue}")


def follow(driver, action, previous):
    if "key" in action:
        driver.key(action["key"])
        return
    controls = [row for row in previous["locations"]["elements"]
                if row["label"] == action["choose"] and row["role"] in ("option", "button")]
    if len(controls) != 1:
        raise ProtocolError(f"missing one painted original control for {action['choose']}")
    left, top, right, bottom = controls[0]["bounds"]
    driver.click((left + right) // 2, (top + bottom) // 2)


def capture(args, case, folder):
    specification = case["input"]
    baseline, = read_json(BASELINE)["observations"]
    if specification["viewport"] != list(SIZE) or baseline["id"] != specification["baseline_case"]:
        raise ProtocolError("unexpected original viewport or baseline fixture")
    prefix = baseline["output"]["checkpoints"]
    actions = [None, *specification["actions"]]
    vision = MenuVision()
    try:
        driver = start_small(args, folder)
        try:
            desktop = device(driver)
            launch_original(driver, specification["video_mode"])
            checkpoints = []
            for phase, action, previous in zip(PHASES, actions, prefix, strict=True):
                if action is not None:
                    follow(driver, action, checkpoints[-1])
                result = settled(driver, vision, folder / f"{phase}.png", previous["state"])
                checkpoints.append({"id": phase, **result})
            if device(driver) != desktop:
                raise ProtocolError("physical original X display changed during capture")
            output = {"desktop": desktop, "checkpoints": checkpoints}
            metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                            ocr_version=vision.version, ocr_model_sha256=vision.model_sha256)
            return metadata, output
        finally:
            driver.close()
    finally:
        vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Crossfire 800px scenario")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-menu-800-", dir=args.artifacts))
    print(f"Private original 800×600 artifacts: {folder}", file=sys.stderr, flush=True)
    metadata, output = capture(args, case, folder)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original Crossfire 800×600 recording failed: {error}")
