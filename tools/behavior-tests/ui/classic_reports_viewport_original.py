#!/usr/bin/env python3
"""Trace original Classic Headquarters and two reports at 800×600."""

import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_conquer_save_resume_original as saved
from ui import classic_hq_reports_original as reports
from ui import classic_map_viewport_original as original_map
from ui import classic_menu_viewport_original as viewport
from ui import classic_to_crossfire_load_original as source_save
from ui import classic_workshop_locations_original as controls
from ui import classic_workshop_viewport_original as settling


CASES = Path(__file__).with_name("cases") / "classic-reports-viewport.json"
HEADERS = ("GAME", "HQ", "NETWORK", "MAP", "ACTION", "TERRAFORM", "SCENARIO", "EDIT MAP", "HELP")
HQ_SEPARATORS = {2, 4, 8, 13}
REPORT_NAMES = ("Laboratory", "Energy Banks", None, None, None, None, None)


def read_menu(image, headquarters):
    menu = reports.menu
    headers = []
    for index, label in enumerate(HEADERS):
        top = 181 + index * 18
        area = (4, top, 134, top + 18)
        active = headquarters and index == 1
        ink = menu.HEADER_INK["active" if active else "normal"]
        headers.append({"label": label, "active": active, "selected": active,
                        "bounds": reports.bounds(image, area, menu.HEADER_BACKGROUND),
                        "glyph_bounds": reports.bounds(image, (7, top + 3, 92, top + 16), {ink})})
    result = {"menu_bounds": reports.bounds(image, (0, 174, 138, 352), menu.HEADER_BACKGROUND),
              "headers": headers}
    if headquarters:
        rows = []
        for index in range(18):
            y = 210 + 14 * index
            area = (140, y, 424, y + 14)
            row = {"index": index, "bounds": reports.bounds(image, area, menu.CHILD_BACKGROUND)}
            if index not in HQ_SEPARATORS:
                if index in (5, 6, 7):
                    row["label"] = {5: "Datalinks", 6: "Laboratories Status", 7: "Energy Banks"}[index]
                row["glyph_bounds"] = reports.bounds(image, (149, y + 2, 350, y + 13), {(176, 212, 235)})
                right = (350, y + 2, 424, y + 13)
                if (176, 212, 235) in set(image.crop(right).getdata()):
                    row["right_glyph_bounds"] = reports.bounds(image, right, {(176, 212, 235)})
            rows.append(row)
        result["child"] = {"parent_index": 1, "rows": rows,
                           "frame": reports.bounds(image, (139, 208, 426, 464), menu.CHILD_BACKGROUND)}
    return result


def icons(image, expected):
    items = []
    for index, label in enumerate(REPORT_NAMES):
        x = 259 + 39 * index
        box = (x, 542, x + 34, 588)
        selected = (120, 164, 212) in set(image.crop(box).getdata())
        if selected != (index == expected):
            raise controls.vision.VisionError(f"Original report icon selection differs at position {index}")
        items.append({"index": index, "label": label, "bounds": reports.bounds(image, box, reports.REPORT_ICONS),
                      "selected": selected})
    return items


def label(reader, identity, expected, box, color, parent=None):
    reader.glyph(identity, expected, box, color, parent, verify=True)


def footer(reader, identity, label, face, glyph):
    reader.add(identity, "button", label, face, controls.spatial.CONTROL_FILL, "painted-control")
    reader.glyph(f"{identity}-label", label, glyph, reports.BLACK, identity, verify=True)


def read_budget(image, ocr):
    reader = controls.Painter(image, ocr)
    for key, name, region in (
        ("budget-upper", "Budget pane", (54, 17, 744, 182)),
        ("expenditures", "Expenditures pane", (4, 397, 245, 594)),
        ("allocation", "Energy allocation pane", (255, 402, 544, 563)),
        ("maintenance", "Maintenance pane", (552, 397, 798, 593)),
    ):
        reader.panel(key, name, region)
    label(reader, "heading", "SPARTAN FEDERATION BUDGET", (66, 19, 737, 40), reports.BLUE, "budget-upper")
    label(reader, "budget-reserves", "ENERGY RESERVES:", (84, 69, 216, 86), reports.BRIGHT, "budget-upper")
    label(reader, "budget-reserve-digits", "91", (361, 69, 396, 86), reports.BRIGHT, "budget-upper")
    for key, name, region in (
        ("income", "Total income", (82, 98, 210, 115)),
        ("maintenance-row", "Total maintenance", (82, 114, 225, 130)),
        ("loan", "Total loan", (82, 128, 188, 145)),
        ("net-income", "Net income", (82, 154, 188, 175)),
    ):
        reader.glyph(key, name, region, reports.BRIGHT, "budget-upper")
    label(reader, "allocation-label", "ENERGY ALLOCATION", (362, 414, 513, 434), reports.BLUE, "allocation")
    footer(reader, "close", "CLOSE", (410, 340, 637, 366), (489, 343, 556, 362))
    return {"elements": reader.elements, "report_icons": icons(image, 1), "reserves": 91}


