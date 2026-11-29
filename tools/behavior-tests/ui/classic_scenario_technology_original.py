#!/usr/bin/env python3
"""Measure classic Scenario Editor technology changes and original Workshop readbacks."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import classic_movie_selector_original as movie
from ui import classic_scenario_diplomacy_original as diplomacy
from ui import classic_scenario_editor_original as editor
from ui import classic_workshop_laser_original as laser
from ui import classic_workshop_locations_original as workshop
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-technology.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
TECHNOLOGIES = (
    "ADV. ECOLOGICAL ENGINEERING", "ADVANCED MILITARY ALGORITHMS", "ADVANCED SPACEFLIGHT",
    "ADVANCED SUBATOMIC THEORY", "APPLIED GRAVITONICS", "APPLIED PHYSICS", "APPLIED RELATIVITY",
    "BIO-ENGINEERING", "BIOGENETICS", "BIOMACHINERY", "CENTAURI ECOLOGY", "CENTAURI EMPATHY",
    "CENTAURI GENETICS", "CENTAURI MEDITATION", "CENTAURI PSI", "CONTROLLED SINGULARITY", "CYBERETHICS",
    "DIGITAL SENTIENCE", "DOCTRINE: AIR POWER", "DOCTRINE: FLEXIBILITY", "DOCTRINE: INITIATIVE",
    "DOCTRINE: LOYALTY", "DOCTRINE: MOBILITY",
)
PHYSICS = "APPLIED PHYSICS"
ECOLOGY = "CENTAURI ECOLOGY"
SCROLL = {(53, 61, 115), (17, 50, 79)}
BLACK = (0, 0, 0)
ROOT_MENU_BORDER = (14, 34, 67)
REPORT_BLUE = (104, 140, 196)
SALMON = (218, 134, 119)


def fingerprint():
    digest = hashlib.sha256(diplomacy.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX, Path(laser.__file__), Path(workshop.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def technology_rows(image, ocr, step):
    rows = []
    faction = step.get("faction", "GAIANS")
    skip = step.get("skip", 0)
    for index, name in enumerate(TECHNOLOGIES[skip:skip + 12]):
        top = 269 + index * 19
        selected = image.getpixel((740, top + 7)) in editor.SELECTED
        if selected != (name == step.get("focus")):
            raise vision.VisionError(f"Classic technology row selection differs for {name}")
        status = {
            PHYSICS: "DISCOVERED" if step.get("physics") else "AVAILABLE",
            "BIOGENETICS": "AVAILABLE", "DOCTRINE: MOBILITY": "AVAILABLE",
            ECOLOGY: "DISCOVERED" if faction == "GAIANS" else "AVAILABLE",
        }.get(name, "DISTANT")
        ink = {BLACK}
        rows.append({
            "name": hq.text(image, ocr, (130, top + 2, 760, top + 16), ink, name,
                            scales=(4, 6, 7) if name == "BIO-ENGINEERING" else (3, 4, 5)),
            "status": hq.text(image, ocr, (764, top + 2, 873, top + 16), ink, status),
            "bounds": hq.bounds(image, (124, top, 876, top + 18),
                                editor.SELECTED if selected else editor.NORMAL),
            "selected": selected,
        })
    return rows


def inventory(image, ocr, step):
    actor = step.get("faction", "GAIANS")
    return {
        "frame": hq.bounds(image, (114, 230, 910, 540), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (389, 236, 634, 260), f"EDIT TECHNOLOGIES ({actor})"),
        "title_frame": hq.bounds(image, (116, 233, 908, 263), {editor.OUTLINE}),
        "list_frame": hq.bounds(image, (121, 265, 899, 500), {editor.OUTLINE}),
        "rows": technology_rows(image, ocr, step),
        "scrollbar": {
            "up": hq.bounds(image, (876, 272, 895, 288), SCROLL),
            "track": hq.bounds(image, (876, 290, 895, 476), SCROLL | {BLACK}),
            "thumb": hq.bounds(image, (876, 290, 895, 476), SCROLL),
            "down": hq.bounds(image, (876, 477, 895, 493), SCROLL),
        },
        "buttons": {
            "player": editor.button(image, ocr, (126, 508, 381, 532), (225, 513, 284, 530), "PLAYER"),
            "toggle": editor.button(image, ocr, (385, 508, 639, 532), (477, 513, 542, 530), "TOGGLE"),
            "done": editor.button(image, ocr, (643, 508, 898, 532), (742, 513, 806, 530), "DONE"),
        },
    }


def breakthrough(image, ocr):
    def glyph(label, bounds, color=REPORT_BLUE, alternate=None):
        return hq.text(image, ocr, bounds, {color}, label, alternate=alternate)

    panels = {}
    for identity, name, area in (
        ("facilities", "BASE FACILITIES", (251, 345, 511, 445)),
        ("technologies", "TECHNOLOGIES", (512, 345, 773, 445)),
        ("unit_advances", "UNIT ADVANCES", (251, 446, 511, 547)),
        ("miscellaneous", "MISCELLANEOUS", (512, 446, 773, 547)),
    ):
        left, top, right, bottom = area
        panels[identity] = {
            "frame": hq.bounds(image, area, {(35, 59, 34)}),
            "title": glyph(name, (left + 1, top + 1, right - 1, top + 19)),
        }
    panels["technologies"]["entries"] = [
        glyph(label, (515, top, 683, top + 17))
        for label, top in (("NONLINEAR MATHEMATICS", 370), ("HIGH ENERGY CHEMISTRY", 387),
                           ("OPTICAL COMPUTERS", 404))
    ]
    panels["unit_advances"]["entries"] = [glyph("LASER (2)", (255, 471, 321, 490), alternate="LASER (2}")]
    for identity in ("facilities", "miscellaneous"):
        left, top, right, bottom = panels[identity]["frame"]
        if REPORT_BLUE in {color for _, color in image.crop((left + 2, top + 24, right - 2, bottom - 2)).getcolors()}:
            raise vision.VisionError(f"Classic Applied Physics report shows unexpected {identity} entries")
        panels[identity]["entries"] = []
    return {
        "frame": hq.bounds(image, (243, 89, 782, 679), {editor.OUTLINE}),
        "header": glyph("OUR RESEARCHERS HAVE MADE A BREAKTHROUGH!", (280, 96, 744, 122)),
        "header_frame": hq.bounds(image, (247, 92, 777, 125), {editor.OUTLINE}),
        "name": glyph(PHYSICS, (382, 130, 643, 177), SALMON),
        "illustration": hq.bounds(image, (455, 176, 569, 335), {SALMON}),
        "panels": panels,
        "quote_frame": hq.bounds(image, (250, 547, 774, 641), {(35, 59, 34)}),
        "quote_glyph_bounds": hq.bounds(image, (253, 550, 705, 638), {editor.EDITOR_GREEN}),
        "quote_controls": {
            "quotation_mark": hq.bounds(image, (708, 601, 739, 638), {(164, 176, 232), (116, 116, 200)}),
            "page": hq.bounds(image, (741, 601, 773, 638), {(53, 61, 115), (116, 116, 200)}),
        },
        "ok": editor.button(image, ocr, (250, 646, 774, 672), (493, 652, 531, 667), "OK"),
    }


def weapon_picker(image, ocr, physics):
    p = workshop.Painter(image, ocr)
    p.panel("body", "Weapon picker", laser.body_region(image, picker=True))
    available = {
        (0, 0): ("HAND WEAPONS", "WEAPON", "1"),
        (2, 4): ("COLONY MODULE", "EQUIPMENT", "10"),
        (3, 0): ("TERRAFORMING UNIT", "EQUIPMENT", "6"),
    }
    if physics:
        available[(0, 1)] = ("LASER", "WEAPON", "2")
    for row in range(4):
        for col in range(5):
            x, y = 242 + 108 * col, 172 + 94 * row
            identity = f"weapon-{row}-{col}"
            option = available.get((row, col))
            name_region = (x + 4, y + 2, x + 102, y + 24)
            has_label = any(pixel == workshop.LIGHT for pixel in image.crop(name_region).getdata())
            focus = image.getpixel((x + 1, y + 5)) == spatial.FRAME_GREEN
            if has_label != bool(option) or focus != ((row, col) == (0, int(physics))):
                raise vision.VisionError(f"Original classic Workshop availability or focus differs at {identity}")
            p.add(identity, "option", option[0] if option else None, (x, y, x + 107, y + 92),
                  workshop.FRAME, "painted-frame", "body", highlighted=focus)
            if option:
                p.glyph(f"{identity}-name", option[0], name_region, workshop.LIGHT, identity,
                        verify=(row, col) == (0, 1))
                p.glyph(f"{identity}-type", option[1], (x + 2, y + 74, x + 75, y + 92),
                        workshop.TEXT, identity, verify=(row, col) == (0, 1))
                p.glyph(f"{identity}-value", option[2], (x + 75, y + 74, x + 104, y + 92),
                        workshop.TEXT, identity, verify=(row, col) == (0, 1))
    return p.elements


def workshop_draft(image, ocr, physics, tour):
    p = workshop.Painter(image, ocr)
    p.panel("body", "Design Workshop controls", laser.body_region(image))
    name, weapon, cost, stats = ("LASER SQUAD", "LASER", "20", "2-1-1") if physics else (
        "SCOUT INFANTRY", "HAND WEAPONS", "10", "1-1-1",
    )
    p.glyph("draft-name", name, (425, 200, 599, 226), workshop.TEXT, "body", verify=True)
    p.glyph("draft-cost", "COST: " + cost, (474, 225, 551, 243), workshop.TEXT, "body", verify=True)
    p.glyph("draft-weapon", weapon, (247, 325, 344, 345), workshop.LIGHT, "body", verify=physics)
    p.glyph("draft-stats", stats, (480, 420, 539, 444), workshop.TEXT, "body", verify=True)
    p.button("cancel", "Cancel", (675, 513, 784, 536), "body")
    if tour:
        workshop.draw_tour(p)
    return p.elements


def read_view(image, ocr, menu_ocr, step):
    view = step["view"]
    if view == "weapon":
        return {"paint": {"elements": weapon_picker(image, ocr, step.get("physics", False))}}
    if view in ("draft", "tour"):
        return {"paint": {"elements": workshop_draft(image, ocr, step.get("physics", False), view == "tour")}}
    if view == "inventory":
        paint = {"inventory": inventory(image, ocr, step)}
    elif view == "chooser":
        paint = {"chooser": diplomacy.actor_chooser(image, ocr, step["focus"])}
    elif view == "breakthrough":
        paint = {"breakthrough": breakthrough(image, ocr)}
    elif view == "map":
        if all(image.getpixel((4, y)) == ROOT_MENU_BORDER for y in range(349, 511)):
            raise vision.VisionError("Classic technology editor did not restore the map")
        paint = {}
        if step.get("active"):
            paint["editor"] = editor.editor_hud(image, ocr, 0, "ROUND")
    else:
        observe = {key: step[key] for key in ("view", "active", "choice") if key in step}
        if step.get("active") and view == "root":
            observe.update(brush=0, topology="ROUND")
        paint = editor.read_frame(image, ocr, menu_ocr, observe)
        if view == "scenario":
            item, = (row for row in paint["menu"]["child"]["rows"] if row.get("label") == "EDIT TECHNOLOGY...")
            if step.get("active"):
                item["shortcut"] = editor.label(image, ocr, item["right_glyph_bounds"], "CTRL+F2", (176, 212, 235))
    paint["map"], private = movie.map_status(image, ocr, tile_visible=view not in ("scenario", "breakthrough"))
    return {"paint": paint, "private": private}


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(expected_prefix):
        raise ProtocolError("Classic technology edit differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        _, initial_map = movie.map_status(file.convert("RGB"), ocr)
    trace, private = [], {}
    for step in config["steps"]:
        for action in step["actions"]:
            workshop.action(driver, action)
            time.sleep(.35)
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: read_view(image, ocr, menu_ocr, step))
        if "private" in point:
            private[step["id"]] = point.pop("private")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-map-readbacks.json").write_text(json.dumps({"opening": initial_map, **private}, indent=2) + "\n")
    if any(value != initial_map[name] for state in private.values() for name, value in state.items()):
        raise ProtocolError("Classic technology edit changed observed treasury or tile labels")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
            "preserved": {"treasury": True, "tile_labels": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic technology edit case")
    case, = request["cases"]
    config = case["input"]
    expected_prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[config["landing_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-tech-edit-", dir=args.artifacts))
    print(f"Private original technology editor frames: {folder}", file=sys.stderr, flush=True)
    ocr, menu_ocr = vision.MenuVision(), menus.glyphs.IngameMenuVision()
    try:
        driver = landing.classic.ClassicDriver(args.assets, args.wine, folder)
        try:
            result = capture(driver, ocr, menu_ocr, folder, config, expected_prefix)
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
        menu_ocr.close()
    if fingerprint() != initial:
        raise ProtocolError("Classic technology edit recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
