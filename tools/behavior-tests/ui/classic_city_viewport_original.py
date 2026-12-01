#!/usr/bin/env python3
"""Measure the original Classic city and production picker at 800×600."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import shutil
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_production_locations_original as original_city
from ui import classic_conquer_save_resume_original as saved
from ui import classic_map_viewport_original as original_map
from ui import classic_menu_viewport_original as viewport
from ui import classic_to_crossfire_load_original as source_save
from ui import classic_workshop_locations_original as controls
from ui import classic_workshop_viewport_original as settling


CASES = Path(__file__).with_name("cases") / "classic-city-viewport.json"
TAB_LABELS = ("RESOURCE", "SUPPORT", "PSYCH")
PROJECTS = ("SCOUT PATROL", "COLONY POD", "(RELOCATE)", "RECYCLING TANKS",
            "NETWORK NODE", "COMMAND CENTER", "STOCKPILE ENERGY")
PLATE = controls.spatial.CONTROL_FILL


def control(reader, identity, label, plate, glyph, selected=None):
    state = {} if selected is None else {"selected": selected}
    reader.add(identity, "button", label, plate, PLATE, "painted-control", **state)
    reader.glyph(f"{identity}-label", label, glyph, controls.rules.BLACK, identity, verify=True, **state)


def read_city(image, ocr, expected_tab):
    reader = controls.Painter(image, ocr)
    reader.glyph("city-name", "BUNKER 118", (307, 416, 495, 453),
                 saved.first.OWNED_LABEL, "city-title", verify=True)
    for name, label, region in (
        ("city-title", "City title panel", (255, 400, 543, 454)),
        ("facilities", "Facilities pane", (598, 29, 737, 258)),
        ("resources", "Resource flows", (203, 257, 737, 328)),
        ("production", "Production pane", (3, 398, 138, 594)),
        ("queue", "Production queue", (138, 401, 242, 591)),
        ("inhabitants", "Inhabitants pane", (255, 452, 539, 516)),
        ("support", "Forces supported", (551, 396, 799, 596)),
        ("city-units", "Units present", (243, 530, 542, 594)),
    ):
        reader.panel(name, label, region)
    if expected_tab == "PSYCH":
        bounds = controls.spatial.measure_bounds(image, (202, 34, 595, 228),
                                                   lambda pixel: pixel not in controls.FILL)
        reader.elements.append(controls.paint.element("psych-content", "group", "Psych content", bounds, "painted-content"))
    else:
        reader.panel("central-view", "City central view", (198, 29, 600, 258))
    focused = []
    for label, x in zip(TAB_LABELS, (204, 334, 464), strict=True):
        identity = f"{label.lower()}-tab"
        selected = image.getpixel((x + 6, 244)) in original_city.city.SELECTED_TAB
        if selected:
            focused.append(label)
        control(reader, identity, label, (x, 232, x + 130, 256),
                (x + 17, 235, x + 113, 252), selected)
    if focused != [expected_tab]:
        raise controls.vision.VisionError(f"Original Classic city tab is {focused}")
    for identity, label, plate, glyph in (
        ("rename", "RENAME", (225, 352, 408, 375), (270, 355, 363, 374)),
        ("close-city", "OK", (408, 352, 590, 375), (482, 355, 519, 375)),
        ("change-production", "CHANGE", (136, 545, 239, 567), (153, 548, 221, 564)),
    ):
        control(reader, identity, label, plate, glyph)
    reader.glyph("project-name", "SCOUT PATROL", (15, 467, 129, 491), controls.DARK_TEXT,
                 "production", verify=True)
    queue_rows = []
    for top in range(436, 521, 12):
        queue_rows.append(controls.paint.bounds(image, (145, top, 236, top + 10), {(36, 91, 110)}))
    return {"elements": reader.elements, "selected_tab": expected_tab, "queue_rows": queue_rows}


def read_picker(image, ocr, expected_index):
    picker = original_city.picker
    reader = controls.Painter(image, ocr)
    cards, focused = [], []
    title_colors = picker.TITLE_COLORS | {(218, 134, 119)}

    for row in range(3):
        for column in range(5):
            x, y = 63 + 135 * column, 4 + 108 * row
            index = row * 5 + column
            region = (x, y, x + 134, y + 107)
            bounds = controls.paint.bounds(image, region, picker.CARD_EDGE)
            headline = (x + 2, y + 5, x + 133, y + 20)
            shades = Counter(pixel for pixel in image.crop(headline).getdata() if pixel in title_colors)
            title_bounds = None
            title = None
            if shades:
                color, _ = shades.most_common(1)[0]
                title_bounds = controls.paint.bounds(image, headline, {color})
                label = controls.paint.text(image, headline, color, ocr)
                title = PROJECTS[index]
                if label != title and (title, label) != ("COLONY POD", "COLONY POX"):
                    raise controls.vision.VisionError(f"Original production card {index} reads {label!r}")
            selected = image.getpixel((x + 2, y + 1)) == picker.FOCUS_COLOR
            card = {"index": index, "label": title, "bounds": bounds, "selected": selected, "title_bounds": title_bounds}
            if selected:
                focused.append(index)
                card["focus_outline"] = controls.paint.bounds(image, region, {picker.FOCUS_COLOR})
            if title_bounds:
                card["image_bounds"] = controls.spatial.measure_bounds(
                    image, (x + 8, y + 23, x + 126, y + 81), lambda pixel: pixel not in picker.CARD_BACKGROUND)
                card["detail_bounds"] = [controls.paint.bounds(image, (x + 2, top, x + 132, bottom),
                                                                {picker.DETAIL_COLOR})
                                         for top, bottom in ((y + 81, y + 94), (y + 94, y + 105))]
            cards.append(card)
    if focused != [expected_index] or [card["index"] for card in cards if card["title_bounds"]] != list(range(7)):
        raise controls.vision.VisionError(f"Original production focus or option count changed at {focused}")
    for name, label, plate, glyph in (
        ("help", "HELP", (192, 326, 295, 351), (211, 333, 274, 349)),
        ("workshop", "WORKSHOP", (295, 326, 398, 351), (300, 334, 396, 349)),
        ("confirm", "OK", (398, 326, 501, 351), (426, 332, 475, 349)),
        ("cancel", "CANCEL", (501, 326, 606, 351), (520, 333, 586, 349)),
    ):
        control(reader, name, label, plate, glyph)
    return {"elements": reader.elements, "cards": cards, "selected_index": expected_index}


def capture(args, folder, spec):
    source_folder, target_folder = folder / "source", folder / "city"
    source_folder.mkdir()
    target_folder.mkdir()
    ocr = controls.vision.MenuVision()
    try:
        source, source_trace, source_count, source_metadata = source_save.source_capture(args, ocr, source_folder, spec)
        driver = viewport.classic_800(args.assets, args.wine, target_folder)
        try:
            filename = original_map.FILE
            copy = driver.executable.parent / "saves" / filename
            if copy.exists():
                raise ProtocolError("Unexpected existing original Classic city target save")
            copy.parent.mkdir(exist_ok=True)
            shutil.copyfile(source, copy)
            viewport.start(driver)
            centers = viewport.classic.MAIN_CENTERS
            viewport.settled(driver, ocr, target_folder / "title.png", centers, "START GAME", 0)
            for _ in range(3):
                driver.key("ArrowDown")
                time.sleep(.15)
            viewport.settled(driver, ocr, target_folder / "load-focused.png", centers, "START GAME", 3)
            driver.key("Enter")
            settling.settle(driver, ocr, target_folder / "load-selected.png",
                            lambda image: original_map.read_selector(image, ocr))
            trace = []
            original_world = canonical(source_trace[-1]["world"])
            for step in spec["steps"]:
                identity, view = step["id"], step["view"]
                saved.press(driver, [step["action"]], filename)

                def read(image):
                    if view == "city":
                        return read_city(image, ocr, step["tab"])
                    if view == "picker":
                        return read_picker(image, ocr, step["selected_index"])
                    if identity == "city-closed":
                        return settling.read_map(image, ocr, 2169)
                    return original_map.read_hud(image, ocr, False, False)

                locations = settling.settle(driver, ocr, target_folder / f"{identity}.png", read)
                world = saved.scenario.state(driver)
                if canonical(world) != original_world:
                    raise ProtocolError(f"Original Classic city inspection changed the native world at {identity}")
                trace.append({"id": identity, "locations": locations, "world": world})
            if copy.read_bytes() != source.read_bytes():
                raise ProtocolError("Original Classic city inspection changed its private load copy")
            meta = dict(driver.metadata, ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
            return meta, {"space": controls.spatial.VIEWPORT_SPACE, "size": list(viewport.SIZE),
                          "source": {"case": spec["source_case"], "sha256": source_metadata["executable_sha256"],
                                     "launch_checkpoints": source_count, "save_checkpoints": len(source_trace)},
                          "trace": trace}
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
        raise ProtocolError("Expected the declared Classic 800px city case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-city-800-", dir=args.artifacts))
    metadata, result = capture(args, folder, case["input"])
    modules = (original_city, original_map, source_save, viewport, settling, saved, controls)
    inputs = (Path(__file__), CASES, *(Path(module.__file__) for module in modules))
    digest = sha256(b"".join(source.read_bytes() for source in inputs)).hexdigest()
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=digest),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