def read_lab(image, ocr, selected_tab):
    reader = controls.Painter(image, ocr)
    for key, name, region in (
        ("laboratory-header", "Laboratory header", (73, 13, 724, 84)),
        ("card", "Biogenetics card", (299, 118, 501, 288)),
        ("technology-link-1", "First visible technology link", (522, 156, 723, 210)),
        ("technology-link-2", "Second visible technology link", (522, 212, 723, 265)),
        ("list", "Laboratory list pane", (4, 396, 245, 594)),
        ("lower", "Spartan Laboratory pane", (254, 397, 545, 560)),
        ("progress", "Technology progress pane", (552, 396, 798, 594)),
    ):
        reader.panel(key, name, region)
    label(reader, "lab-heading", "LABORATORY SUMMARY", (316, 22, 502, 43), reports.BLUE, "laboratory-header")
    reader.glyph("breakthrough-forecast", "Breakthrough forecast", (83, 41, 582, 61), reports.GREEN,
                 "laboratory-header")
    label(reader, "graph-title", "BIOGENETICS", (336, 123, 460, 148), reports.WHITE, "card")
    for identity, name, face, glyph in (
        ("datalinks", "DATALINKS", (160, 340, 408, 366), (226, 343, 323, 362)),
        ("close", "CLOSE", (410, 340, 637, 366), (489, 343, 556, 362)),
    ):
        footer(reader, identity, name, face, glyph)
    tabs = {}
    for key, x in (("technology", 10), ("bases", 126)):
        face = (x, 404, x + 113, 428)
        selected = image.getpixel((x + 8, 409)) in {(120, 164, 212), (104, 140, 196)}
        tabs[key] = {
            "label": key.upper(), "selected": selected,
            "bounds": reports.bounds(image, face, controls.spatial.CONTROL_FILL),
            "glyph_bounds": reports.bounds(image, (x + 9, 410, x + 111, 426), {reports.BLACK}),
        }
    if [key for key, row in tabs.items() if row["selected"]] != [selected_tab]:
        raise controls.vision.VisionError(f"Original Laboratory {selected_tab} tab has not settled")

    labels = (("DOCTRINE: MOBILITY", "BIOGENETICS", "INFORMATION NETWORKS", "INDUSTRIAL BASE",
               "APPLIED PHYSICS", "NONLINEAR MATHEMATICS") if selected_tab == "technology"
              else ("SPARTA COMMAND", "IRONHOLM", "BUNKER 118"))
    rows = []
    for index, name in enumerate(labels):
        y = 438 + 17 * index
        shade = reports.BRIGHT if selected_tab == "technology" and index == 1 else reports.GREEN
        label(reader, f"{selected_tab}-name-{index}", name, (10, y, 176, y + 15), shade, "list")
        value_area = (176, y, 238, y + 15)
        if shade in set(image.crop(value_area).getdata()):
            rows.append({"label": name, "glyph_bounds": reports.bounds(image, value_area, {shade})})
    return {"elements": reader.elements, "report_icons": icons(image, 0), "tabs": tabs, "rows": rows,
            "selected_tab": selected_tab}


def capture(args, folder, spec):
    origin, target = folder / "source", folder / "reports"
    origin.mkdir()
    target.mkdir()
    ocr = controls.vision.MenuVision()
    try:
        source, source_trace, source_count, source_meta = source_save.source_capture(args, ocr, origin, spec)
        driver = viewport.classic_800(args.assets, args.wine, target)
        try:
            filename = original_map.FILE
            copy = driver.executable.parent / "saves" / filename
            if copy.exists():
                raise ProtocolError("Unexpected existing Classic target Save")
            copy.parent.mkdir(exist_ok=True)
            shutil.copyfile(source, copy)
            viewport.start(driver)
            centers = viewport.classic.MAIN_CENTERS
            viewport.settled(driver, ocr, target / "title.png", centers, "START GAME", 0)
            for _ in range(3):
                driver.key("ArrowDown")
                time.sleep(.15)
            viewport.settled(driver, ocr, target / "load-focused.png", centers, "START GAME", 3)
            driver.key("Enter")
            settling.settle(driver, ocr, target / "load-selected.png",
                            lambda image: original_map.read_selector(image, ocr))

            trace = []
            original_world = canonical(source_trace[-1]["world"])
            for step in spec["steps"]:
                identity, view = step["id"], step["view"]
                saved.press(driver, [step["action"]], filename)

                def read(image):
                    if view in ("menu", "hq"):
                        return read_menu(image, view == "hq")
                    if view == "budget":
                        return read_budget(image, ocr)
                    if view == "lab":
                        return read_lab(image, ocr, step["tab"])
                    if identity == "map-loaded":
                        return original_map.read_hud(image, ocr, False, False)
                    return settling.read_map(image, ocr, 2169)

                locations = settling.settle(driver, ocr, target / f"{identity}.png", read)
                world = saved.scenario.state(driver)
                if canonical(world) != original_world:
                    raise ProtocolError(f"Original Classic reports changed recorded actors at {identity}")
                trace.append({"id": identity, "locations": locations, "world": world})
            if copy.read_bytes() != source.read_bytes():
                raise ProtocolError("Classic HQ route changed its private source save copy")
            meta = dict(driver.metadata, ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
            return meta, {"space": controls.spatial.VIEWPORT_SPACE, "size": list(viewport.SIZE),
                          "source": {"case": spec["source_case"], "sha256": source_meta["executable_sha256"],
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
        raise ProtocolError("Expected the Classic 800px Headquarters case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-reports-800-", dir=args.artifacts))
    metadata, result = capture(args, folder, case["input"])
    modules = (reports, controls, original_map, source_save, viewport, settling, saved)
    inputs = (Path(__file__), CASES, *(Path(module.__file__) for module in modules))
    digest = sha256(b"".join(path.read_bytes() for path in inputs)).hexdigest()
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=digest),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
