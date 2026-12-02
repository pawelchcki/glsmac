#!/usr/bin/env python3
"""Trace the original compact Map zoom controls and a viewport tile pick."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import map_pick_original as large_pick, map_zoom_original as large_zoom, original
from ui import classic_reports_viewport_original as compact_original
from ui import crossfire_minimap_viewport_original as compact
from ui import ingame_menu_locations_original as menu
from ui import original_audio_monitor as sink
from ui import spatial
from ui.vision import VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-map-zoom.json"
MINIMAP = UI / "observations/smacx-gog-2.0-crossfire-minimap-viewport.json"
LARGE_ZOOM = large_zoom.CASES.parents[1] / "observations/smacx-gog-2.0-map-zoom-locations.json"
LARGE_PICK = large_pick.CASES.parents[1] / "observations/smacx-gog-2.0-map-pick-locations.json"
CONTRACT = "ui.crossfire_map_zoom.v1"
CURSOR_STROKE = {(193, 142, 117)}
ACTIVE_HEADER = {(235, 92, 0), (232, 136, 8)}
setup, small = compact.setup, compact.small
ROW_IDENTITIES = (
    ("view-map", "VIEW MAP", "V"), None,
    ("zoom-in", "ZOOM IN", "Z"), ("zoom-out", "ZOOM OUT", "X"),
    ("standard-zoom-in", "STANDARD ZOOM IN", "SHIFT+Z"), ("standard-zoom-out", "STANDARD ZOOM OUT", "SHIFT+X"),
    ("full-zoom-in", "FULL ZOOM IN", "CTRL+Z"), ("full-zoom-out", "FULL ZOOM OUT", "CTRL+X"),
    None,
    ("flattened-terrain", "TOGGLE FLATTENED TERRAIN", "CTRL+SHIFT+X"),
    ("map-grid", "TOGGLE MAP GRID", "CTRL+G"), ("base-grid", "TOGGLE BASE GRID", "CTRL+SHIFT+G"),
    ("autoforward-routes", "SHOW AUTOFORWARD ROUTES", "CTRL+SHIFT+B"),
    ("patrol-orders", "SHOW PATROL ORDERS", "SHIFT+P"), None,
    ("terrain-survey", "TERRAIN SURVEY", "T"),
    ("names-production", "HIDE/SHOW NAMES & PRODUCTION", "CTRL+N"),
    ("name-landmark", "NAME LANDMARK", "SHIFT+N"), ("erase-landmark", "ERASE LANDMARK", "CTRL+SHIFT+N"),
    ("locate-base", "LOCATE BASE...", "CTRL+B"), None,
    ("previous-cursor", "PREVIOUS CURSOR POSITION", "BACKSPACE"),
    ("next-cursor", "NEXT CURSOR POSITION", "SHIFT+BACKSPACE"), ("center", "CENTER SCREEN", "C"),
)
OCR_ROWS = {2, 3, 4, 5, 6, 7, 21, 23}


def fingerprint():
    digest = sha256(compact.fingerprint().encode())
    for path in (Path(__file__), CASES, MINIMAP, LARGE_ZOOM, LARGE_PICK,
                 Path(large_pick.__file__), Path(compact_original.__file__), Path(menu.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def bounds(image, region, palette):
    return spatial.measure_bounds(image, region, palette.__contains__)


def header_rows(image, vision, cascade_open):
    rows = []
    for index, label in enumerate(compact_original.HEADERS):
        top = 181 + index * 18
        selected = any(image.getpixel((120, y)) in ACTIVE_HEADER for y in range(top, top + 18))
        if selected != (cascade_open and label == "MAP"):
            raise VisionError("original compact Map menu heading focus has not settled")
        face = bounds(image, (4, top, 134, top + 18), menu.HEADER_BACKGROUND)
        ink = {(menu.HEADER_INK["active" if selected else "normal"])}
        glyphs = bounds(image, (7, top + 3, 104, top + 16), ink)
        if label == "MAP":
            setup.text(image, vision, tuple(glyphs), ink, label)
        rows.append({"id": label.lower(), "label": label, "bounds": face, "glyph_bounds": glyphs,
                     "selected": selected})
    return rows


def glyph_columns(image, top, row):
    # A gap separates each printed shortcut from its caption. Both are
    # identified from the currently painted original submenu.
    ink = setup.MENU_TEXT
    left, right = 148, 388
    columns = [x for x in range(left, right) if any(image.getpixel((x, y)) in ink for y in range(top + 2, top + 14))]
    if len(columns) < 2:
        raise VisionError(f"original compact Map menu row {row} is missing visible glyphs")
    gap, split = max((b - a, b) for a, b in zip(columns, columns[1:]))
    if gap < 10:
        raise VisionError(f"original compact Map menu row {row} has no separate shortcut")
    caption = (left, top + 2, split - gap + 1, top + 14)
    shortcut = (split, top + 2, right, top + 14)
    return caption, shortcut


def map_cascade(image, vision):
    fill = menu.CHILD_BACKGROUND
    shell = bounds(image, (138, 244, 393, 588), fill)
    left, top, right, bottom = shell
    if (right - left, bottom - top) != (251, 340):
        raise VisionError("original compact Map menu panel has not settled")
    rows = []
    for index, option in enumerate(ROW_IDENTITIES):
        y = top + index * 14
        face = bounds(image, (left, y, right, y + 14), fill)
        if option is None:
            rows.append({"index": index, "separator": True, "bounds": face})
            continue
        key, label, shortcut = option
        caption_box, shortcut_box = glyph_columns(image, y, index)
        ink = setup.MENU_TEXT
        caption_bounds = bounds(image, caption_box, ink)
        shortcut_bounds = bounds(image, shortcut_box, ink)
        if index in OCR_ROWS:
            caption = setup.text(image, vision, caption_box, ink)["label"]
            if caption != label and (index, caption) != (4, "STANDARD 200M IN"):
                raise VisionError(f"original compact Map menu {key} caption has not settled: {caption}")
            setup.text(image, vision, shortcut_box, ink, shortcut)
        rows.append({"id": key, "index": index, "label": label, "shortcut": shortcut, "bounds": face,
                     "glyph_bounds": caption_bounds, "shortcut_bounds": shortcut_bounds})
    return {"bounds": shell, "rows": rows}


def painted_menu(image, vision, cascade_open):
    result = {"bounds": bounds(image, (0, 174, 138, 352), menu.HEADER_BACKGROUND),
              "headers": header_rows(image, vision, cascade_open), "cascade": None}
    if cascade_open:
        result["cascade"] = map_cascade(image, vision)
    return result


def scene_paint(image, vision, base, unit, name, mode):
    result = compact.paint_anchors(image, vision, base, unit, name, True, sample_scout=mode == 1)
    result["view_cursor"] = None
    if mode == 0:
        if compact.optional_bounds(image, compact.ANCHOR_SCOPE, {large_zoom.anchor.SCOUT_HIGHLIGHT_COLOR}):
            raise VisionError("original selected Scout highlight has not cleared")
        result["scout_highlight"].update(sampled=True, visible=False)
        left, top, right, _ = result["base_label"]["bounds"]
        middle = (left + right) // 2
        stroke = bounds(image, (middle - 53, top - 45, middle + 53, top + 5), CURSOR_STROKE)
        if not (80 < stroke[2] - stroke[0] <= 96 and 30 < stroke[3] - stroke[1] <= 48):
            raise VisionError("original compact view-mode cursor outline has not settled")
        result["view_cursor"] = {"label": "View-mode cursor lit stroke", "bounds": stroke}
    result["hud"] = compact.read_hud(image, vision)
    return result


def observe(driver, image, vision, step, opened, reserves, identities, zoom_levels):
    state = compact.registry.hud.map_state(driver)
    if state["world"] != opened["world"] or state["owner_energy"] != reserves["1"]:
        raise ProtocolError("original compact map action changed the observed native world")
    native = {"mode": state["active_mode"], "unit_runtime_id": state["active_unit_runtime_id"],
              "modal_state": state["modal_state"]}
    view = step["view"]
    wanted = {"mode": step["mode"], "unit_runtime_id": opened["active_unit_runtime_id"],
              "modal_state": int(view == "map-menu")}
    if native != wanted:
        raise VisionError("original compact map mode or menu has not settled")
    world = state["world"]
    base, unit, name, camera = large_zoom.anchor.native_scene(driver, world, identities.state(world, "core"))
    zoom = step["zoom"]
    if (camera["zoom_factor"], camera["target_tile_xy"], camera["pixels_per_tile_xy"]) != (
        zoom, step["target"], zoom_levels[zoom]
    ):
        raise VisionError("original compact native camera target or pitch has not settled")
    menu_area = image.crop((4, 181, 133, 345))
    colors = menu_area.getcolors(menu_area.width * menu_area.height)
    menu_open = sum(count for count, pixel in colors if pixel in menu.HEADER_BACKGROUND) > 2000
    if menu_open != (view != "map"):
        raise VisionError("original compact parent menu has not settled")
    scenery = None if view == "map-menu" else scene_paint(image, vision, base, unit, name, step["mode"])
    menus = None if view == "map" else painted_menu(image, vision, view == "map-menu")
    return {"native_selection": native, "camera": camera, "menu": menus, "scene": scenery}


def settle_lit_cursor(driver, vision, frame, read):
    """Require two matching lit samples, allowing the cursor to blink between them."""
    prior = None
    last = None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            with vision.Image.open(frame) as screenshot:
                if screenshot.size != setup.SIZE:
                    raise ProtocolError("original compact cursor requires the physical 800×600 viewport")
                current = read(screenshot.convert("RGB"))
            if current == prior:
                return current
            prior = current
        except VisionError as error:
            last = error
        time.sleep(.08)
    raise ProtocolError(f"original lit view cursor did not settle at {frame.stem}: {last}")


def perform(driver, step, prior, world):
    if "key" in step:
        original.base.raw_key(driver, step["key"])
        return {"key": step["key"]}
    if "pointer" in step:
        target = step["target"]
        if any([row["x"], row["y"]] == target for kind in ("bases", "units") for row in world[kind]):
            raise ProtocolError("original viewport pick fixture expects an empty tile")
        point = step["pointer"]
        driver.click(*point)
        compact.move_pointer(driver, compact.NEUTRAL)
        return {"input_viewport_point": point, "target": "main-map"}
    name = step["control"]
    if name == "menu":
        box = prior["scene"]["hud"]["menu"]["bounds"]
    else:
        scope = prior["menu"]
        rows = scope["headers"] if name == "map" else scope["cascade"]["rows"]
        box, = [row["glyph_bounds"] for row in rows if row.get("id") == name]
    left, top, right, bottom = box
    point = [(left + right) // 2, (top + bottom) // 2]
    driver.click(*point)
    compact.move_pointer(driver, compact.NEUTRAL)
    return {"input_viewport_point": point, "target": name}


def capture(args, case, folder):
    spec = case["input"]
    if spec["viewport"] != list(setup.SIZE):
        raise ProtocolError("original compact Map zoom requires a physical 800×600 X display")
    mini, = read_json(MINIMAP)["observations"]
    zoom, = read_json(LARGE_ZOOM)["observations"]
    picks, = read_json(LARGE_PICK)["observations"]
    zoom_levels = {}
    for checkpoint in zoom["output"]["checkpoints"]:
        camera = checkpoint["state"]["rendered_map"]["native_camera"]
        zoom_levels[camera["zoom_factor"]] = camera["pixels_per_tile_xy"]
    large_camera = picks["output"]["trace"][1]["map"]["native_camera"]
    if large_camera["target_tile_xy"] != [21, 67]:
        raise ProtocolError("the compact pick requires the previously verified east target")
    with ExitStack() as close:
        audio = close.enter_context(sink.private_sink(folder))
        driver = small.start_small(args, folder)
        close.callback(driver.close)
        driver.env["PULSE_SERVER"] = audio["PULSE_SERVER"]
        driver.env["PULSE_SINK"] = sink.SINK
        vision = setup.MenuVision()
        close.callback(vision.close)
        display = small.device(driver)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        small.launch_original(driver, spec["video_mode"])
        setup.start_world(driver, vision, folder, spec["seed"])
        compact.move_pointer(driver, compact.NEUTRAL)
        opened = compact.registry.hud.map_state(driver)
        world = opened["world"]
        reserves = compact.energy.read_savings(driver)
        if (world, reserves) != (mini["output"]["world"], mini["output"]["energy_reserves"]):
            raise ProtocolError("original compact Map zoom differs from its frozen lower-map opening")
        trace, identities = [], original.Identity(world)
        for step in spec["steps"]:
            action = perform(driver, step, trace[-1], world) if trace else None
            identity = step["id"]
            settle = setup.settle if step["mode"] else settle_lit_cursor
            point = settle(driver, vision, folder / f"{identity}.png",
                           lambda image: observe(driver, image, vision, step, opened, reserves, identities,
                                                 zoom_levels))
            if compact.energy.read_savings(driver) != reserves:
                raise ProtocolError(f"original compact Map zoom changed a guarded treasury at {identity}")
            trace.append({"id": identity, "action": action, **point})
        if small.device(driver) != display:
            raise ProtocolError("original display changed during compact Map zoom")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                        map_sha256=sha256(terrain).hexdigest(), ocr_version=vision.version,
                        ocr_model_sha256=vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": list(setup.SIZE), "desktop": display,
                      "audio_route": "private-null-sink", "world": world, "energy_reserves": reserves, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original compact Map zoom case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-map-zoom-800-", dir=args.artifacts))
    print(f"Private original compact Map zoom captures: {folder}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, folder)
    if initial != metadata["adapter_sha256"] or initial != fingerprint():
        raise ProtocolError("original compact Map zoom recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px Map zoom capture failed: {error}")
