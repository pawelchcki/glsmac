#!/usr/bin/env python3
"""Measure original compact report tabs and contextual Datalinks navigation."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import base_operations_locations_original as base_layout
from state_trace import original
from ui import classic_base_operations_original as classic
from ui import crossfire_report_icons_original as reports
from ui import original_audio_monitor as sink
from ui import spatial
from ui.vision import VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-report-navigation.json"
ICONS = UI / "observations/smacx-gog-2.0-crossfire-report-icons.json"
CONTRACT = "ui.crossfire_report_navigation.v1"
setup, small = reports.setup, reports.small
BLUE, GREEN, BRIGHT, GOLD = reports.BLUE, reports.GREEN, reports.BRIGHT, reports.GOLD
PALE = {(173, 196, 192)}
DETAILS = {(104, 140, 196), (120, 164, 212)}
BASE_NAME = "GAIA'S LANDING"


def fingerprint():
    digest = sha256(reports.fingerprint().encode())
    for source in (Path(__file__), CASES, ICONS, Path(classic.__file__), Path(base_layout.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def laboratory(image, vision, tab):
    painter = reports.ReportPaint(image, vision)
    icons = reports.report_chrome(painter, 0)
    painter.panel("technology-card", "Biogenetics card", (301, 120, 500, 285), "upper-pane")
    painter.text("technology-title", (337, 126, 464, 148), BLUE, "technology-card", "BIOGENETICS")
    painter.text("technology-level", (343, 147, 457, 169), PALE, "technology-card", "DISCOVER 1")
    painter.mark("technology-emblem", "graphic", "Biogenetics emblem", (372, 170, 435, 225), PALE,
                 "technology-card")
    painter.lines("technology-description", (305, 224, 494, 278), DETAILS, "technology-card")
    painter.button("secrets-of-the-human-brain", "SECRETS OF THE HUMAN BRAIN", (522, 158, 721, 207), "upper-pane",
                   glyph_lines=(("SECRETS OF THE HUMAN", (528, 166, 715, 184)),
                                ("BRAIN", (582, 183, 667, 202))))
    painter.button("gene-splicing", "GENE SPLICING", (523, 215, 722, 264), "upper-pane")
    painter.button("technology", "TECHNOLOGY", (11, 405, 124, 431), "left-pane", tab == "technology")
    painter.button("bases", "BASES", (124, 405, 237, 431), "left-pane", tab == "bases")
    if tab == "technology":
        painter.text("owned-technology", (13, 436, 134, 457), GREEN, "left-pane", "CENTAURI ECOLOGY",
                     "CENTAURI ECOLOOY", scales=(4, 5, 6))
        painter.text("technology-rating", (202, 436, 238, 456), GREEN, "left-pane", "E 1", "EL")
    else:
        painter.text("laboratory-base", (12, 436, 139, 457), GREEN, "left-pane", BASE_NAME)
        painter.text("base-lab-output", (169, 436, 238, 457), GREEN, "left-pane", "+1 (1)/YEAR", "+1 (LIVEAR")
    painter.text("progress-title", (605, 405, 742, 426), BLUE, "right-pane", "TECH PROGRESS", "TEGH PROGRESS")
    for name, top, color in (("explore", 448, GREEN), ("discover", 490, PALE), ("build", 531, GOLD),
                             ("conquer", 573, {(218, 134, 119)})):
        painter.text(f"{name}-progress", (563, top, 672, top + 17), color, "right-pane")
    painter.lines("breakthrough-forecast", (82, 41, 707, 60), BLUE | GREEN, "upper-pane")
    painter.lines("laboratory-counters", (296, 435, 506, 466), GREEN, "summary-pane")
    return {"report": reports.REPORTS[0], "selected_index": 0, "tab": tab, "card": "BIOGENETICS",
            "report_icons": icons, "elements": painter.elements}


def operations(image, vision, tab, lower, stock):
    if (tab, lower) == ("production", "governor"):
        result = reports.read_report(image, vision, 2, 11, stock)
        return {**result, "tab": tab, "lower_tab": lower}
    painter = reports.ReportPaint(image, vision)
    icons = reports.report_chrome(painter, 2)
    for index, name in enumerate(("production", "citizens", "garrison")):
        left = 80 + index * 213
        painter.button(name, name.upper(), (left, 41, left + 213, 66), "upper-pane", tab == name)
    painter.panel("gaia-row", "Gaia's Landing", (79, 67, 721, 115), "upper-pane")
    painter.text("base-name", (125, 73, 239, 93), BLUE, "gaia-row", BASE_NAME)
    background = base_layout.ROW_BACKGROUND | reports.FRAME | {base_layout.ROW_EDGE}
    for name, label, region in (
        ("base-icon", "Gaia's Landing base", (82, 73, 118, 109)),
        ("citizen-portrait" if tab == "citizens" else "garrison-scout",
         "Citizen portrait" if tab == "citizens" else "Scout Patrol",
         (681, 72, 718, 110) if tab == "citizens" else (681, 72, 716, 106)),
    ):
        colors = set(image.crop(region).getdata()) - background
        painter.mark(name, "graphic", label, region, colors, "gaia-row")
    if GOLD & set(image.crop((374, 82, 441, 101)).getdata()):
        raise VisionError("original Base Operations still shows the production label")
    for index, name in enumerate(("governor", "best-bases")):
        left = 11 + index * 113
        painter.button(name, name.replace("-", " ").upper(), (left, 405, left + 113, 431),
                       "left-pane", lower == name)
    if lower == "governor":
        for index, label in enumerate(classic.GOVERNOR_BUTTONS):
            top = 431 + 22 * index
            painter.button(f"governor-{index}", label, (11, top, 238, top + 22), "left-pane")
    else:
        for index, label in enumerate(classic.BEST_BASES):
            top = 436 + 17 * index
            painter.text(f"rank-{index}", (12, top, 143, top + 16), GREEN, "left-pane", label)
            painter.text(f"rank-base-{index}", (144, top, 239, top + 16), GREEN, "left-pane", BASE_NAME)
    painter.text("base-locator", (604, 405, 748, 426), BLUE, "right-pane", "BASE LOCATOR")
    painter.mark("locator-frame", "graphic", "Base Locator outline", (605, 508, 737, 551), reports.WHITE, "right-pane")
    return {"report": reports.REPORTS[2], "selected_index": 2, "tab": tab, "lower_tab": lower,
            "report_icons": icons, "elements": painter.elements}


def library(image, vision, native):
    paint = setup.paint
    bounds = paint.paint(image, (19, 0, 234, 329), paint.OUTLINE)
    title = setup.text(image, vision, (28, 7, 204, 29), paint.BLUE_TITLE, "TECH ADVANCES")
    rows = paint.color_bands(image, (31, 32, 207, 322), paint.BLUE_TITLE, gap=1)
    selection = paint.color_bands(image, (31, 32, 207, 322), paint.BUTTON, minimum_width=100)
    if len(rows) + len(selection) != native["list"]["visible_rows"] or len(selection) != 1:
        raise VisionError("original compact Datalinks library and native visible rows disagree")
    left, top, right, bottom = selection[0]
    # Contextual help can highlight a row without assigning it keyboard focus.
    colors = {(13, 23, 36), (0, 0, 0)}
    selected = setup.text(image, vision, (left + 1, top + 1, right - 1, bottom - 1), colors)
    controls = {}
    for part, area in (("up", (204, 33, 228, 53)), ("thumb", (204, 54, 228, 299)),
                       ("down", (204, 299, 228, 320))):
        controls[part] = {"bounds": paint.paint(image, area, paint.SCROLL_PAINT)}
    return {"bounds": bounds, "title": title, "unselected_glyph_lines": rows, "scroll": controls,
            "selected_row": {**selected, "highlight_bounds": selection[0], "selected": True}}


def read_gene_splicing(painter):
    painter.panel("card", "Gene Splicing card", (415, 115, 594, 258))
    painter.text("card-title", (438, 122, 572, 143), BLUE, "card", "GENE SPLICING")
    painter.text("technology-level", (463, 143, 559, 163), GOLD, "card", "BUILD 3")
    painter.mark("technology-emblem", "graphic", "Gene Splicing emblem", (478, 166, 532, 216), GOLD, "card")
    painter.lines("card-description", (420, 219, 589, 251), GREEN | GOLD, "card")
    for name, label, region, glyphs in (
        ("biogenetics", "BIOGENETICS", (243, 136, 400, 186), None),
        ("ethical-calculus", "ETHICAL CALCULUS", (243, 193, 400, 243), None),
        ("synthetic-fossil-fuels", "SYNTHETIC FOSSIL FUELS", (607, 108, 769, 156),
         (("SYNTHETIC FOSSIL", (613, 114, 760, 132)), ("FUELS", (643, 131, 727, 149)))),
        ("bio-engineering", "BIO-ENGINEERING", (607, 164, 769, 214), None),
        ("ecological-engineering", "ECOLOGICAL ENGINEERING", (607, 221, 769, 271),
         (("ECOLOGICAL", (625, 226, 752, 245)), ("ENGINEERING", (624, 244, 749, 262)))),
    ):
        painter.button(name, label, region, glyph_lines=glyphs)


def datalinks_diagram(image, vision, article):
    painter = reports.ReportPaint(image, vision)
    if article == "BIOGENETICS":
        painter.panel("card", "Biogenetics card", (415, 109, 593, 266))
        painter.text("card-title", (435, 115, 571, 137), BLUE, "card", article)
        painter.text("technology-level", (447, 137, 560, 158), PALE, "card", "DISCOVER 1")
        painter.mark("technology-emblem", "graphic", "Biogenetics emblem", (479, 161, 529, 211), PALE, "card")
        painter.lines("card-description", (422, 213, 589, 258), GREEN | GOLD, "card")
        painter.button("secrets-of-the-human-brain", "SECRETS OF THE HUMAN BRAIN", (605, 136, 768, 188),
                       glyph_lines=(("SECRETS OF THE", (613, 142, 759, 161)), ("HUMAN BRAIN", (613, 160, 759, 178))))
        painter.button("gene-splicing", "GENE SPLICING", (607, 192, 768, 242))
    else:
        read_gene_splicing(painter)
    return painter.elements


def datalinks(image, vision, native, article):
    paint = setup.paint
    title = setup.text(image, vision, (240, 7, 768, 31), paint.BLUE_TITLE, article)
    categories = setup.categories(image, vision)
    if [tab["label"] for tab in categories if tab["selected"]] != ["TECH ADVANCES"]:
        raise VisionError("original report Datalinks did not open Tech Advances")
    selected_library = library(image, vision, native)
    if selected_library["selected_row"]["label"] != article:
        raise VisionError("original contextual Datalinks selection and article heading disagree")
    footer = {"back": setup.button(image, vision, (150, 331, 400, 359)),
              "exit": setup.button(image, vision, (401, 331, 652, 359))}
    if [row["label"] for row in footer.values()] != ["BACK", "EXIT"]:
        raise VisionError("original contextual Datalinks footer differs")
    return {"library": selected_library, "category_controls": categories, "footer": footer,
            "article": {"title": title, "bounds": paint.paint(image, (233, 0, 781, 329), paint.OUTLINE),
                        "quote_lines": paint.color_bands(image, (261, 409, 541, 589), setup.CONTENT_TEXT, gap=1)},
            "elements": datalinks_diagram(image, vision, article)}


def perform(driver, step, previous):
    if "datalinks-control" not in step:
        return reports.click(driver, step, previous)
    action = step["datalinks-control"]
    location = previous["locations"]
    if action in location["footer"]:
        bounds = location["footer"][action]["bounds"]
    else:
        bounds, = [row["bounds"] for row in location["elements"] if row["id"] == action]
    left, top, right, bottom = bounds
    position = [(left + right) // 2, (top + bottom) // 2]
    driver.click(*position)
    return {"target": action, "position": position}


def read_view(driver, image, vision, step, stock):
    view = step["view"]
    native = setup.diagrams.native_panel(driver)
    if native["visible"] != (view == "datalinks") or native.get("list_updating"):
        raise VisionError("original compact contextual Datalinks has not settled")
    if view == "map":
        locations = reports.read_map(image, vision)
    elif view in ("menu", "hq"):
        locations = reports.read_menu(image, vision, view == "hq")
    elif view == "lab":
        locations = laboratory(image, vision, step["tab"])
    elif view == "base":
        locations = operations(image, vision, step["tab"], step["lower"], stock)
    else:
        if (native["category"], native["article"], native["history"], native["list"]["top"]) != (
            14, step["article-id"], step["history"], step["list-top"]
        ):
            raise VisionError("original contextual Datalinks article, history or scroll has not settled")
        locations = datalinks(image, vision, native, step["article"])
    return {"datalinks_native": native, "locations": locations}


def capture(args, case, folder):
    spec = case["input"]
    if spec["viewport"] != list(setup.SIZE):
        raise ProtocolError("original compact report navigation requires a physical 800×600 X display")
    reference, = read_json(ICONS)["observations"]
    prior = reference["output"]
    baseline = {point["id"]: point["locations"] for point in prior["trace"]}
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
        world = original.native(driver)
        reserves = reports.energy.read_savings(driver)
        if (world, reserves) != (prior["world"], prior["energy_reserves"]):
            raise ProtocolError("original compact report navigation differs from the accepted opening")
        base, = [row for row in world["bases"] if row["owner"] == 1]
        trace = []
        for step in spec["steps"]:
            action = perform(driver, step, trace[-1]) if trace else None
            identity = step["id"]
            point = setup.settle(driver, vision, folder / f"{identity}.png",
                                 lambda image: read_view(driver, image, vision, step, base["raw_minerals"]))
            if original.native(driver) != world or reports.energy.read_savings(driver) != reserves:
                raise ProtocolError(f"original compact report navigation changed a guarded native field at {identity}")
            locations = point["locations"]
            if identity in ("map", "menu", "headquarters", "map-return") and locations != baseline[identity]:
                raise ProtocolError(f"original compact Headquarters prefix or return changed at {identity}")
            if step.get("tab") == "production":
                expected = {**baseline["base-operations"], "tab": "production", "lower_tab": "governor"}
                if locations != expected:
                    raise ProtocolError("original compact Production return differs from the measured opening")
            trace.append({"id": identity, "action": action, **point})
        if small.device(driver) != display:
            raise ProtocolError("original display changed during compact report navigation")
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
        raise ProtocolError("expected the declared original compact report navigation case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-report-navigation-800-", dir=args.artifacts))
    print(f"Private original compact report navigation captures: {folder}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, folder)
    if initial != metadata["adapter_sha256"] or initial != fingerprint():
        raise ProtocolError("original compact report navigation recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px report navigation failed: {error}")
