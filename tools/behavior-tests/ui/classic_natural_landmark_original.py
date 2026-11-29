#!/usr/bin/env python3
"""Observe original Classic placement and removal of the named New Sargasso landmark."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_coastal_elevation_original as coast
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-natural-landmark.json"
LAUNCH = coast.LAUNCH
first, stock, editor, hq, hud, native = coast.first, coast.stock, coast.editor, coast.hq, coast.hud, coast.NATIVE
NAME = "NEW SARGASSO"
LABEL = (434, 252, 528, 273)
WHITE = (255, 255, 255)
LANDMARK_FLAG = 0x10
FUNGUS_FLAG = 0x20
TARGET = (12, 8)
TILES = {"target": TARGET, "east": (14, 8), "north": (12, 6)}
NEIGHBORS = (TARGET, (10, 8), (14, 8), (12, 6), (12, 10), (11, 7), (13, 7), (11, 9), (13, 9))
FIELDS = ("altitude_band", "contour", "rainfall", "region", "landmark_flags", "fungus")
CHOICES = (
    ("GARLAND CRATER", "MOUNT PLANET", "MONSOON JUNGLE", "URANIUM FLATS", NAME, "THE RUINS", "GREAT DUNES"),
    ("FRESHWATER SEA", "SUNNY MESA", "NESSUS CANYON", "GEOTHERMAL SHALLOWS", "PHOLUS RIDGE",
     "BOREHOLE CLUSTER", "MANIFOLD NEXUS"),
)


def fingerprint():
    digest = hashlib.sha256(coast.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, LAUNCH):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def terrain(driver):
    with ExitStack() as close:
        memory = native.ClassicMemory(driver)
        close.callback(memory.close)
        dimensions = tuple(memory.word(field) for field in (native.MAP_WIDTH, native.MAP_HEIGHT))
        pointer = memory.word(native.MAP_POINTER)
        if dimensions != (48, 48) or not pointer:
            raise ProtocolError("original Conquer landmark census dimensions differ")
        result = {}
        for y in range(dimensions[1]):
            for x in range(y % 2, dimensions[0], 2):
                offset = native.tile_offset(x, y, *dimensions)
                # Measure the verified Classic climate, continent region, contents and landmark flags.
                climate, contour, region, contents, landmarks = struct.unpack("<BBxB4xII", memory.read(pointer + offset, 16))
                result[x, y] = (climate >> 5, contour, (climate >> 3) & 3, region,
                                landmarks & 0xffff, bool(contents & FUNGUS_FLAG))
        if memory.word(native.MAP_POINTER) != pointer:
            raise ProtocolError("original Conquer landmark map changed allocations during the census")
        return result


def named(values):
    return dict(zip(FIELDS, values, strict=True))


def nearby(current):
    return [{"x": x, "y": y, "address_offset_bytes": native.tile_offset(x, y, 48, 48), **named(current[x, y])}
            for x, y in NEIGHBORS]


def delta(before, after):
    return [{"xy": list(xy), "before": named(values), "after": named(after[xy])}
            for xy, values in before.items() if values != after[xy]]


def picker(image, ocr, step):
    picked = []
    for column, names in enumerate(CHOICES):
        x0, x1 = (270, 510) if column == 0 else (511, 751)
        for row, name in enumerate(names):
            top = 292 + 22 * row
            selected = name == step["choice"]
            editor.selection(image, selected, name, (x1 - 12, top + 9))
            picked.append({"row": row, "column": column, "selected": selected,
                           "label": first.label(image, ocr, (x0 + 3, top + 2, x1 - 8, top + 19),
                                                name, ink={editor.BLACK}),
                           "bounds": hq.bounds(image, (x0, top, x1, top + 22), editor.SELECTED if selected else editor.NORMAL)})
    title = f"SELECT NATURAL LANDMARK TO {step['mode'].upper()}"
    return {
        "frame": hq.bounds(image, (248, 255, 774, 550), {editor.OUTLINE}),
        "title": first.label(image, ocr, (350, 258, 676, 282), title),
        "list_frame": hq.bounds(image, (266, 285, 758, 454), {editor.OUTLINE}),
        "choices": picked,
        "ok": editor.button(image, ocr, (270, 457, 511, 488), (370, 464, 414, 482), "OK"),
        "cancel": editor.button(image, ocr, (512, 457, 752, 488), (582, 464, 682, 482), "CANCEL"),
    }


def painted_name(image, ocr, placed):
    colors = {color for _, color in image.crop(LABEL).getcolors(8192)}
    if (WHITE in colors) != placed:
        raise VisionError("original Conquer landmark label paint does not match its lifecycle")
    if not placed:
        return None
    return first.label(image, ocr, LABEL, NAME, ink={WHITE})


def hud_pose(image, ocr, step):
    at = TILES[step["at"]]
    coordinate_box = (183, 679, 239, 694)
    coordinate = stock.paint.text(image, coordinate_box, hud.GREEN_TEXT, ocr, compact=True)
    if coordinate != f"({at[0]},{at[1]})":
        raise VisionError(f"original Conquer landmark selected {coordinate!r}")
    phase = step.get("hud_phase", step["phase"])
    kind = "OCEAN" if phase == "initial" else "OCEANSHELF"
    depth_box = (141, 636, 238, 652)
    depth = stock.paint.text(image, depth_box, hud.GREEN_TEXT, ocr, compact=True)
    number = re.fullmatch(r"DEPTH:?(\d+)M", depth)
    if not number:
        raise VisionError(f"original Conquer ocean depth is unreadable: {depth!r}")
    feature_box = (141, 650, 238, 665)
    has_feature = any(color == hud.GREEN_TEXT for _, color in image.crop(feature_box).getcolors(8192))
    return {
        "tile": {"coordinates": list(at), "text": coordinate,
                 "bounds": hq.bounds(image, coordinate_box, {hud.GREEN_TEXT})},
        "pane": hud.frame(image, (138, 568, 242, 701), hud.GREEN_OUTLINE),
        "thumbnail": stock.spatial.measure_bounds(image, (146, 578, 231, 616),
                                                   lambda color: color not in {(0, 0, 0), (13, 23, 36)}),
        "terrain": coast.read_line(image, ocr, (141, 620, 238, 636), kind),
        "depth": {"metres": int(number[1]), "bounds": hq.bounds(image, depth_box, {hud.GREEN_TEXT})},
        "feature": coast.read_line(image, ocr, feature_box, "SEAFUNGUS") if has_feature else None,
    }


def observe(image, ocr, menu_ocr, step):
    result = {"campaign": first.viewport(image, ocr)}
    view = step["view"]
    if view == "tool":
        result["editor"] = coast.editor_panel(image, ocr)
    elif view == "menu":
        result["menu"] = editor.menu(image, ocr, menu_ocr, 7, True)
        rows = result["menu"]["child"]["rows"]
        if not {"PLACE NATURAL LANDMARK", "REMOVE NATURAL LANDMARK"} <= {row.get("label") for row in rows}:
            raise VisionError("original Conquer map menu landmark commands are absent")
    elif view == "picker":
        result["picker"] = picker(image, ocr, step)
    elif view == "tile":
        result["hud"] = hud_pose(image, ocr, step)
        result["landmark_name"] = painted_name(image, ocr, step["phase"] == "placed")
    else:
        raise ProtocolError(f"unknown original Conquer landmark view {view!r}")
    return result


def validate_route(trace, transitions):
    added = transitions["place"]
    removed = transitions["remove"]
    residual = transitions["residual"]
    if any(len(rows) != 81 for rows in (added, removed, residual)):
        raise ProtocolError("original New Sargasso changed an unexpected number of cells")
    if not all((row["before"]["altitude_band"], row["after"]["altitude_band"],
                row["before"]["landmark_flags"], row["after"]["landmark_flags"]) == (1, 2, 0, LANDMARK_FLAG)
               for row in added):
        raise ProtocolError("original New Sargasso did not paint the ocean-shelf landmark footprint")
    if not all((row["before"]["landmark_flags"], row["after"]["landmark_flags"], row["after"]["fungus"]) ==
               (LANDMARK_FLAG, 0, False) and row["before"]["contour"] == row["after"]["contour"] for row in removed):
        raise ProtocolError("original New Sargasso removal changed contours or retained landmark effects")
    points = {point["id"]: point["locations"] for point in trace}
    for a, b in (("open-ocean-target", "new-sargasso-placed"),
                 ("target-placed-refreshed", "new-sargasso-removed")):
        if points[a]["hud"] != points[b]["hud"]:
            raise ProtocolError("original New Sargasso HUD refreshed before the cursor moved")
    if points["target-removed-refreshed"]["hud"]["depth"] != points["target-placed-refreshed"]["hud"]["depth"]:
        raise ProtocolError("original New Sargasso removal did not preserve the new displayed depth")


def capture(driver, ocr, menu_ocr, folder, spec):
    prefix_cases = read_json(first.CASES)
    case, = prefix_cases["cases"]
    saved = validate_observations(read_json(LAUNCH), prefix_cases)[spec["launch_prefix"]]["trace"]
    asset = driver.executable.parent / "scenarios" / case["input"]["asset"]
    if hashlib.sha256(asset.read_bytes()).hexdigest() != case["input"]["asset_sha256"] or tuple(spec["target"]) != TARGET:
        raise ProtocolError("unsupported original Classic New Sargasso scenario")
    driver.start()
    title = stock.classic.settled(driver, ocr, folder / "title.png", stock.classic.MAIN_CENTERS, "START GAME", 0)
    prefix = [{"id": "title", "view": "main", "locations": title}]
    for step in case["input"]["steps"][:spec["launch_checkpoints"] - 1]:
        first.press(driver, step["actions"])
        surface = stock.landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                         lambda image: first.observe(image, ocr, step))
        point = {"id": step["id"], "view": step["view"], "locations": surface}
        if step.get("world"):
            point["world"] = first.read_world(driver)
        prefix.append(point)
    if canonical(prefix) != canonical(saved[:spec["launch_checkpoints"]]):
        raise ProtocolError("original New Sargasso route differs from the frozen stock Conquer launch")

    actors, phases = coast.scenario.state(driver), {"initial": terrain(driver)}
    trace = []
    for step in spec["steps"]:
        identity, phase = step["id"], step["phase"]
        receipt = None
        if step.get("seed_before"):
            previous = terrain(driver)
            receipt_dir = folder / f"{identity}-rng"
            receipt_dir.mkdir()
            receipt = first.seed(driver, receipt_dir, spec["seed"])
            if previous != terrain(driver):
                raise ProtocolError("original Classic RNG fixture changed observed terrain")
        first.press(driver, step["actions"])
        locations = stock.landing.settled(driver, ocr, folder / f"{identity}.png",
                                          lambda image: observe(image, ocr, menu_ocr, step))
        grid = terrain(driver)
        if phases.setdefault(phase, grid) != grid:
            raise ProtocolError(f"original New Sargasso changed observed terrain again at {identity}")
        if coast.scenario.state(driver) != actors:
            raise ProtocolError(f"original New Sargasso changed a guarded actor at {identity}")
        point = {"id": identity, "view": step["view"], "locations": locations,
                 "terrain_phase": phase, "neighborhood": {"tiles": nearby(grid)},
                 "landmark_tiles": sum(bool(values[4] & LANDMARK_FLAG) for values in grid.values())}
        if receipt is not None:
            point["seed_readback"] = receipt
        trace.append(point)
        (folder / "natural-landmark-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    initial, placed, removed = (phases[phase] for phase in ("initial", "placed", "removed"))
    transitions = {"place": delta(initial, placed), "remove": delta(placed, removed), "residual": delta(initial, removed)}
    validate_route(trace, transitions)
    return {
        "size": [1024, 768], "space": stock.spatial.VIEWPORT_SPACE,
        "launch": {"case": spec["launch_prefix"], "checkpoints": len(prefix),
                   "observation_sha256": hashlib.sha256(LAUNCH.read_bytes()).hexdigest()},
        "world": actors, "verified_equal_actor_snapshots": len(trace),
        "scanned_tiles_per_checkpoint": len(initial), "terrain_fields": list(FIELDS),
        "transitions": transitions, "trace": trace,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Classic natural landmark case")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-natural-landmark-", dir=args.artifacts))
    print(f"Private Classic New Sargasso frames: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("original Classic landmark recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
