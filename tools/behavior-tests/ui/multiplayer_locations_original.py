#!/usr/bin/env python3
"""Record the original multiplayer setup with measured screen locations."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import multiplayer_setup_original as setup
from ui import spatial
from ui.drivers import OriginalDriver
from ui.vision import MenuVision, VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/multiplayer-locations.json"
ALGORITHM = "ui.multiplayer_locations.v1"


def element(identity, role, label, bounds, measurement, parent=None):
    return {"id": identity, "role": role, "label": label, "bounds": bounds,
            "measurement": measurement, "parent": parent}


def sliding_caption_bounds(image, rows):
    left, right = 685, 985
    first = rows[0]["y"]
    step = rows[1]["y"] - first
    pixels = image.load()
    bands = []
    for y in range(max(0, first - 2 * step), first - 15):
        if sum(pixels[x, y] == (231, 235, 231) for x in range(left, right)) < 3:
            continue
        if not bands or y - bands[-1][-1] > 3:
            bands.append([])
        bands[-1].append(y)
    candidates = []
    for band in bands:
        top, bottom = band[0], band[-1]
        middle = (top + bottom) // 2
        dark = sum(red < 80 and green < 115 and blue < 85 and green > red + 5
                   for red, green, blue in (pixels[x, middle] for x in range(left, right)))
        if 7 <= bottom - top <= 28 and dark > (right - left) * 0.45:
            candidates.append((left, top, right, bottom + 1))
    if len(candidates) != 1:
        raise VisionError("could not locate the rendered sliding menu caption")
    return spatial.measure_bounds(image, candidates[0], lambda pixel: pixel == (231, 235, 231))


def measure_filled_control(image, left, right, center_y, limit):
    """Follow painted fill at a clear column inside the same control."""
    pixels = image.load()
    sample_x = right - 12

    def filled(x, y):
        return pixels[x, y] in spatial.CONTROL_FILL

    top = bottom = center_y
    if not filled(sample_x, center_y):
        raise VisionError("original control has no painted fill at its observed row")
    while top > limit[0] and filled(sample_x, top - 1):
        top -= 1
    while bottom < limit[1] - 1 and filled(sample_x, bottom + 1):
        bottom += 1
    if top == limit[0] or bottom == limit[1] - 1:
        raise VisionError("painted control reaches its observation search boundary")
    return spatial.measure_bounds(image, (left, top, right, bottom + 1),
                                  lambda pixel: pixel in spatial.CONTROL_FILL)


def sliding_locations(vision, image, path, state):
    observed, rows = vision.read(path)
    if observed != state:
        raise VisionError("sliding menu content changed before geometry readback")
    found = []
    if state["caption"] is not None:
        bounds = sliding_caption_bounds(image, rows)
        found.append(element("caption", "caption", state["caption"], bounds, "glyph-pixels"))
    for index, row in enumerate(rows):
        middle = row["y"]
        bounds = spatial.measure_bounds(
            image, (685, max(0, middle - 14), 985, min(image.height, middle + 15)),
            lambda pixel: pixel in spatial.SLIDING_LABEL,
        )
        record = element(f"row-{index}", "option", row["text"], bounds, "glyph-pixels")
        record["selected"] = row["selected"]
        found.append(record)
    return found


def modal_locations(image, state):
    _, _, title_box, prompt_box, tops, button_y = next(
        modal for modal in setup.MODALS if modal[0] == state["kind"]
    )
    bounds = spatial.measure_modal_outline(image, (240, title_box[1] - 18, 785, button_y + 36))
    left, _, right, _ = bounds
    found = [element("window", "window", state["caption"], bounds, "painted-frame")]

    def glyph(pixel):
        return pixel[2] > 100 and pixel[2] > pixel[0] * 1.1

    for identity, box in (("caption", title_box), ("prompt", prompt_box)):
        text_bounds = spatial.measure_bounds(image, box, glyph)
        found.append(element(identity, identity, state[identity], text_bounds, "glyph-pixels", "window"))
    for index, (top, label) in enumerate(zip(tops, state["entries"], strict=True)):
        row = measure_filled_control(image, left + 4, right - 4, top + 6,
                                     (top - 9, top + 24))
        record = element(f"row-{index}", "option", label, row, "painted-control", "window")
        record["selected"] = label in state["selected"]
        found.append(record)
    center = (left + right) // 2
    for index, ((min_x, max_x), label) in enumerate(zip(
        ((left + 4, center), (center, right - 4)), state["buttons"], strict=True
    )):
        button = measure_filled_control(image, min_x, max_x, button_y + 8,
                                        (button_y - 5, button_y + 24))
        found.append(element(f"button-{index}", "button", label, button, "painted-control", "window"))
    return found


def locate(vision, path, state):
    image = vision.Image.open(path).convert("RGB")
    if image.size != (1024, 768):
        raise VisionError("the original location profile requires the unscaled 1024×768 image")
    if state["kind"] == "sliding-menu":
        elements = sliding_locations(vision, image, path, state)
    else:
        elements = modal_locations(image, state)
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": elements}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original multiplayer location scenario")
    case, = request["cases"]
    source = (Path(__file__), Path(setup.__file__), Path(spatial.__file__))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in source)
                                 + setup.adapter_fingerprint().encode()).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original location captures: {artifacts}", file=sys.stderr, flush=True)
    vision = MenuVision()
    try:
        driver = OriginalDriver(args.assets, args.wine, artifacts)
        try:
            trace = setup.capture(driver, vision, case, artifacts)["trace"]
            metadata = driver.metadata
        finally:
            driver.close()
        checkpoints = [
            {"state": state, "locations": locate(vision, artifacts / f"{index:02}.png", state)}
            for index, state in enumerate(trace)
        ]
        metadata.update(contract=ALGORITHM, adapter_sha256=fingerprint,
                        ocr_version=vision.version, ocr_model_sha256=vision.model_sha256,
                        observation="Original menu glyph bounds, modal frames and painted control bounds")
    finally:
        vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": {"checkpoints": checkpoints}}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, VisionError) as error:
        print(f"Original multiplayer location trace failed: {error}", file=sys.stderr)
        sys.exit(1)
