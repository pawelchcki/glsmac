#!/usr/bin/env python3
"""Measure the original classic faction diplomacy editor and live Commlink readback."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import classic_movie_selector_original as movie
from ui import classic_scenario_editor_original as editor
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-diplomacy.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
ACTORS = ("GAIANS", "HIVE", "UNIVERSITY", "MORGANITES", "SPARTANS", "BELIEVERS", "PEACEKEEPERS")
FLAGS = ("COMMLINK", "VENDETTA", "TRUCE", "TREATY", "PACT", "I HAVE INFILTRATOR", "I WANT TO TALK",
         "I WANT REVENGE", "I HAVE SURRENDERED", "I SHALL BETRAY", "I AM ATROCITY VICTIM",
         "FIGHT TO THE DEATH", "FIX CURRENT STATUS AS PERMANENT")
CONTACTS = (
    ("1. YANG", (0, 97, 235)), ("2. ZAKHAROV", (216, 224, 235)), ("3. MORGAN", (255, 255, 0)),
    ("4. SANTIAGO", (137, 166, 166)), ("5. MIRIAM", (224, 156, 28)), ("6. LAL", (164, 176, 232)),
)
ALTERNATES = {"MORGANITES": "MORQANITES", "2. ZAKHAROV": "2. ZAKHAROY"}
PARTNER_SELECTION = (100, 81, 63)
BRIGHT = (120, 164, 212)
BLACK = (0, 0, 0)
BOX_GLYPHS = {(53, 61, 115), (17, 50, 79), (92, 124, 188), BRIGHT,
              (68, 100, 160), (104, 140, 196), (17, 49, 79)}


def fingerprint():
    digest = hashlib.sha256(movie.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def glyph(image, ocr, area, color, text):
    alternate = "|" + text[1:] if text.startswith("I ") else ALTERNATES.get(text)
    return hq.text(image, ocr, area, {color}, text, alternate=alternate)


def actor_chooser(image, ocr, selected):
    rows = []
    for index, label in enumerate(ACTORS):
        y = 305 + 22 * index
        focused = image.getpixel((787, y + 7)) in editor.SELECTED
        if focused != (label == selected):
            raise vision.VisionError("Classic diplomacy faction chooser focus differs")
        rows.append({"label": label, "selected": focused,
                     "bounds": hq.bounds(image, (211, y, 810, y + 21), editor.SELECTED if focused else editor.NORMAL),
                     "glyph": glyph(image, ocr, (214, y + 3, 392, y + 18), BLACK, label)})
    return {
        "frame": hq.bounds(image, (198, 264, 824, 506), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (420, 271, 610, 294), "SELECT A FACTION"),
        "list_frame": hq.bounds(image, (208, 299, 816, 463), {editor.OUTLINE}),
        "rows": rows,
        "buttons": {
            "ok": editor.button(image, ocr, (211, 473, 510, 497), (344, 476, 379, 494), "OK"),
            "cancel": editor.button(image, ocr, (512, 473, 810, 497), (617, 476, 708, 494), "CANCEL"),
        },
    }


def partner_rows(image, ocr, actor, selected):
    rows = []
    for index, label in enumerate(name for name in ACTORS if name != actor):
        top = 219 + 16 * index
        focus = image.getpixel((368, top + 6)) == PARTNER_SELECTION
        if focus != (label == selected):
            raise vision.VisionError("Classic diplomacy partner focus differs")
        row = {"label": label, "selected": focus,
               "glyph": glyph(image, ocr, (140, top + 1, 374, top + 15), BLACK if focus else BRIGHT, label)}
        if focus:
            row["highlight_bounds"] = hq.bounds(image, (139, top, 379, top + 16), {PARTNER_SELECTION})
        rows.append(row)
    return rows


def diplomacy(image, ocr, step):
    actor, partner, expected = step["actor"], step["partner"], step["checked"]
    controls = []
    for index, label in enumerate(FLAGS):
        y = 219 + 24 * index
        box = (517, y - 1, 534, y + 19)
        checked = BRIGHT in set(image.crop(box).getdata())
        if checked != (label in expected):
            raise vision.VisionError(f"Classic diplomacy checkbox differs for {label}")
        controls.append({"label": label, "checked": checked, "checkbox": hq.bounds(image, box, BOX_GLYPHS),
                         "glyph": glyph(image, ocr, (534, y + 1, 850, y + 20), BRIGHT, label)})
    buttons = {}
    for index, label in enumerate(("ATROCITY", "INTEGRITY", "CLEAR", "OK")):
        x = 136 + 188 * index
        buttons[label.lower()] = editor.button(image, ocr, (x, 558, x + 187, 580),
                                               (x + 8, 561, x + 173, 578), label)
    return {
        "frame": spatial.measure_modal_outline(image, (130, 183, 894, 586)),
        "title": editor.label(image, ocr, (402, 188, 621, 208), f"DIPLOMACY FOR {actor}"),
        "partner_list_frame": hq.bounds(image, (136, 214, 383, 556), {(35, 59, 34)}),
        "partners": partner_rows(image, ocr, actor, partner), "flags": controls, "buttons": buttons,
    }


def commlink(image, ocr, treaty):
    rows = []
    for index, (name, color) in enumerate(CONTACTS):
        top = 365 + 18 * index
        status_box = (970, top, 1018, top + 15)
        has_status = color in set(image.crop(status_box).getdata())
        if has_status != (index == 0 and treaty):
            raise vision.VisionError(f"Classic Commlink relationship status differs for {name}")
        rows.append({"name": glyph(image, ocr, (893, top, 967, top + 16), color, name),
                     "status": glyph(image, ocr, status_box, color, "TREATY") if has_status else None})
    orange = hud.HUD_BUTTON - {hud.ORANGE_TEXT}
    return {
        "frame": hq.bounds(image, (889, 361, 1022, 513), {(14, 34, 67)}),
        "contacts": rows,
        "council": {"bounds": hq.bounds(image, (892, 470, 1019, 494), orange),
                    "glyph": glyph(image, ocr, (918, 473, 997, 494), hud.ORANGE_TEXT, "COUNCIL")},
        "votes": glyph(image, ocr, (919, 496, 1009, 512), (255, 255, 255), "VOTES: 1"),
    }


def read_view(image, ocr, menu_ocr, step):
    view = step["view"]
    active = step.get("active", False) or view in ("chooser", "diplomacy", "commlink", "editor-map")
    if view in ("chooser", "diplomacy", "commlink"):
        state = {"editor": editor.editor_hud(image, ocr, 0, "ROUND")}
        if view != "diplomacy":
            state["menu"] = editor.classic_menus.menu_projection(image, menu_ocr, None)
        if view == "chooser":
            state["chooser"] = actor_chooser(image, ocr, step["actor"])
        elif view == "diplomacy":
            state["diplomacy"] = diplomacy(image, ocr, step)
        else:
            state["commlink"] = commlink(image, ocr, step.get("treaty", False))
    elif view == "editor-map":
        if menus.observe(image, menu_ocr)["headers"]:
            raise vision.VisionError("Classic diplomacy route did not restore the editor map")
        state = {"editor": editor.editor_hud(image, ocr, 0, "ROUND")}
    else:
        options = {key: step[key] for key in ("view", "active", "choice") if key in step}
        if active and view != "scenario":
            options.update(brush=0, topology="ROUND")
        state = editor.read_frame(image, ocr, menu_ocr, options)
    if view == "scenario":
        command, = [row for row in state["menu"]["child"]["rows"] if row.get("label") == "EDIT FACTION DIPLOMACY"]
        if command["tone"] != ("light" if active else "dark"):
            raise vision.VisionError("Classic Scenario Editor diplomacy command availability differs")
        if active:
            command["shortcut"] = editor.label(image, ocr, command["right_glyph_bounds"], "SHIFT+F9", (176, 212, 235))
    if active:
        state["map"], private = movie.map_status(image, ocr, tile_visible=view != "scenario")
        state["map"]["commlink_button"] = {
            "bounds": hud.button_face(image, (892, 521, 1024, 557), (920, 539), hud.HUD_BUTTON),
            "glyph": glyph(image, ocr, (913, 529, 1009, 549), hud.ORANGE_TEXT, "COMMLINK"),
        }
        return {"paint": state, "private": private}
    return {"paint": state}


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(expected_prefix):
        raise ProtocolError("Classic diplomacy route differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        _, initial_map = movie.map_status(file.convert("RGB"), ocr)
    trace, private = [], {}
    for step in config["steps"]:
        driver.click(*step["click"])
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: read_view(image, ocr, menu_ocr, step))
        if "private" in point:
            private[step["id"]] = point.pop("private")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-map-readbacks.json").write_text(json.dumps({"opening": initial_map, **private}, indent=2) + "\n")
    if any(value != initial_map[name] for state in private.values() for name, value in state.items()):
        raise ProtocolError("Classic diplomacy route changed visible energy or tile labels")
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
        raise ProtocolError("Expected the declared classic Scenario Editor diplomacy case")
    case, = request["cases"]
    config = case["input"]
    expected_prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[config["landing_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-scenario-diplomacy-", dir=args.artifacts))
    print(f"Private original Scenario Editor diplomacy frames: {folder}", file=sys.stderr, flush=True)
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
    if initial != fingerprint():
        raise ProtocolError("Classic Scenario Editor diplomacy recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
