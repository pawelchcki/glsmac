#!/usr/bin/env python3
"""Measure the original Classic map and HUD at 800×600 from a genuine saved turn."""

import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_conquer_save_resume_original as saved
from ui import classic_menu_viewport_original as viewport
from ui import classic_to_crossfire_load_original as source_save
from ui import classic_workshop_locations_original as controls
from ui import classic_workshop_viewport_original as settling


CASES = Path(__file__).with_name("cases") / "classic-map-viewport.json"
FILE = "TRACE.SAV"


def read_selector(image, ocr):
    reader = controls.Painter(image, ocr)
    editor = saved.editor
    root = "load"
    reader.add(root, "dialog", "Load", (239, 195, 572, 585),
               {editor.OUTLINE}, "painted-frame")
    reader.glyph("load-title", "LOAD", (359, 203, 454, 228), saved.stock.files.TEAL, root, verify=True)
    reader.panel("file-list", "Save file list", (253, 226, 564, 526), root)
    for i, label in enumerate(("..", "AUTO", FILE)):
        top = 234 + i * 22
        selected = i == 2
        row = f"file-{i}"
        reader.add(f"{row}-icon", "image", label, (258, top, 280, top + 18), saved.stock.files.ICONS,
                   "painted-icon", "file-list")
        reader.glyph(row, label, (280, top, 434, top + 18), saved.NAVY if selected else editor.BLUE,
                     "file-list", verify=bool(i), selected=selected)
        if selected:
            reader.add("selected-file", "option", FILE, (256, top, 562, top + 18),
                       editor.SELECTED, "painted-selection", "file-list", selected=True)
    reader.add("filename", "field", "Load filename", (257, 522, 560, 548),
               {editor.BLUE}, "painted-control", root)
    for key, label, area, glyph in (
        ("ok", "OK", (259, 546, 409, 570), (321, 554, 345, 567)),
        ("cancel", "CANCEL", (408, 546, 559, 570), (451, 554, 515, 567)),
    ):
        reader.add(key, "button", label, area, controls.BUTTON, "painted-control", root)
        reader.glyph(f"{key}-label", label, glyph, editor.BLACK, key, verify=True)
    return {"elements": reader.elements}


def read_hud(image, ocr, zoomed, moved):
    reader = controls.Painter(image, ocr)
    hud = controls.hud
    for identity, caption, area, color in (
        ("unit-pane", "Unit pane", (4, 400, 138, 595), hud.GREEN_OUTLINE),
        ("tile-pane", "Tile pane", (138, 400, 242, 533), hud.GREEN_OUTLINE),
        ("occupants", "Tile occupants", (138, 533, 541, 594), hud.GREEN_OUTLINE),
        ("central", "Central status", (260, 406, 541, 520), hud.GREEN_OUTLINE),
        ("left-info", "Left information pane", (267, 413, 503, 510), hud.DARK_OUTLINE),
        ("campaign", "Campaign status", (560, 556, 678, 592), hud.DARK_OUTLINE),
    ):
        bounds = hud.frame(image, area, color)
        reader.elements.append(controls.paint.element(identity, "panel", caption, bounds, "painted-frame"))
    for identity, label, box, origin, glyph in (
        ("menu", "MENU", (0, 348, 132, 390), (20, 370), (22, 359, 108, 379)),
        ("commlink", "COMMLINK", (667, 348, 800, 391), (695, 373), (684, 360, 791, 381)),
    ):
        face = hud.button_face(image, box, origin, hud.HUD_BUTTON)
        reader.elements.append(controls.paint.element(identity, "button", label, face, "painted-control"))
        reader.glyph(f"{identity}-label", label, glyph, hud.ORANGE_TEXT, identity, verify=True)
    reader.add("turn", "button", "TURN COMPLETE", (555, 396, 799, 431),
               {hud.ORANGE_TEXT}, "painted-outline")
    reader.glyph("turn-label", "TURN COMPLETE", (606, 403, 783, 424), hud.ORANGE_TEXT,
                 "turn", verify=True)
    for key, label, area, colors, parent in (
        ("messages", "M", (503, 411, 534, 440), controls.spatial.CONTROL_FILL, "central"),
        ("information", "I", (503, 482, 534, 509), controls.spatial.CONTROL_FILL, "central"),
        ("globe", "Globe icon", (677, 554, 737, 594), {controls.rules.BLUE_TEXT, controls.TEXT}, None),
        ("map-display", "Map display icon", (733, 554, 800, 597), {controls.DARK_TEXT}, None),
        ("minimap-land", "Minimap land paint", (650, 464, 735, 512), {(80, 65, 51)}, None),
        ("minimap-water", "Minimap water paint", (650, 464, 735, 512), {(14, 37, 75)}, None),
        ("minimap-light", "Minimap light pixels", (650, 464, 735, 512), {(226, 203, 176)}, None),
    ):
        reader.add(key, "image" if key.startswith("minimap") else "button", label, area, colors,
                   "painted-pixels", parent)
    green = hud.GREEN_TEXT
    for identity, label, area, verify in (
        ("unit", "SCOUT PATROL" if moved else "UNITY ROVER", (39, 471, 104, 484), True),
        ("stats", "Unit combat and movement statistics", (53, 483, 89, 494), False),
        ("morale", "Unit morale", (12, 494, 78, 506), False),
        ("moves", "MOVES: 1", (11, 516, 68, 527), True),
        ("order", "NO ORDERS", (11, 527, 66, 538), True),
    ):
        reader.glyph(identity, label, area, green, "unit-pane", verify=verify)
    if not moved:
        reader.glyph("home", "BUNKER 118", (11, 505, 77, 516), green, "unit-pane", verify=True)
    reader.glyph("elevation", "ELEV: 116M" if moved else "ELEV: 1738M", (145, 454, 212, 466),
                 green, "tile-pane", verify=True)
    reader.glyph("weather", "FLAT & RAINY" if moved else "FLAT & MOIST", (145, 466, 213, 478),
                 green, "tile-pane", verify=True)
    reader.glyph("year", "MISSION YEAR 2169", (565, 558, 680, 573),
                 hud.TEAL_TEXT, "campaign", verify=True)
    reader.glyph("credits", "Energy readout", (563, 574, 627, 589), hud.TEAL_TEXT, "campaign")
    reader.glyph("credits-digits", "91", (604, 575, 625, 586), hud.TEAL_TEXT, "credits", verify=True)

    dx, dy = (32, 2) if zoomed else (0, 0)
    for key, label, (left, top, right, bottom) in (
        ("bunker-caption", "BUNKER 118", (493, 181, 564, 194)),
        ("bunker-project", "(GOV: SCOUT PATROL)", (475, 196, 584, 209)),
    ):
        reader.glyph(key, label, (left + dx, top + dy, right + dx, bottom + dy),
                     saved.first.OWNED_LABEL, None, verify=True)
    return {"elements": reader.elements}


