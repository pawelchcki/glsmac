#!/usr/bin/env python3
"""Measure tooltip birth, placement and clearing at two original city buttons."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import first_city_hurry_original as hurry
from ui import spatial
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "first-city-tooltips.json"
WHITE = (255, 255, 255)
TIP_REGION = (70, 692, 305, 736)
STEPS = (
    ("outside", (300, 630), None),
    ("hover-hurry", (189, 743), "HURRIES THIS BASE'S"),
    ("leave-hurry", (300, 630), None),
    ("hover-change", (189, 720), "CHANGES THIS BASE'S PRODUCTION ORDERS"),
    ("leave-change", (300, 630), None),
)


def tooltip(image, baseline, region, ocr, expected_prefix):
    x1, y1, x2, y2 = region
    changed_white = [(x, y) for y in range(y1, y2) for x in range(x1, x2)
                     if image.getpixel((x, y)) == WHITE and baseline.getpixel((x, y)) != WHITE]
    if not changed_white:
        raise VisionError("waiting for original tooltip outline")
    left = min(x for x, _ in changed_white)
    top = min(y for _, y in changed_white)
    right = max(x for x, _ in changed_white) + 1
    bottom = max(y for _, y in changed_white) + 1
    border = ((x, y) for y in range(top, bottom) for x in range(left, right)
              if x in (left, right - 1) or y in (top, bottom - 1))
    if any(image.getpixel(point) != WHITE for point in border):
        raise VisionError("original tooltip lacks its continuous painted border")
    interior = (left + 1, top + 1, right - 1, bottom - 1)
    label = text(image, interior, WHITE, ocr)
    if not label.startswith(expected_prefix):
        raise VisionError("original tooltip text does not identify the hovered action")
    return {"bounds": [left, top, right, bottom], "glyph_bounds": bounds(image, interior, {WHITE}),
            "observed_prefix": label[:len(expected_prefix)]}


def painted_city(image, vision, baseline, expected_prefix):
    from PIL import ImageChops

    rendered, items = hurry.base_panel(image, vision)
    if (rendered["production"], rendered["turns"], rendered["credits"]) != ("FORMERS", 7, 11):
        raise VisionError("stock first-city production readouts changed")
    controls = {entry["id"]: entry["bounds"] for entry in items if entry["id"] == "hurry"}
    controls["change"] = bounds(image, (137, 713, 239, 735), spatial.CONTROL_FILL)
    if baseline is None:
        return {"controls": controls, "tooltip": None}
    if expected_prefix is None:
        if ImageChops.difference(image.crop(TIP_REGION), baseline.crop(TIP_REGION)).getbbox() is not None:
            raise VisionError("waiting for original tooltip area to clear")
        return {"controls": controls, "tooltip": None}
    tip = tooltip(image, baseline, TIP_REGION, vision.vision, expected_prefix)
    return {"controls": controls, "tooltip": tip}


def observe(driver, vision, path, world, state, baseline, expected_prefix):
    previous = None
    deadline = time.monotonic() + 12
    error = "the first city has not appeared"
    while time.monotonic() < deadline:
        driver.snapshot(path)
        if hurry.native_state(driver) != (world, state):
            raise ProtocolError("hover changed observed original world or production state")
        try:
            with vision.Image.open(path) as source:
                image = source.convert("RGB")
                if image.size != (1024, 768):
                    raise VisionError("original tooltip requires a 1024x768 viewport")
                data = painted_city(image, vision, baseline, expected_prefix)
            if data == previous:
                return data, image
            previous = data
            error = "tooltip geometry has not settled"
        except VisionError as exception:
            previous = None
            error = str(exception)
        time.sleep(.16)
    raise VisionError(f"original tooltip did not settle at {path.name}: {error}")


def capture(driver, observer, vision, directory):
    terrain = hurry.STARTUP.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    hurry.STARTUP.setup(driver, observer, vision, directory, 1)
    world, state = hurry.native_state(driver)
    if (world["turn"], state["energy"], state["raw_minerals"], state["project_id"], state["modal_state"]) != (
            1, hurry.contract.BASELINE_ENERGY, 9, 1, 0):
        raise ProtocolError("original tooltip fixture did not start in the stock world")
    hurry.special.component.send_control(driver, "Return")
    points = []
    baseline = None
    for identity, (x, y), expected_prefix in STEPS:
        subprocess.run(["xdotool", "mousemove", str(x), str(y)], env=driver.env, check=True, timeout=10)
        data, image = observe(driver, vision, directory / f"{identity}.png", world, state, baseline, expected_prefix)
        if baseline is None:
            baseline = image
        points.append({"id": identity, "pointer": [x, y], **data})
    hurry.special.component.send_control(driver, "Escape")
    filename = directory / "closed.png"
    vision.wait(driver, lambda image: vision.require_text(image, (16, 526, 105, 551), "MENU"), filename, 15)
    if hurry.native_state(driver) != (world, state):
        raise ProtocolError("closing the original city changed observed world or production state")
    return terrain, {"world": world, "native_city": state, "size": [1024, 768], "space": spatial.VIEWPORT_SPACE,
                     "trace": points, "returned_to_map": True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--assets", type=Path, required=True)
    p.add_argument("--wine", required=True)
    p.add_argument("--artifacts", type=Path, required=True)
    args = p.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original first-city tooltip case")
    case, = request["cases"]
    if case["input"]["positions"] != [list(position) for _, position, _ in STEPS]:
        raise ProtocolError("original tooltip pointer route differs from declared input")
    fingerprint = hashlib.sha256(hurry.fingerprint().encode("ascii") + Path(__file__).read_bytes() +
                                 CASES.read_bytes()).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="tooltip-", dir=args.artifacts))
    observer = hurry.STARTUP.base.FactionVision()
    vision = hurry.STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = hurry.STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, output = capture(driver, observer, vision, directory)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=fingerprint,
                        map_sha256=hashlib.sha256(terrain).hexdigest(), ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
