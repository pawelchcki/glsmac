#!/usr/bin/env python3
"""Measure original classic Edit Unit controls and the Scout's reversible morale edit."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import classic_scenario_create_unit_original as create
from ui import classic_scenario_editor_original as editor
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-edit-unit.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
FLAGS = (
    "UNIT COUNTS AS OBJECTIVE.", "RANDOMIZE STARTING LOCATION.", "START AT RANDOM MONOLITH.",
    "START AT RANDOM FUNGUS.", 'UNIT IS A "LURKER": DON\'T MOVE UNTIL PLAYER ADJACENT.',
    "UNIT INVISIBLE UNTIL PLAYER ENTERS SQUARE.", "UNIT HAS RECEIVED A MONOLITH UPGRADE.",
)
FLAG_ALTERNATES = {
    0: "UNIT COUNTS AS OBIECTIVE.", 3: "START AT RANDOM FUNAUS.",
    4: 'UNIT IS A "LURKER": DON\'T MOVE UNTIL PLAVER ADIACENT.',
    5: "UNIT INVISIBLE UNTIL PLAVER ENTERS SAUARE.", 6: "UNIT HAS RECEIVED A MONOLITH UPARADE.",
}
DATA_LABELS = ("DAMAGE INCURRED (TIMES TEN):", "MOVES EXPENDED (TIMES THREE):", "YEAR TO END LURKING")
LIGHT = (120, 164, 212)
DARK_CHECK = {(11, 18, 24), (13, 28, 48)}
CHECK = {(53, 61, 115), (17, 50, 79), (92, 124, 188), LIGHT}
DATA_SELECTION = (100, 81, 63)
BLACK = (0, 0, 0)


def fingerprint():
    digest = hashlib.sha256(create.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def flag_glyph(image, ocr, index, top):
    scales = (4, 4, 4) if index == 4 else (3, 4, 5)
    actual, shape = hq.lab.text_from_palette(image, ocr, (178, top + 3, 730, top + 18), {BLACK}, scales)
    actual = actual.translate(str.maketrans({"“": '"', "”": '"', "’": "'"}))
    if actual not in (FLAGS[index], FLAG_ALTERNATES.get(index)):
        raise vision.VisionError(f"Original Edit Unit flag read {actual!r}, expected {FLAGS[index]!r}")
    return {"label": FLAGS[index], "bounds": shape}


def edit_panel(image, ocr, step):
    options = []
    for index, label in enumerate(FLAGS):
        y = 292 + 22 * index
        marker = (154, y + 1, 174, y + 21)
        checked = image.getpixel((781, y + 7)) in editor.SELECTED
        has_mark = any(pixel == LIGHT for pixel in image.crop(marker).getdata())
        if checked != has_mark or checked != (index == 0 and step.get("objective", False)):
            raise vision.VisionError(f"Original Edit Unit check differs at {label}")
        options.append({
            "label": label, "checked": checked, "glyph": flag_glyph(image, ocr, index, y),
            "checkbox": hq.bounds(image, marker, CHECK if checked else DARK_CHECK),
            "bounds": hq.bounds(image, (175, y, 871, y + 22), editor.SELECTED if checked else editor.NORMAL),
        })
    buttons = {}
    for index, label in enumerate(("MORALE", "DATA", "PLAYER", "HOME", "OK", "CANCEL")):
        left = 153 + index * 120
        buttons[label.lower()] = editor.button(image, ocr, (left, 460, left + 118, 484),
                                               (left + 14, 464, left + 104, 481), label)
    return {
        "title_frame": hq.bounds(image, (143, 257, 880, 286), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (378, 259, 645, 282), step["title"]),
        "list_frame": hq.bounds(image, (147, 288, 873, 453), {editor.OUTLINE}),
        "options": options,
        "buttons": buttons,
    }


def modal_header(image, ocr, title, wide=False):
    return {
        "title_frame": hq.bounds(image, (172, 257, 850, 285) if wide else (201, 257, 822, 285),
                                 {editor.OUTLINE}),
        "title": editor.label(image, ocr, (378, 259, 645, 282), title),
    }


def modal_buttons(image, ocr, top, wide=False):
    left, right = (181, 840) if wide else (208, 812)
    return {
        "ok": editor.button(image, ocr, (left, top - 2, 510, top + 22),
                            (left + 120, top + 2, left + 183, top + 18), "OK"),
        "cancel": editor.button(image, ocr, (512, top - 2, right, top + 22),
                                (620, top + 2, 721, top + 18), "CANCEL"),
    }


def data_panel(image, ocr, editing):
    fields = []
    for index, label in enumerate(DATA_LABELS):
        y = 292 + index * 23
        draft = index == 1 and editing
        selected = image.getpixel((432, y + 3)) == DATA_SELECTION
        if selected == draft:
            raise vision.VisionError(f"Original Edit Vehicle Data selection differs at {label}")
        region = (430, y + 5, 447, y + 19) if draft else (431, y + 5, 438, y + 19)
        ink = LIGHT if draft else BLACK
        raw = pixels.text(image, region, ink, ocr, compact=True)
        if raw != ("02" if draft else "0"):
            raise vision.VisionError(f"Original Edit Vehicle Data read {raw!r} in {label}")
        fields.append({
            "label": hq.text(image, ocr, (213, y + 2, 431, y + 21), {LIGHT}, label),
            "value": int(raw), "rendered_value": raw,
            "value_bounds": hq.bounds(image, region, {ink}),
            "selection": hq.bounds(image, (430, y, 445, y + 22), {DATA_SELECTION}) if selected else None,
        })
    return {
        **modal_header(image, ocr, "EDIT VEHICLE DATA"),
        "field_frame": hq.bounds(image, (206, 287, 816, 371), {editor.OUTLINE}),
        "fields": fields, "buttons": modal_buttons(image, ocr, 380),
    }


def choice_rows(image, ocr, labels, left, right, first, pitch, height, focus):
    rows = []
    for index, label in enumerate(labels):
        y = first + index * pitch
        selected = image.getpixel((right - 13, y + 7)) in editor.SELECTED
        if selected != (label == focus):
            raise vision.VisionError(f"Original Edit Unit choice differs for {label}")
        alternate = {"VERY GREEN": "VERV GREEN", create.COLONY: "GAIA’S LANDING"}.get(label)
        scales = (5, 5, 5) if label == create.COLONY else (3, 4, 5)
        rows.append({
            "label": label, "selected": selected,
            "glyph": hq.text(image, ocr, (left + 4, y + 2, right - 15, y + height), {BLACK},
                             label, alternate=alternate, scales=scales),
            "bounds": hq.bounds(image, (left, y, right, y + height + 2),
                                editor.SELECTED if selected else editor.NORMAL),
        })
    return rows


def choices(image, ocr, view, focus):
    if view == "morale":
        title = "SCENARIO EDITOR: UNIT MORALE"
        labels = create.MORALE
        rows = choice_rows(image, ocr, labels, 179, 841, 292, 22, 17, focus)
        box, footer = (176, 289, 843, 452), 462
    else:
        title = "SELECT UNIT OWNER" if view == "owner" else "SELECT HOME BASE"
        labels = create.FACTIONS if view == "owner" else ("NONE", create.COLONY)
        read_rows = create.choice_rows if view == "owner" else choice_rows
        rows = read_rows(image, ocr, labels, 209, 812, 291, 19, 16, focus)
        box, footer = ((207, 289, 816, 447), 457) if view == "owner" else ((207, 289, 816, 333), 343)
    return {
        **modal_header(image, ocr, title, view == "morale"),
        "list_frame": hq.bounds(image, box, {editor.OUTLINE}),
        "rows": rows, "buttons": modal_buttons(image, ocr, footer, view == "morale"),
    }


def scout(image, ocr, morale):
    lines = (
        ("name", create.SCOUT, (28, 638, 124, 654)), ("stats", "(1-1-1)", (32, 652, 118, 668)),
        ("morale", morale, (10, 668, 126, 683)), ("home", "INDEPENDENT", (10, 681, 121, 694)),
        ("moves", "MOVES:1", (10, 696, 126, 710)), ("order", "NO ORDERS", (10, 707, 131, 725)),
    )
    unit = {
        "frame": hud.frame(image, (4, 568, 138, 763), hud.GREEN_OUTLINE),
        "flag": hq.bounds(image, (16, 579, 47, 612), hud.FLAG),
        "portrait": spatial.measure_bounds(image, (45, 575, 117, 633),
                                           lambda color: color not in create.ICON_BACKGROUND),
        **{name: landing.caption(image, ocr, pixels, box, expected, hud.GREEN_TEXT, compact=True)
           for name, expected, box in lines},
    }
    return {"unit": unit, "stack": create.occupants(image, ocr, create.SCOUT, False)}


def read_view(image, ocr, menu_ocr, step):
    view = step["view"]
    private = {}
    if view == "edit":
        paint = {"edit": edit_panel(image, ocr, step)}
    elif view == "data":
        paint = {"data": data_panel(image, ocr, step.get("draft", False))}
    elif view in ("owner", "home", "morale"):
        paint = {view: choices(image, ocr, view, step["focus"])}
    elif view in ("opened-map", "closed-map"):
        menu_open = all(image.getpixel((4, y)) == create.ROOT_MENU_BORDER for y in range(349, 511))
        if menu_open != (view == "opened-map"):
            raise vision.VisionError("Original Edit Unit map menu visibility differs")
        paint = {"menu_open": menu_open, **scout(image, ocr, step.get("morale", "VERY GREEN (+)"))}
        private["map_anchor"] = create.map_anchor(image, ocr)
    else:
        observe = {key: step[key] for key in ("view", "active", "choice") if key in step}
        paint = editor.read_frame(image, ocr, menu_ocr, observe)
        if view == "scenario" and step.get("active"):
            item, = (row for row in paint["menu"]["child"]["rows"] if row.get("label") == "EDIT UNIT...")
            item["shortcut"] = hq.text(image, ocr, item["right_glyph_bounds"], {(176, 212, 235)},
                                       "CTRL+SHIFT+F1", alternate="CTRL+SHIFT+F 1")
    if view not in ("scenario", "warning"):
        private["tile"] = create.tile_view(image, ocr)
    paint["year"] = landing.caption(image, ocr, pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                   hud.TEAL_TEXT, compact=True)
    paint["energy"], private["reserves"] = hq.map_reserves(image, ocr)
    return {"paint": paint, "private": private}


def execute(driver, actions):
    for action in actions:
        if action == "2":
            subprocess.run(["xdotool", "keydown", "--clearmodifiers", "2", "sleep", ".18", "keyup", "2"],
                           env=driver.env, check=True, timeout=10)
        else:
            driver.click(*action)
        time.sleep(.35)


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(expected_prefix):
        raise ProtocolError("Classic Edit Unit differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {"tile": create.tile_view(image, ocr), "reserves": hq.map_reserves(image, ocr)[1],
                   "map_anchor": create.map_anchor(image, ocr)}
    trace, private = [], {}
    for step in config["steps"]:
        execute(driver, step["actions"])
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: read_view(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[step["id"]] = details
        if details["reserves"] != opening["reserves"]:
            raise ProtocolError(f"Classic Edit Unit changed treasury at {step['id']}")
        if "tile" in details and details["tile"]["coordinates"] != opening["tile"]["coordinates"]:
            raise ProtocolError(f"Classic Edit Unit changed the selected tile at {step['id']}")
        if "map_anchor" in details and (details["tile"] != opening["tile"] or
                                        details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Classic Edit Unit changed exposed tile or base paint at {step['id']}")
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
        raise ProtocolError("Expected the declared classic Edit Unit case")
    case, = request["cases"]
    config = case["input"]
    prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[config["landing_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-edit-unit-", dir=args.artifacts))
    print(f"Private original Edit Unit frames: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("Classic Edit Unit recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
