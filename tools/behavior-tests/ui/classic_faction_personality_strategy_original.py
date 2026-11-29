#!/usr/bin/env python3
"""Measure original classic Hive Personality and Strategy editors and their rereads."""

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
from ui import ingame_menu_locations_original as menus
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-faction-personality-strategy.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
PERSONALITY = (
    "EXPLORE: EXPLORATION, EXPANSION, ECOLOGY, PSI", "DISCOVER: HIGH TECHNOLOGY, PROTOTYPES, SECRET PROJECTS",
    "BUILD: FORMERS AND FACILITIES", "CONQUER: STRONG MILITARY", "ESPECIALLY AGGRESSIVE", "EXCEPTIONALLY PEACEFUL",
    "TEAM UP AGAINST HUMAN PLAYER", "COOPERATE WITH HUMAN PLAYER", "COMMIT ATROCITIES WANTONLY",
    "OBLITERATE CAPTURED BASES", "SHAMELESSLY BETRAY HUMAN PLAYERS",
)
STRATEGY = (
    "EMPHASIZE LAND POWER", "EMPHASIZE SEA POWER", "EMPHASIZE AIR POWER", "STRATEGY: ATTACK OBJECTIVES",
    "STRATEGY: DEFEND OBJECTIVES", "STRATEGY: SEARCH OBJECTIVES", "STRATEGY: ATTACK ENEMY HQ",
    "STRATEGY: LOTS OF COLONY PODS", "STRATEGY: LOTS OF TERRAFORMERS", "STRATEGY: LOTS OF SEA BASES",
    "STRATEGY: LOTS OF PROBE TEAMS", "STRATEGY: LOTS OF MISSILES", "STRATEGY: LOTS OF ARTILLERY",
)
MENU_ITEMS = (("EDIT FACTION PERSONALITY", "CTRL+F9"), ("EDIT FACTION STRATEGY", "CTRL+SHIFT+F9"))
BLUE = (120, 164, 212)
UNCHECKED_BOX = {(13, 28, 48), (13, 25, 42)}
BLACK = (0, 0, 0)
ROOT_MENU_BORDER = (14, 34, 67)


def fingerprint():
    digest = hashlib.sha256(diplomacy.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def faction_panel(image, ocr, kind, checked):
    top, labels = (193, PERSONALITY) if kind == "personality" else (149, STRATEGY)
    first = top + 38
    options = []
    for index, label in enumerate(labels):
        y = first + 22 * index
        row_checked = image.getpixel((798, y + 8)) in editor.SELECTED
        marker = (214, y, 234, y + 20)
        marker_checked = BLUE in set(image.crop(marker).getdata())
        if row_checked != marker_checked or row_checked != (index in checked):
            raise vision.VisionError(f"Classic {kind} checkbox state differs for {label}")
        face = editor.SELECTED if row_checked else editor.NORMAL
        options.append({
            "label": label, "checked": row_checked,
            "bounds": hq.bounds(image, (235, y, 811, y + 20), face),
            "checkbox": hq.bounds(image, marker, diplomacy.BOX_GLYPHS if marker_checked else UNCHECKED_BOX),
            "glyph": hq.text(image, ocr, (236, y + 3, 765, y + 19), {BLACK}, label),
        })
    return {
        "frame": pixels.outer_frame(image, (190, top - 2, 832, 548)),
        "title": hq.text(image, ocr, (272, top + 4, 750, top + 25), {editor.BLUE},
                         f"EDIT {kind.upper()} FOR CHAIRMAN YANG OF THE HIVE"),
        "title_frame": hq.bounds(image, (205, top + 3, 819, top + 32), {editor.OUTLINE}),
        "list_frame": hq.bounds(image, (208, first - 5, 815, 478), {editor.OUTLINE}),
        "options": options,
        "buttons": {
            "ok": editor.button(image, ocr, (211, 486, 510, 510), (341, 491, 380, 507), "OK"),
            "cancel": editor.button(image, ocr, (512, 486, 810, 510), (622, 491, 702, 507), "CANCEL"),
        },
    }


def read_view(image, ocr, menu_ocr, step):
    view = step["view"]
    active = step.get("active", False) or view in ("chooser", "personality", "strategy", "editor-map")
    if view in ("chooser", "personality", "strategy", "editor-map"):
        paint = {"editor": editor.editor_hud(image, ocr, 0, "ROUND")}
        if view == "chooser":
            paint["menu"] = editor.classic_menus.menu_projection(image, menu_ocr, None)
            paint["chooser"] = diplomacy.actor_chooser(image, ocr, step["actor"])
        elif view == "editor-map":
            # Water can share individual menu background colors. Read the
            # actual continuous left border of the nine-row classic menu.
            if all(image.getpixel((4, y)) == ROOT_MENU_BORDER for y in range(349, 511)):
                raise vision.VisionError("Classic faction editors did not restore the map")
        else:
            paint[view] = faction_panel(image, ocr, view, step["checked"])
    else:
        observe = {key: step[key] for key in ("view", "active", "choice") if key in step}
        if active and view != "scenario":
            observe.update(brush=0, topology="ROUND")
        paint = editor.read_frame(image, ocr, menu_ocr, observe)
    if view == "scenario":
        for label, shortcut in MENU_ITEMS:
            command, = [row for row in paint["menu"]["child"]["rows"] if row.get("label") == label]
            if command["tone"] != ("light" if active else "dark"):
                raise vision.VisionError(f"Classic Scenario Editor availability differs for {label}")
            if active:
                command["shortcut"] = editor.label(image, ocr, command["right_glyph_bounds"], shortcut, (176, 212, 235))
    if active:
        paint["map"], private = movie.map_status(image, ocr, tile_visible=view != "scenario")
        return {"paint": paint, "private": private}
    return {"paint": paint}


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(expected_prefix):
        raise ProtocolError("Classic faction-editor route differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        _, initial_map = movie.map_status(file.convert("RGB"), ocr)
    trace, private = [], {}
    for step in config["steps"]:
        if "click" in step:
            driver.click(*step["click"])
        else:
            for xy in step["clicks"]:
                driver.click(*xy)
                time.sleep(.35)
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: read_view(image, ocr, menu_ocr, step))
        if "private" in point:
            private[step["id"]] = point.pop("private")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-map-readbacks.json").write_text(json.dumps({"opening": initial_map, **private}, indent=2) + "\n")
    if any(value != initial_map[name] for state in private.values() for name, value in state.items()):
        raise ProtocolError("Classic faction-editor route changed visible energy or tile labels")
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
        raise ProtocolError("Expected the declared classic faction-editor case")
    case, = request["cases"]
    config = case["input"]
    expected_prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[config["landing_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-faction-edit-", dir=args.artifacts))
    print(f"Private original faction editor frames: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("Classic faction editor recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
