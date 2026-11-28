#!/usr/bin/env python3
"""Measure the original first-city map HUD with the Scout ready and held."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from protocol import ProtocolError, load_request, write_response
from state_trace import original as reference
from ui import map_hud_locations_contract as contract
from ui import social_engineering_original as social
from ui import spatial
from ui import workshop_production_original as production
from ui.save_load_locations_original import bounds, element, text, union
from ui.vision import VisionError


GREEN_OUTLINE = (49, 78, 44)
DARK_OUTLINE = (35, 59, 34)
GREEN_TEXT = (116, 156, 56)
ORANGE_TEXT = (228, 104, 24)
TEAL_TEXT = (60, 148, 124)
FLAG = {(0, 235, 0), (0, 255, 0)}
HUD_BUTTON = {(57, 50, 18), (51, 19, 7), ORANGE_TEXT}


def fingerprint():
    digest = hashlib.sha256(reference.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), Path(spatial.__file__), contract.SOURCE_CASES,
                 Path(text.__code__.co_filename), Path(social.__file__), Path(production.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def frame(image, search, color):
    left, top, right, bottom = search
    lines = {}
    for y in range(top, bottom):
        start = left
        for x in range(left, right + 1):
            if x < right and image.getpixel((x, y)) == color:
                continue
            if x - start >= (right - left) * .72:
                lines.setdefault((start, x), []).append(y)
            start = x + 1
    if len(lines) != 1:
        raise VisionError("Original HUD pane did not show its paired outlines")
    (start, end), rows = next(iter(lines.items()))
    if len(rows) != 2:
        raise VisionError("Original HUD pane did not show two matching horizontal edges")
    y1, y2 = rows
    sides = []
    for gutter in (range(start - 3, start), range(end, end + 3)):
        candidates = [
            x for x in gutter if sum(image.getpixel((x, y)) == color for y in range(y1 + 1, y2))
            >= (y2 - y1 - 1) * .9
        ]
        if len(candidates) != 1:
            raise VisionError("Original HUD pane did not show its paired vertical outline strokes")
        sides.append(candidates[0])
    return [sides[0], y1, sides[1] + 1, y2 + 1]


def button_face(image, search, anchor, colors):
    from PIL import Image, ImageDraw

    cropped = image.crop(search)
    mask = Image.new("L", cropped.size)
    mask.putdata([1 if pixel in colors else 0 for pixel in cropped.getdata()])
    seed = (anchor[0] - search[0], anchor[1] - search[1])
    if mask.getpixel(seed) != 1:
        raise VisionError("Original HUD button has no rendered face at its anchor")
    ImageDraw.floodfill(mask, seed, 2)
    box = mask.point(lambda value: 255 if value == 2 else 0).getbbox()
    return [value + search[index % 2] for index, value in enumerate(box)]


def held_glyph(image, ready, region):
    from PIL import ImageChops

    change = ImageChops.difference(image, ready).crop(region).getbbox()
    if change is None:
        raise VisionError("Original Scout Hold glyph is absent")
    area = [value + region[index % 2] for index, value in enumerate(change)]
    left, top, right, bottom = area
    ink = [
        [image.getpixel((x, y)) != ready.getpixel((x, y)) for x in range(left, right)]
        for y in range(top, bottom)
    ]
    if len(ink) != 9 or any(len(row) != 6 for row in ink) or any(
        row != ([True] * 6 if index in (4, 5) else [True, False, False, False, False, True])
        for index, row in enumerate(ink)
    ):
        raise VisionError("Original Scout flag difference is not a clean rendered H")
    return area


def locate(image, ready, state, ocr):
    if image.size != (1024, 768):
        raise ProtocolError("Original map HUD requires the unscaled viewport")
    world = state["world"]
    human, = [row for row in world["units"] if row["owner"] == 1]
    held = human["order_code"] == 2
    elements = []

    def add(identity, role, label, box, measurement, parent="hud", **extra):
        elements.append(element(identity, role, label, box, measurement, parent, **extra))

    def pane(identity, label, search, color, parent="hud"):
        add(identity, "panel", label, frame(image, search, color), "painted-frame", parent)

    def ink(identity, expected, search, color, parent, compact=False):
        label = text(image, search, color, ocr, compact=compact)
        if label != expected:
            raise VisionError(f"Original HUD label differs at {identity}: {label}")
        add(identity, "text", label, bounds(image, search, {color}), "glyph-pixels", parent)

    pane("unit-pane", "Unit pane", (4, 568, 138, 763), GREEN_OUTLINE)
    pane("tile-pane", "Tile pane", (138, 568, 242, 701), GREEN_OUTLINE)
    pane("occupants", "Tile occupants", (138, 701, 765, 762), GREEN_OUTLINE)
    pane("central", "Central status", (264, 578, 760, 680), GREEN_OUTLINE)
    pane("left-info", "Left information pane", (267, 582, 496, 678), DARK_OUTLINE, "central")
    pane("right-info", "Right information pane", (496, 582, 726, 678), DARK_OUTLINE, "central")
    pane("campaign-info", "Campaign status", (784, 724, 902, 760), DARK_OUTLINE)

    for identity, title, box, anchor, label_box in (
        ("menu", "MENU", (0, 521, 130, 555), (20, 539), (20, 529, 108, 549)),
        ("commlink", "COMMLINK", (892, 521, 1024, 557), (920, 539), (913, 529, 1009, 549)),
    ):
        add(identity, "button", title, button_face(image, box, anchor, HUD_BUTTON), "painted-control")
        ink(f"{identity}-label", title, label_box, ORANGE_TEXT, identity)

    add("turn-complete", "button", "TURN COMPLETE",
        bounds(image, (780, 569, 1019, 598), {ORANGE_TEXT}), "painted-outline")
    ink("turn-complete-label", "TURN COMPLETE", (833, 574, 977, 591), ORANGE_TEXT, "turn-complete")
    add("minimap", "map", "Minimap viewport", bounds(image, (820, 676, 966, 718), {(255, 255, 255)}), "painted-frame")
    add("minimap-land", "image", "Minimap land shape", bounds(image, (860, 693, 914, 712), {(80, 65, 51)}),
        "painted-terrain-pixels", "minimap")
    add("globe", "button", "Globe icon control", bounds(image, (900, 722, 961, 761), {(92, 124, 188), (120, 164, 212)}),
        "painted-control")
    add("map-display", "button", "Map display icon control", bounds(image, (957, 722, 1024, 765), {(53, 61, 115)}),
        "painted-control")
    for identity, glyph, box in (
        ("message-control", "M", (730, 583, 757, 609)),
        ("information-control", "I", (730, 651, 757, 676)),
    ):
        add(identity, "button", glyph, bounds(image, box, spatial.CONTROL_FILL), "painted-control", "central")

    ink("unit-name", "SCOUT PATROL", (32, 637, 118, 655), GREEN_TEXT, "unit-pane")
    ink("combat-stats", "(1-1-1)", (32, 652, 118, 668), GREEN_TEXT, "unit-pane")
    ink("morale", "VERY GREEN (+)", (10, 668, 131, 682), GREEN_TEXT, "unit-pane")
    ink("unit-support", "INDEPENDENT", (12, 682, 90, 696), GREEN_TEXT, "unit-pane")
    ink("moves", "MOVES:1", (12, 696, 78, 709), GREEN_TEXT, "unit-pane", compact=True)
    ink("order", "HOLD" if held else "NO ORDERS", (10, 708, 131, 724), GREEN_TEXT, "unit-pane")
    add("scout-illustration", "image", "Scout illustration",
        spatial.measure_bounds(image, (51, 578, 91, 620), lambda pixel: max(pixel) > 65),
        "painted-illustration-pixels", "unit-pane")
    add("tile-thumbnail", "image", "Arid terrain thumbnail", spatial.measure_bounds(
        image, (145, 575, 235, 620), lambda pixel: pixel[0] > pixel[1] and pixel[0] > pixel[2]),
        "painted-terrain-pixels", "tile-pane")
    ink("elevation", "ELEV: 236M", (145, 621, 237, 636), GREEN_TEXT, "tile-pane")
    ink("terrain", "FLAT & ARID", (145, 636, 237, 653), GREEN_TEXT, "tile-pane")
    ink("tile-coordinates", f"({human['x']},{human['y']})", (185, 678, 236, 696), GREEN_TEXT, "tile-pane", compact=True)

    ink("mission-year", "MISSION YEAR 2101", (784, 726, 900, 741), TEAL_TEXT, "campaign-info")
    energy = text(image, (826, 741, 850, 755), TEAL_TEXT, ocr, compact=True)
    if energy != f":{state['owner_energy']}":
        raise VisionError("Original HUD energy numerals do not match native credits")
    add("energy", "text", f"ENERGY: {state['owner_energy']}", bounds(image, (784, 740, 900, 756), {TEAL_TEXT}),
        "glyph-pixels", "campaign-info")

    add("stack-unit-card", "option", "Scout stack card", bounds(image, (208, 706, 276, 758), {(28, 80, 99)}),
        "painted-frame", "occupants", selected=state["active_mode"] == 1)
    for identity, parent, box in (
        ("unit-flag", "unit-pane", (16, 579, 49, 609)),
        ("stack-unit-flag", "stack-unit-card", (214, 708, 236, 738)),
    ):
        add(identity, "image", "Scout flag", bounds(image, box, FLAG), "painted-flag-pixels", parent)
        if held:
            if ready is None:
                raise VisionError("Original HUD Hold glyph requires its ready baseline")
            add(f"{identity}-hold", "text", "H", held_glyph(image, ready, box), "glyph-difference-pixels", identity)
    root = element("hud", "group", "Measured map HUD elements", union([row["bounds"] for row in elements]),
                   "visible-element-union")
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": [root, *elements]}


def map_state(driver):
    world = reference.native(driver)
    memory = reference.NativeMemory(driver)
    try:
        return {
            "world": world,
            "active_mode": memory.image_word(production.MAP_MODE, signed=True),
            "active_unit_runtime_id": memory.image_word(production.MAP_SELECTION, signed=True),
            "owner_energy": memory.image_word(social.FACTION_ENERGY + social.FACTION_STRIDE, signed=True),
            "modal_state": memory.image_word(production.creation.stock.MODAL_STATE, signed=True),
        }
    finally:
        memory.close()


def observe(driver, vision, path, checkpoint, ready=None):
    previous = None
    last_error = None
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = map_state(driver)
        human, = [row for row in state["world"]["units"] if row["owner"] == 1]
        selection = (state["active_mode"], state["active_unit_runtime_id"], human["order_code"])
        if selection != contract.MODES[checkpoint] or state["modal_state"]:
            previous = None
            time.sleep(.25)
            continue
        try:
            with vision.Image.open(path) as frame:
                locations = locate(frame.convert("RGB"), ready, state, vision.vision)
        except VisionError as error:
            last_error = error
            previous = None
            time.sleep(.25)
            continue
        point = {"checkpoint": checkpoint, "state": state, "locations": locations}
        if point == previous:
            return point
        previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original map HUD locations did not settle at {checkpoint}: {last_error}")


def capture(driver, observer, vision, directory):
    maps = driver.work / "game/maps"
    for path in maps.glob("*"):
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = reference.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    reference.setup(driver, observer, vision, directory, reference.FIXTURE["reference_rng_seed"])
    ready_path = directory / "ready-scout.png"
    ready = observe(driver, vision, ready_path, "ready-scout")
    reference.timing.hold_units(driver)
    with vision.Image.open(ready_path) as previous:
        held = observe(driver, vision, directory / "hold-scout.png", "hold-scout", previous.convert("RGB"))
    expected = deepcopy(ready["state"]["world"])
    human, = [row for row in expected["units"] if row["owner"] == 1]
    human["order_code"] = 2
    if held["state"]["world"] != expected:
        raise ProtocolError("Original HUD Hold changed additional observed world fields")
    output = {"checkpoints": [ready, held]}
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
    first_fingerprint = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="map-hud-locations-", dir=args.artifacts))
    print(f"Original map HUD capture artifacts: {directory}", file=sys.stderr, flush=True)
    observer = reference.base.FactionVision()
    vision = reference.transport.base.ContextVision()
    driver = None
    try:
        driver = reference.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != first_fingerprint:
            raise ProtocolError("Original map HUD location recorder changed during recording")
        write_response(dict(
            driver.metadata,
            adapter_sha256=first_fingerprint,
            contract=contract.ALGORITHM,
            map_sha256=hashlib.sha256(terrain).hexdigest(),
            ocr_version=vision.vision.version,
            ocr_model_sha256=vision.vision.model_sha256,
        ), [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original map HUD locations failed: {error}", file=sys.stderr)
        raise SystemExit(1)
