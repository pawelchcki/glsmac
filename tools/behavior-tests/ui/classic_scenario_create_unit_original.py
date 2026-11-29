#!/usr/bin/env python3
"""Measure classic Scenario Editor Create Unit and the resulting original tile stack."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import classic_scenario_diplomacy_original as diplomacy
from ui import classic_scenario_editor_original as editor
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-create-unit.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
DESIGNS = (
    "COLONY POD", "FORMERS", "SCOUT PATROL", "TRANSPORT FOIL", "*SEA FORMERS", "SUPPLY CRAWLER", "PROBE TEAM",
    "ALIEN ARTIFACT", "MIND WORMS", "ISLE OF THE DEEP", "LOCUSTS OF CHIRON", "UNITY ROVER",
    "UNITY SCOUT CHOPPER", "UNITY FOIL", "SYNTHMETAL SENTINELS", "SCOUT ROVER",
)
FACTIONS = ("ALIENS", *diplomacy.ACTORS)
MORALE = ("VERY GREEN", "GREEN", "DISCIPLINED", "HARDENED", "VETERAN", "COMMANDO", "ELITE")
COLONY = "GAIA'S LANDING"
SCOUT = "SCOUT PATROL"
FORMERS = "FORMERS"
BLACK = (0, 0, 0)
SCROLL = {(53, 61, 115), (17, 50, 79)}
ROOT_MENU_BORDER = (14, 34, 67)
MAP_LABEL = (16, 228, 0)
STACK_HIGHLIGHT = (28, 80, 99)
STACK_STATS = {(235, 235, 235)}
ICON_BACKGROUND = {BLACK, (13, 23, 36), (12, 12, 16)}


def fingerprint():
    digest = hashlib.sha256(diplomacy.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def choice_rows(image, ocr, labels, left, right, first, pitch, height, focus):
    rows = []
    for index, label in enumerate(labels):
        y = first + index * pitch
        selected = image.getpixel((right - 13, y + 7)) in editor.SELECTED
        if selected != (label == focus):
            raise vision.VisionError(f"Classic Create Unit selection differs for {label}")
        face = editor.SELECTED if selected else editor.NORMAL
        glyph = hq.text(image, ocr, (left + 4, y + 2, right - 15, y + height), {BLACK}, label,
                        alternate="MORAANITES" if label == "MORGANITES" else None)
        rows.append({"label": label, "selected": selected,
                     "bounds": hq.bounds(image, (left, y, right, y + height + 2), face), "glyph": glyph})
    return rows


def design_chooser(image, ocr, step):
    first = step.get("skip", 0)
    labels = DESIGNS[first:first + 12]
    rows = choice_rows(image, ocr, labels, 169, 832, 269, 19, 16, step.get("focus"))
    for index in range(len(rows), 12):
        if image.getpixel((800, 276 + index * 19)) in editor.NORMAL | editor.SELECTED:
            raise vision.VisionError("Classic Create Unit design list has an extra visible row")
    buttons = {}
    for index, label in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL")):
        x = 170 + 137 * index
        buttons[label.lower()] = editor.button(image, ocr, (x, 508, x + 135, 532),
                                               (x + 22, 513, x + 111, 530), label)
    return {
        "frame": hq.bounds(image, (159, 230, 865, 540), {editor.OUTLINE}),
        "title_frame": hq.bounds(image, (162, 233, 863, 264), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (367, 238, 670, 258), "SELECT TYPE OF UNIT TO CREATE"),
        "list_frame": hq.bounds(image, (165, 265, 855, 500), {editor.OUTLINE}),
        "rows": rows,
        "buttons": buttons,
        "scrollbar": {
            "up": hq.bounds(image, (831, 272, 851, 289), SCROLL),
            "track": hq.bounds(image, (831, 290, 851, 476), SCROLL | {BLACK}),
            "thumb": hq.bounds(image, (831, 290, 851, 476), SCROLL),
            "down": hq.bounds(image, (831, 477, 851, 493), SCROLL),
        },
    }


def faction_chooser(image, ocr, focus):
    return {
        "frame": hq.bounds(image, (200, 254, 823, 515), {editor.OUTLINE}),
        "title_frame": hq.bounds(image, (204, 258, 818, 289), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (411, 262, 606, 281), "SELECT A FACTION"),
        "list_frame": hq.bounds(image, (207, 289, 814, 475), {editor.OUTLINE}),
        "rows": choice_rows(image, ocr, FACTIONS, 210, 810, 294, 22, 17, focus),
        "buttons": {
            "ok": editor.button(image, ocr, (211, 482, 510, 507), (342, 487, 379, 503), "OK"),
            "cancel": editor.button(image, ocr, (512, 482, 810, 507), (617, 487, 708, 503), "CANCEL"),
        },
    }


def morale_chooser(image, ocr):
    return {
        "frame": hq.bounds(image, (340, 275, 683, 494), {editor.OUTLINE}),
        "list_frame": hq.bounds(image, (347, 290, 674, 454), {editor.OUTLINE}),
        "rows": choice_rows(image, ocr, MORALE, 350, 670, 295, 22, 17, "DISCIPLINED"),
        "buttons": {"ok": editor.button(image, ocr, (350, 462, 671, 486), (492, 466, 527, 481), "OK")},
    }


def tile_view(image, ocr):
    box = (180, 677, 238, 695)
    coordinate = pixels.text(image, box, hud.GREEN_TEXT, ocr, compact=True)
    match = re.fullmatch(r"\(([0-9]+),([0-9]+)\)", coordinate)
    if not match:
        raise vision.VisionError("Classic Create Unit has no readable tile coordinates")
    x, y = map(int, match.groups())
    if not (0 <= x < 80 and 0 <= y < 80 and x % 2 == y % 2):
        raise vision.VisionError(f"Classic Create Unit has invalid opening tile coordinates {x}, {y}")
    return {"name": coordinate, "coordinates": [x, y], "bounds": hq.bounds(image, box, {hud.GREEN_TEXT}),
            "tile_labels_sha256": hashlib.sha256(image.crop((143, 620, 239, 696)).tobytes()).hexdigest()}


def map_anchor(image, ocr):
    base_bounds = hq.bounds(image, (307, 140, 767, 483), {MAP_LABEL})
    left, top, right, bottom = base_bounds
    base = landing.caption(image, ocr, pixels, (left - 3, top - 1, right + 3, top + 12),
                           COLONY, MAP_LABEL, compact=True)
    production = hq.text(image, ocr, (left - 3, top + 12, right + 3, bottom + 1),
                         {MAP_LABEL}, "(GOV. FORMERS)", alternate="(GOV: FORMERS)")
    marker = hq.bounds(image, (left - 12, top - 82, left + 6, top - 23), hud.FLAG)
    return {"caption": base, "production": production, "base_marker": marker}


def unit_selection(image, ocr, selected):
    if selected == FORMERS:
        lines = (("name", FORMERS, (28, 638, 124, 654)), ("stats", "(0-1-1)", (32, 652, 118, 668)),
                 ("home", COLONY, (11, 668, 125, 682)), ("moves", "MOVES:1", (10, 681, 121, 694)),
                 ("order", "NO ORDERS", (10, 696, 126, 710)))
    else:
        lines = (("name", SCOUT, (28, 638, 124, 654)), ("stats", "(1-1-1)", (32, 652, 118, 668)),
                 ("morale", "VERY GREEN (+)", (10, 667, 126, 683)),
                 ("home", "INDEPENDENT", (10, 681, 121, 694)),
                 ("moves", "MOVES:1", (10, 696, 126, 710)), ("order", "NO ORDERS", (10, 707, 131, 725)))
    return {
        "frame": hud.frame(image, (4, 568, 138, 763), hud.GREEN_OUTLINE),
        "flag": hq.bounds(image, (16, 579, 47, 612), hud.FLAG),
        "portrait": spatial.measure_bounds(image, (45, 575, 117, 633), lambda color: color not in ICON_BACKGROUND),
        **{name: landing.caption(image, ocr, pixels, box, expected, hud.GREEN_TEXT, compact=True)
           for name, expected, box in lines},
    }


def occupants(image, ocr, selected, created):
    occupants = [COLONY, FORMERS, SCOUT] if created else [COLONY, SCOUT]
    rows = []
    for index in range(9):
        x = 141 + 66 * index
        flag_box = (x + 1, 707, x + 34, 739)
        painted = any(pixel in hud.FLAG for pixel in image.crop(flag_box).getdata())
        if painted != (index < len(occupants)):
            raise vision.VisionError("Classic Create Unit tile stack occupant count differs")
        if not painted:
            continue
        label = occupants[index]
        focus = image.getpixel((x + 2, 729)) == STACK_HIGHLIGHT
        if focus != (label == selected):
            raise vision.VisionError(f"Classic Create Unit stack focus differs for {label}")
        row = {"name": label, "selected": focus, "flag": hq.bounds(image, flag_box, hud.FLAG),
               "frame": hq.bounds(image, (x + 1, 705, x + 68, 757), {hud.DARK_OUTLINE, STACK_HIGHLIGHT})}
        if focus:
            row["highlight"] = hq.bounds(image, (x + 1, 706, x + 67, 756), {STACK_HIGHLIGHT})
        if index:
            row["stats"] = hq.text(image, ocr, (x + 10, 741, x + 64, 756), STACK_STATS,
                                   "0-1-1" if label == FORMERS else "1-1-1")
        rows.append(row)
    return {"frame": hud.frame(image, (138, 701, 765, 762), hud.GREEN_OUTLINE), "occupants": rows}


def read_view(image, ocr, menu_ocr, step):
    view = step["view"]
    private = {}
    if view == "design":
        paint = {"design": design_chooser(image, ocr, step)}
    elif view == "faction":
        paint = {"faction": faction_chooser(image, ocr, step["focus"])}
    elif view == "morale":
        paint = {"morale": morale_chooser(image, ocr)}
    elif view in ("unit-map", "root-map"):
        menu_open = all(image.getpixel((4, y)) == ROOT_MENU_BORDER for y in range(349, 511))
        if menu_open != (view == "root-map"):
            raise vision.VisionError("Classic Create Unit map menu visibility differs")
        selected = step.get("selected", SCOUT)
        paint = {"menu_open": menu_open, "unit": unit_selection(image, ocr, selected),
                 "stack": occupants(image, ocr, selected, step.get("created", False))}
        private["map_anchor"] = map_anchor(image, ocr)
    else:
        observe = {key: step[key] for key in ("view", "active", "choice") if key in step}
        paint = editor.read_frame(image, ocr, menu_ocr, observe)
        if view == "scenario" and step.get("active"):
            item, = (row for row in paint["menu"]["child"]["rows"] if row.get("label") == "CREATE UNIT...")
            item["shortcut"] = hq.text(image, ocr, item["right_glyph_bounds"], {(176, 212, 235)},
                                       "SHIFT+F1", alternate="SHIFT+F 1")
    if view not in ("scenario", "warning"):
        private["tile"] = tile_view(image, ocr)
    paint["year"] = landing.caption(image, ocr, pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                   hud.TEAL_TEXT, compact=True)
    paint["energy"], private["reserves"] = hq.map_reserves(image, ocr)
    return {"paint": paint, "private": private}


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(expected_prefix):
        raise ProtocolError("Classic Create Unit differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {"tile": tile_view(image, ocr), "reserves": hq.map_reserves(image, ocr)[1],
                   "map_anchor": map_anchor(image, ocr)}
    trace, private = [], {}
    for step in config["steps"]:
        for xy in step["clicks"]:
            driver.click(*xy)
            time.sleep(.35)
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: read_view(image, ocr, menu_ocr, step))
        private[step["id"]] = point.pop("private")
        observed = private[step["id"]]
        if observed["reserves"] != opening["reserves"]:
            raise ProtocolError(f"Classic Create Unit changed the treasury at {step['id']}")
        if "tile" in observed and observed["tile"]["coordinates"] != opening["tile"]["coordinates"]:
            raise ProtocolError(f"Classic Create Unit changed the selected tile at {step['id']}")
        if step["view"] in ("root-map", "unit-map") and (
                observed["tile"] != opening["tile"] or observed["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Classic Create Unit changed exposed tile or base paint at {step['id']}")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-map-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
            "preserved": {"selected_tile": True, "map_base_anchor": True, "treasury": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Create Unit case")
    case, = request["cases"]
    config = case["input"]
    prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[config["landing_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-create-unit-", dir=args.artifacts))
    print(f"Private original Create Unit frames: {folder}", file=sys.stderr, flush=True)
    ocr, menu_ocr = vision.MenuVision(), menus.glyphs.IngameMenuVision()
    try:
        driver = landing.classic.ClassicDriver(args.assets, args.wine, folder)
        try:
            result = capture(driver, ocr, menu_ocr, folder, config, prefix)
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
        menu_ocr.close()
    if initial != fingerprint():
        raise ProtocolError("Classic Create Unit recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
