#!/usr/bin/env python3
"""Measure actual original Classic menu controls at 800 by 600 pixels."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile
import time
from unittest.mock import patch

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_menu_locations_original as classic
from ui import spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-menu-viewport.json"
CONTRACT = "ui.classic_menu_viewport.v1"
SIZE = (800, 600)


def classic_800(assets, wine, folder):
    launch = subprocess.Popen

    def use_small_xvfb(command, *args, **kwargs):
        # Only the isolated X server's screen setting differs from the original driver.
        if isinstance(command, list) and command and command[0] == "Xvfb":
            if command.count("1024x768x24") != 1:
                raise ProtocolError("Original fixture must have one private Xvfb screen")
            command = ["800x600x24" if term == "1024x768x24" else term for term in command]
        return launch(command, *args, **kwargs)

    with patch.object(subprocess, "Popen", use_small_xvfb):
        return classic.ClassicDriver(assets, wine, folder)


def start(driver):
    game = driver.executable.parent
    (game / "Alpha Centauri.Ini").write_text(
        "[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=800\n"
        "[PREFERENCES]\nForceOldVoxelAlgorithm=1\n"
    )
    driver.process = subprocess.Popen([str(driver.wine), str(driver.executable)], cwd=game, env=driver.env,
                                      stdout=driver.log, stderr=driver.log)


def plate_bounds(image, center):
    pixels = image.load()
    runs = Counter()
    for x in range(714, 747):
        if pixels[x, center] not in classic.PLATE:
            continue
        top = bottom = center
        while top > center - 23 and pixels[x, top - 1] in classic.PLATE:
            top -= 1
        while bottom < center + 23 and pixels[x, bottom + 1] in classic.PLATE:
            bottom += 1
        if bottom - top >= 25:
            runs[top, bottom + 1] += 1
    if not runs:
        raise VisionError("Original Classic 800px menu plate has no continuous fill")
    (top, bottom), columns = runs.most_common(1)[0]
    if columns < 8:
        raise VisionError("Original Classic 800px menu plate has no stable fill extent")
    return spatial.measure_bounds(image, (456, top, 751, bottom), classic.PLATE.__contains__)


def read_menu(image, ocr, old_centers):
    if image.size != SIZE:
        raise ProtocolError(f"Expected original Classic 800×600 viewport, got {image.size}")
    buttons = []
    colors = (classic.ACTIVE, classic.INACTIVE)
    for old_center in old_centers:
        center = old_center - 168
        glyph = spatial.measure_bounds(image, (466, center - 10, 741, center + 11), colors.__contains__)
        active, inactive = (sum(pixel == color for pixel in image.crop(glyph).getdata()) for color in colors)
        if max(active, inactive) < 70 or min(active, inactive) > 5:
            raise VisionError("Original Classic 800px button label is incomplete")
        bound = plate_bounds(image, center)
        if not (bound[0] <= glyph[0] < glyph[2] <= bound[2] and bound[1] <= glyph[1] < glyph[3] <= bound[3]):
            raise VisionError("Original Classic 800px button label falls outside its plate")
        selected = active > inactive
        label = classic.masked_text(ocr, image, glyph, classic.ACTIVE if selected else classic.INACTIVE)
        buttons.append({"label": label, "selected": selected, "glyph_bounds": glyph, "plate_bounds": bound})
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "buttons": buttons}


def settled(driver, ocr, frame, centers, first, selected):
    previous, last = None, None
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            with ocr.Image.open(frame) as image:
                result = read_menu(image.convert("RGB"), ocr, centers)
            buttons = result["buttons"]
            if buttons[0]["label"] != first or [i for i, item in enumerate(buttons) if item["selected"]] != [selected]:
                raise VisionError("Original Classic 800px selection has not settled")
            if result == previous:
                return result
            previous = result
        except VisionError as error:
            last, previous = error, None
        time.sleep(.2)
    raise ProtocolError(f"Original Classic 800px menu failed at {frame.stem}: {last}")


def capture(args, folder):
    ocr = classic.MenuVision()
    try:
        driver = classic_800(args.assets, args.wine, folder)
        try:
            start(driver)
            trace = []
            for phase, key, centers, first, selected in classic.STEPS:
                if key:
                    driver.key(key)
                locations = settled(driver, ocr, folder / f"{phase}.png", centers, first, selected)
                trace.append({"id": phase, "locations": locations})
            return dict(driver.metadata), {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "trace": trace}
        finally:
            driver.close()
    finally:
        ocr.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Classic 800px menu case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-menu-800-", dir=args.artifacts))
    metadata, output = capture(args, folder)
    sources = (Path(__file__), CASES, Path(classic.__file__), Path(classic.drivers.__file__), Path(spatial.__file__))
    digest = sha256(b"".join(path.read_bytes() for path in sources)).hexdigest()
    write_response(dict(metadata, contract=CONTRACT, adapter_sha256=digest),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
