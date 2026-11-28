#!/usr/bin/env python3
"""Record original multiplayer transport and host/join controls before session setup."""

import argparse
import hashlib
from pathlib import Path
import statistics
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui.drivers import OriginalDriver
from ui.probe import adapter_fingerprint, observe
from ui.vision import MenuVision, VisionError, consensus


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/multiplayer-setup.json"
ALGORITHM = "ui.multiplayer_setup.v1"

MODALS = (
    ("transport", "MULTIPLAYER SETUP", (422, 292, 610, 309), (266, 318, 500, 340),
     (350, 369, 388, 407, 426), 450),
    ("host-or-join", "HOST OR JOIN SESSION", (410, 316, 628, 334), (266, 340, 708, 361),
     (377, 399), 426),
)


def contrasted(vision, image, bounds, dark):
    crop = image.crop(bounds)
    mask = vision.Image.new("L", crop.size)
    if dark:
        mask.putdata([0 if max(pixel) < 80 else 255 for pixel in crop.getdata()])
    else:
        mask.putdata([0 if pixel[2] > 100 and pixel[2] > pixel[0] * 1.1 else 255
                      for pixel in crop.getdata()])
    mask = vision.ImageOps.expand(mask, 8, 255)
    return consensus([vision.text(mask.resize((mask.width * scale, mask.height * scale),
                                              vision.Image.Resampling.LANCZOS))
                      for scale in (2, 3, 4)])


def read_modal(vision, image, modal):
    screen, expected_caption, title_box, prompt_box, rows, button_y = modal
    try:
        caption = contrasted(vision, image, title_box, dark=False)
    except VisionError:
        return None
    if caption != expected_caption:
        return None
    prompt = contrasted(vision, image, prompt_box, dark=False)
    choices, selected, controls = [], [], {}
    for top in rows:
        label = contrasted(vision, image, (273, top, 650, top + 13), dark=True)
        background = [image.getpixel((x, y))[1] for x in range(690, 740, 5)
                      for y in range(top, top + 13)]
        if statistics.mean(background) > 125:
            selected.append(label)
        if label in controls:
            raise VisionError("duplicate original multiplayer option")
        choices.append(label)
        controls[label] = (350, top + 6)
    if len(selected) != 1:
        raise VisionError("expected exactly one visibly highlighted multiplayer row")
    buttons = []
    for left, right, x in ((372, 407, 390), (594, 669, 632)):
        label = contrasted(vision, image, (left, button_y, right, button_y + 16), dark=True)
        if label in controls:
            raise VisionError("duplicate original multiplayer control")
        buttons.append(label)
        controls[label] = (x, button_y + 8)
    return {"kind": screen, "caption": caption, "prompt": prompt, "entries": choices,
            "selected": selected, "buttons": buttons}, controls


def settle(driver, vision, path, timeout):
    previous = None
    last_error = "no observation"
    deadline = time.monotonic() + timeout
    time.sleep(0.7)
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            image = vision.Image.open(path).convert("RGB")
            observed = None
            for modal in MODALS:
                observed = read_modal(vision, image, modal)
                if observed is not None:
                    break
            if observed is None:
                state, controls = vision.read(path)
                observed = state, {row["text"]: (row["x"], row["y"]) for row in controls}
            if observed == previous:
                return observed
            previous = observed
        except VisionError as error:
            last_error = str(error)
            previous = None
        time.sleep(0.15)
    raise VisionError(f"original multiplayer control did not settle at {path.name}: {last_error}")


def capture(driver, vision, case, artifacts):
    driver.reset()
    state, buttons = observe(driver, vision, artifacts / "00.png", 55, startup=True)
    controls = {row["text"]: (row["x"], row["y"]) for row in buttons}
    trace = [state]
    for index, action in enumerate(case["input"]["actions"], start=1):
        if "key" in action:
            driver.key(action["key"])
        else:
            label = action["choose"]
            if label not in controls:
                raise ProtocolError(f"original multiplayer control is missing: {label}")
            driver.click(*controls[label])
        state, controls = settle(driver, vision, artifacts / f"{index:02}.png", 20)
        trace.append(state)
    return {"trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original multiplayer setup scenario")
    case, = request["cases"]
    source = Path(__file__).read_bytes()
    capture_sha256 = hashlib.sha256(source + adapter_fingerprint().encode()).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private multiplayer setup artifacts: {artifacts}", file=sys.stderr, flush=True)
    vision = MenuVision()
    try:
        driver = OriginalDriver(args.assets, args.wine, artifacts)
        try:
            output = capture(driver, vision, case, artifacts)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=ALGORITHM, adapter_sha256=capture_sha256,
                        ocr_version=vision.version, ocr_model_sha256=vision.model_sha256,
                        viewport=[1024, 768], observation="Visible setup options and focus at stable boundaries")
    finally:
        vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, VisionError) as error:
        print(f"Original multiplayer setup trace failed: {error}", file=sys.stderr)
        sys.exit(1)
