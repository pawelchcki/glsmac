#!/usr/bin/env python3
"""Measure the original Classic Scenario Editor's Lurker flag and expiry field."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_first_turn_warning_original as turn
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import classic_scenario_create_unit_original as create
from ui import classic_scenario_edit_moves_original as moves
from ui import classic_scenario_edit_unit_original as edit
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-lurking.json"
UNIT_EVIDENCE = DIRECTORY / "observations/smac-gog-classic-scenario-edit-unit.json"


def fingerprint():
    digest = hashlib.sha256(edit.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, UNIT_EVIDENCE, Path(moves.__file__), Path(turn.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def edit_title(image, ocr, expected, private):
    region = (378, 259, 645, 282)
    if expected is not None:
        return edit.editor.label(image, ocr, region, expected)
    text, bounds = hq.lab.text_from_palette(image, ocr, region, {edit.editor.BLUE}, (3, 4, 5))
    if not text.startswith("EDITING UNIT (") or not text.endswith(")"):
        raise vision.VisionError(f"Original Edit Unit heading differs: {text!r}")
    private["editor_title"] = {"label": text, "bounds": bounds}
    return {"label": "EDITING UNIT"}


def lurking_flags(image, ocr, title, marked, private):
    options = []
    for index, label in enumerate(edit.FLAGS):
        y = 292 + 22 * index
        marker = (154, y + 1, 174, y + 21)
        checked = image.getpixel((781, y + 7)) in edit.editor.SELECTED
        has_mark = any(pixel == edit.LIGHT for pixel in image.crop(marker).getdata())
        if checked != has_mark or checked != (index == 4 and marked):
            raise vision.VisionError(f"Original Edit Unit check differs at {label}")
        options.append({
            "label": label, "checked": checked, "glyph": edit.flag_glyph(image, ocr, index, y),
            "checkbox": hq.bounds(image, marker, edit.CHECK if checked else edit.DARK_CHECK),
            "bounds": hq.bounds(image, (175, y, 871, y + 22), edit.editor.SELECTED if checked else edit.editor.NORMAL),
        })
    buttons = {}
    for index, label in enumerate(("MORALE", "DATA", "PLAYER", "HOME", "OK", "CANCEL")):
        left = 153 + index * 120
        buttons[label.lower()] = edit.editor.button(
            image, ocr, (left, 460, left + 118, 484), (left + 14, 464, left + 104, 481), label,
        )
    return {
        "title_frame": hq.bounds(image, (143, 257, 880, 286), {edit.editor.OUTLINE}),
        "title": edit_title(image, ocr, title, private),
        "list_frame": hq.bounds(image, (147, 288, 873, 453), {edit.editor.OUTLINE}),
        "options": options, "buttons": buttons,
    }


def expiry_data(image, ocr, year, drafting):
    fields = []
    for index, label in enumerate(edit.DATA_LABELS):
        y = 292 + 23 * index
        typing = index == 2 and drafting
        expected = year if index == 2 else "0"
        selected = image.getpixel((432, y + 3)) == edit.DATA_SELECTION
        if selected == typing:
            raise vision.VisionError(f"Original Vehicle Data field selection differs at {label}")
        ink = edit.LIGHT if typing else edit.BLACK
        glyph_region = (430 if typing else 431, y + 5, 430 + 8 * len(expected), y + 19)
        raw = pixels.text(image, glyph_region, ink, ocr, compact=True)
        if raw != expected:
            raise vision.VisionError(f"Original Vehicle Data read {raw!r} in {label}, expected {expected!r}")
        selection = hq.bounds(image, (430, y, 468, y + 22), {edit.DATA_SELECTION}) if selected else None
        fields.append({
            "label": hq.text(image, ocr, (213, y + 2, 431, y + 21), {edit.LIGHT}, label),
            "value": int(raw), "rendered_value": raw,
            "value_bounds": hq.bounds(image, glyph_region, {ink}), "selection": selection,
        })
    return {
        **edit.modal_header(image, ocr, "EDIT VEHICLE DATA"),
        "field_frame": hq.bounds(image, (206, 287, 816, 371), {edit.editor.OUTLINE}),
        "fields": fields, "buttons": edit.modal_buttons(image, ocr, 380),
    }


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    year = step.get("year", 2101)
    if view in ("scenario", "warning") and year == 2101:
        return edit.read_view(image, ocr, menu_ocr, step)
    private = {}
    if view == "edit":
        paint = {"edit": lurking_flags(image, ocr, step.get("title"), step.get("marked", False), private)}
    elif view == "data":
        paint = {"data": expiry_data(image, ocr, step["expiry"], step.get("draft", False))}
    elif view == "turn-warning":
        paint = {"warning": turn.warned(image, ocr, step["affirmative"])}
    elif view == "scenario":
        paint = edit.editor.read_frame(image, ocr, menu_ocr, {"view": view, "active": True})
    elif view == "editor-disabled":
        paint = edit.editor.read_frame(image, ocr, menu_ocr,
                                      {"view": "root", "notice": "SCENARIO EDITOR DEACTIVATED."})
    else:
        menu_open = all(image.getpixel((4, y)) == create.ROOT_MENU_BORDER for y in range(349, 511))
        if menu_open != (view == "opened-map"):
            raise vision.VisionError("Original Lurking map menu visibility differs")
        paint = {"menu_open": menu_open, **edit.scout(image, ocr, "VERY GREEN (+)")}
        paint["turn_complete"] = {
            "label": landing.caption(image, ocr, pixels, (833, 574, 977, 591), "TURN COMPLETE", hud.ORANGE_TEXT),
            "bounds": hq.bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT}),
        }
        private["scout_portrait"] = paint["unit"].pop("portrait")
        private["map_anchor"] = create.map_anchor(image, ocr)
    if view not in ("turn-warning", "scenario", "editor-disabled"):
        private["tile"] = create.tile_view(image, ocr)
    paint["year"] = landing.caption(image, ocr, pixels, (784, 726, 900, 741), f"MISSION YEAR {year}",
                                   hud.TEAL_TEXT, compact=True)
    paint["energy"], private["reserves"] = hq.map_reserves(image, ocr)
    return {"paint": paint, "private": private}


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Lurking case differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {
            "tile": create.tile_view(image, ocr), "reserves": hq.map_reserves(image, ocr)[1],
            "map_anchor": create.map_anchor(image, ocr),
        }
    trace, private = [], {}
    for step in config["steps"]:
        moves.execute(driver, step["actions"])
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: observe(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[step["id"]] = details
        if step.get("year", 2101) == 2101 and details["reserves"] != opening["reserves"]:
            raise ProtocolError(f"Original Lurking edit changed treasury at {step['id']}")
        if "tile" in details and details["tile"]["coordinates"] != opening["tile"]["coordinates"]:
            raise ProtocolError(f"Original Lurking case changed the selected tile at {step['id']}")
        if "map_anchor" in details and (details["tile"] != opening["tile"] or details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Original Lurking case changed exposed tile or base paint at {step['id']}")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    if trace[:4] != accepted["trace"][:4]:
        raise ProtocolError("Classic Lurking case differs from the prior original editor activation")
    (folder / "private-map-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {
        "size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
        "preserved": {"selected_tile": True, "map_base_anchor": True, "pre_turn_treasury": True},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic Lurking case")
    prior = validate_observations(read_json(UNIT_EVIDENCE), read_json(edit.CASES))
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results = []
    metadata = None
    with ExitStack() as close:
        ocr = vision.MenuVision()
        close.callback(ocr.close)
        menu_ocr = edit.menus.glyphs.IngameMenuVision()
        close.callback(menu_ocr.close)
        for case in request["cases"]:
            config = case["input"]
            folder = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
            print(f"Private original Lurking frames: {folder}", file=sys.stderr, flush=True)
            driver = landing.classic.ClassicDriver(args.assets, args.wine, folder)
            try:
                result = capture(driver, ocr, menu_ocr, folder, config, prior[config["editor_prefix"]])
                receipt = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                               ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
            finally:
                driver.close()
            if metadata is not None and metadata != receipt:
                raise ProtocolError("Classic Lurking cases used different original runtimes")
            metadata = receipt
            results.append({"id": case["id"], "status": "ok", "output": result})
    if initial != fingerprint():
        raise ProtocolError("Classic Lurking recorder changed during capture")
    write_response(metadata, results)


if __name__ == "__main__":
    main()