def capture(args, folder, spec):
    source, destination = folder / "source", folder / "800"
    source.mkdir()
    destination.mkdir()
    ocr = controls.vision.MenuVision()
    try:
        source_file, source_trace, count, source_metadata = source_save.source_capture(args, ocr, source, spec)
        source_bytes = sha256(source_file.read_bytes()).digest()
        driver = viewport.classic_800(args.assets, args.wine, destination)
        try:
            copy = driver.executable.parent / "saves" / FILE
            if copy.exists():
                raise ProtocolError("Unexpected existing original Classic target save")
            copy.parent.mkdir(exist_ok=True)
            shutil.copyfile(source_file, copy)
            viewport.start(driver)
            trace = []
            centers = viewport.classic.MAIN_CENTERS
            for phase, index in (("title", 0), ("load-title-focused", 3)):
                if index:
                    for _ in range(3):
                        driver.key("ArrowDown")
                        time.sleep(.15)
                locations = viewport.settled(driver, ocr, destination / f"{phase}.png",
                                             centers, "START GAME", index)
                trace.append({"id": phase, "locations": locations})
            driver.key("Enter")
            locations = settling.settle(driver, ocr, destination / "load-file-selected.png",
                                        lambda image: read_selector(image, ocr))
            trace.append({"id": "load-file-selected", "locations": locations})

            for point in spec["target_steps"]:
                identity, command = point["id"], point["key"]
                saved.press(driver, [command], FILE)

                def paint(image):
                    return read_hud(image, ocr, point.get("zoomed", False), point.get("moved", False))

                locations = settling.settle(driver, ocr, destination / f"{identity}.png", paint)
                world = saved.scenario.state(driver)
                trace.append({"id": identity, "locations": locations, "world": world})
            if any(canonical(point["world"]) != canonical(source_trace[-1]["world"]) for point in trace[3:6]):
                raise ProtocolError("Original Classic viewport or zoom changed the saved native world")
            moved = trace[-1]["world"]
            rover = moved["units"][2]
            if (rover["x"], rover["y"], rover["moves_spent"]) != (26, 22, 9):
                raise ProtocolError("Classic smaller viewport did not spend the saved Rover's remaining move")
            if any(sha256(path.read_bytes()).digest() != source_bytes for path in (source_file, copy)):
                raise ProtocolError("Original Classic zoom and movement altered the source save bytes")
            metadata = dict(driver.metadata, ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
            source_info = {"case": spec["source_case"], "executable_sha256": source_metadata["executable_sha256"],
                           "launch_checkpoints": count, "save_checkpoints": len(source_trace), "bytes_preserved": True}
            return metadata, {"space": controls.spatial.VIEWPORT_SPACE, "size": list(viewport.SIZE),
                              "source": source_info, "trace": trace}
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
        raise ProtocolError("Expected the declared Classic 800px map case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-conquer-map-800-", dir=args.artifacts))
    metadata, result = capture(args, folder, case["input"])
    sources = (Path(__file__), CASES, *(Path(module.__file__) for module in
                                      (viewport, controls, settling, source_save, saved)))
    digest = sha256(b"".join(source.read_bytes() for source in sources)).hexdigest()
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=digest),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
