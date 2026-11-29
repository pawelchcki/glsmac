#!/usr/bin/env python3
"""Observe original Classic Editor raising and lowering a stock coastal tile."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import re
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_conquer_eradication_original as scenario
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-coastal-elevation.json"
LAUNCH = HERE / "observations/smac-gog-classic-conquer-capture.json"
first, stock, hq, editor, hud = scenario.first, scenario.stock, scenario.hq, scenario.editor, scenario.hud
NATIVE = first.native
WIDTH, HEIGHT = 48, 48
TARGET = (24, 14)
SURVEY = {"target": TARGET, "east": (26, 14), "north": (24, 12), "west": (22, 14)}
NEIGHBORHOOD = (TARGET, (22, 14), (26, 14), (24, 12), (24, 16), (23, 13), (25, 13), (23, 15), (25, 15))
FIELDS = ("altitude_band", "contour", "rainfall", "region")
LAND_PAINT = {(87, 46, 43), (113, 61, 49), (70, 36, 39)}
SHORE_PAINT = {(17, 68, 89), (17, 66, 88), (17, 63, 87), (22, 74, 94), (28, 80, 99), (17, 57, 84)}
PATCH_FROM_CAPTION = (63, -3, 89, 15)
TARGET_HUD = {
    "initial": ("OCEANSHELF", "DEPTH:750M"),
    "raised": ("ELEV:[0-9]+M", "FLAT&MOIST"),
    "lowered": ("OCEANSHELF", "DEPTH:[0-9]+M"),
}


def fingerprint():
    digest = hashlib.sha256(scenario.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, LAUNCH, Path(editor.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def terrain(driver):
    with ExitStack() as close:
        memory = NATIVE.ClassicMemory(driver)
        close.callback(memory.close)
        width, height = (memory.word(field) for field in (NATIVE.MAP_WIDTH, NATIVE.MAP_HEIGHT))
        pointer = memory.word(NATIVE.MAP_POINTER)
        if (width, height) != (WIDTH, HEIGHT) or not pointer:
            raise ProtocolError("original Conquer terrain census dimensions differ")
        result = {}
        for y in range(height):
            for x in range(y % 2, width, 2):
                offset = NATIVE.tile_offset(x, y, width, height)
                # The pinned Classic tile prefix supplies climate, contour and region.
                climate, contour, _, region = memory.read(pointer + offset, 4)
                result[x, y] = (climate >> 5, contour, (climate >> 3) & 3, region)
        if memory.word(NATIVE.MAP_POINTER) != pointer:
            raise ProtocolError("original Conquer map allocation moved during the census")
    return result


def named(values):
    return dict(zip(FIELDS, values, strict=True))


def changes(before, after):
    return [{"xy": list(point), "before": named(values), "after": named(after[point])}
            for point, values in before.items() if values != after[point]]


def tile_records(current):
    return [{"x": x, "y": y, "address_offset_bytes": NATIVE.tile_offset(x, y, WIDTH, HEIGHT), **named(current[x, y])}
            for x, y in NEIGHBORHOOD]


def editor_panel(image, ocr):
    zero = (611, 616, 628, 625)
    shape = stock.paint.text(image, zero, editor.EDITOR_GREEN, ocr, compact=True)
    if shape != "O" and shape != "0":
        raise VisionError("original Conquer editor does not show the single-square brush")
    return {
        "frame": hq.bounds(image, (259, 574, 764, 687), {editor.OUTLINE}),
        "mode": editor.label(image, ocr, (554, 605, 718, 615), "EDITING: ELEVATIONS", editor.EDITOR_GREEN),
        "brush_value": {"amount": 0, "bounds": hq.bounds(image, zero, {editor.EDITOR_GREEN})},
        "brush_label": editor.label(image, ocr, (554, 616, 611, 625), "BRUSH SIZE:", editor.EDITOR_GREEN),
        "tools": editor.cell_grid(image, 269, 583, 44, 19, 5, 5, {(17, 50, 79), (53, 61, 115), *editor.SELECTED}),
    }


def read_line(image, ocr, box, wanted):
    seen = stock.paint.text(image, box, hud.GREEN_TEXT, ocr, compact=True)
    matches = re.fullmatch(wanted, seen) if "[0-9]" in wanted else seen == wanted
    if not matches:
        raise VisionError(f"original coastal HUD reads {seen!r}, expected {wanted!r}")
    return {"label": seen, "bounds": hq.bounds(image, box, {hud.GREEN_TEXT})}


def tile_pose(image, ocr, step):
    at, phase = step["at"], step.get("hud_phase", step["phase"])
    if at == "target":
        first_line, second_line = TARGET_HUD[phase]
    elif at == "east":
        first_line, second_line = "ELEV:576M", "FLAT&ARID" if phase == "raised" else "FLAT&MOIST"
    elif at == "north":
        first_line, second_line = "ELEV:416M", "ROLLING&MOIST"
    else:
        first_line, second_line = "OCEANSHELF", "DEPTH:626M"
    return {
        "tile": scenario.selected_tile(image, ocr, list(SURVEY[at])),
        "pane": hud.frame(image, (138, 568, 242, 701), hud.GREEN_OUTLINE),
        "thumbnail": stock.spatial.measure_bounds(image, (146, 578, 231, 616),
                                                   lambda rgb: rgb not in {(0, 0, 0), (13, 23, 36)}),
        "terrain_lines": [
            read_line(image, ocr, (140, 620, 235, 636), first_line),
            read_line(image, ocr, (140, 636, 236, 652), second_line),
        ] + ([read_line(image, ocr, (140, 650, 238, 665), "XENOFUNGUS")] if at == "east" else []),
    }


def runs(values, gap):
    groups = []
    for value in values:
        if not groups or value - groups[-1][-1] > gap:
            groups.append([])
        groups[-1].append(value)
    return groups


def coast_anchor(image, ocr):
    pixels = image.load()
    ink = first.FOREIGN_LABEL
    rows = {y: [x for x in range(140, 1010) if pixels[x, y] == ink] for y in range(508)}
    for ys in runs([y for y, row in rows.items() if row], 2):
        if not 7 <= ys[-1] - ys[0] <= 17:
            continue
        xs = sorted({x for y in ys for x in rows[y]})
        for word in runs(xs, 8):
            if 44 <= word[-1] - word[0] <= 64:
                box = (word[0], ys[0], word[-1] + 1, ys[-1] + 1)
                try:
                    return first.label(image, ocr, box, "VIRGIN SOIL", ink={ink})
                except VisionError:
                    continue
    raise VisionError("original Conquer Virgin Soil map anchor is not visible")


def coast_paint(image, ocr, is_land):
    anchor = coast_anchor(image, ocr)
    origin = anchor["bounds"][:2]
    patch = tuple(value + origin[index % 2] for index, value in enumerate(PATCH_FROM_CAPTION))
    wanted = LAND_PAINT if is_land else SHORE_PAINT
    unwanted = SHORE_PAINT if is_land else LAND_PAINT
    pixels = {color: count for count, color in image.crop(patch).getcolors(512)}
    found = sum(pixels.get(color, 0) for color in wanted)
    if found < 120 or any(pixels.get(color, 0) for color in unwanted):
        raise VisionError("original Conquer coastal map patch does not show the selected surface")
    return {
        "surface": "land" if is_land else "shelf",
        "bounds": hq.bounds(image, patch, wanted),
        "anchor": anchor,
    }


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    values = {"campaign": first.viewport(image, ocr)}
    if view == "menu":
        values["menu"] = editor.menu(image, ocr, menu_ocr, 7, True)
        child = values["menu"]["child"]
        if not {"PLACE ELEVATIONS", "PLACE AT CURSOR", "REMOVE AT CURSOR"} <= {row.get("label") for row in child["rows"]}:
            raise VisionError("original Conquer Edit Map commands are absent")
        return values
    values["editor"] = editor_panel(image, ocr)
    if view == "tile":
        values.update(tile_pose(image, ocr, step))
        if step["at"] == "target":
            values["coast"] = coast_paint(image, ocr, step["phase"] == "raised")
    return values


def validate_route(trace):
    points = {row["id"]: row for row in trace}
    initial = points["initial-shelf"]
    after = points["target-raised-refreshed"]
    lowered = points["target-lowered-refreshed"]
    if initial["terrain_changes"] or [row["xy"] for row in after["terrain_changes"]] != [[24, 14], [26, 14]]:
        raise ProtocolError("original coastal elevation spread to unexpected tiles")
    if [row["xy"] for row in lowered["terrain_changes"]] != [[24, 14]]:
        raise ProtocolError("original Remove at Cursor left unexpected neighboring changes")
    target = [row["neighborhood"]["tiles"][0] for row in (initial, after, lowered)]
    if ([(row["altitude_band"], row["region"]) for row in target] != [(2, 65), (3, 1), (2, 65)]
            or target[0]["contour"] != 45 or target[2]["contour"] == target[0]["contour"]):
        raise ProtocolError("original target elevations or land/sea regions differ")
    for identity, previous in (("place-updates-coast-first", initial), ("remove-updates-coast-first", after)):
        if points[identity]["locations"]["terrain_lines"] != previous["locations"]["terrain_lines"]:
            raise ProtocolError("original edit did not retain the previously painted HUD before refresh")


def capture(driver, ocr, menu_ocr, folder, config):
    prior = read_json(first.CASES)
    case, = prior["cases"]
    old = validate_observations(read_json(LAUNCH), prior)[config["launch_prefix"]]["trace"]
    source = driver.executable.parent / "scenarios" / case["input"]["asset"]
    if hashlib.sha256(source.read_bytes()).hexdigest() != case["input"]["asset_sha256"] or tuple(config["target"]) != TARGET:
        raise ProtocolError("unsupported original Classic coastal scenario or target")
    driver.start()
    title = stock.classic.settled(driver, ocr, folder / "title.png", stock.classic.MAIN_CENTERS, "START GAME", 0)
    prefix = [{"id": "title", "view": "main", "locations": title}]
    for step in case["input"]["steps"][:config["launch_checkpoints"] - 1]:
        first.press(driver, step["actions"])
        surface = stock.landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                         lambda image: first.observe(image, ocr, step))
        point = {"id": step["id"], "view": step["view"], "locations": surface}
        if step.get("world"):
            point["world"] = first.read_world(driver)
        prefix.append(point)
    if canonical(prefix) != canonical(old[:config["launch_checkpoints"]]):
        raise ProtocolError("original coastal trace differs from the frozen stock launch")

    actors, original = scenario.state(driver), terrain(driver)
    trace = []
    for step in config["steps"]:
        identity = step["id"]
        receipt = None
        if step.get("seed_before"):
            before = terrain(driver)
            private = folder / f"{identity}-rng"
            private.mkdir()
            receipt = first.seed(driver, private, config["seed"])
            if terrain(driver) != before:
                raise ProtocolError("original Classic RNG fixture changed guarded terrain fields")
        first.press(driver, step["actions"])
        locations = stock.landing.settled(driver, ocr, folder / f"{identity}.png",
                                          lambda image: observe(image, ocr, menu_ocr, step))
        current = terrain(driver)
        if scenario.state(driver) != actors:
            raise ProtocolError(f"original coastal editor changed a guarded actor at {identity}")
        point = {"id": identity, "view": step["view"], "locations": locations,
                 "neighborhood": {"tiles": tile_records(current)}, "terrain_changes": changes(original, current)}
        if receipt is not None:
            point["seed_readback"] = receipt
        trace.append(point)
        (folder / "coastal-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    validate_route(trace)
    return {
        "size": [1024, 768], "space": stock.spatial.VIEWPORT_SPACE,
        "launch": {"case": config["launch_prefix"], "checkpoints": len(prefix),
                   "observation_sha256": hashlib.sha256(LAUNCH.read_bytes()).hexdigest()},
        "world": actors, "verified_equal_actor_snapshots": len(trace),
        "terrain_fields": list(FIELDS), "scanned_tiles_per_checkpoint": len(original), "trace": trace,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Classic coastal case")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-coastal-elevation-", dir=args.artifacts))
    print(f"Private Classic coastal elevation frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = stock.MenuVision()
        close.callback(ocr.close)
        menu = editor.menus.glyphs.IngameMenuVision()
        close.callback(menu.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, menu, folder, case["input"])
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("original Classic coastal recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
