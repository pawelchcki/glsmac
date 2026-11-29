#!/usr/bin/env python3
"""Measure the original classic Scout Objective flag and Scenario Objectives count."""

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
from ui import classic_scenario_create_unit_original as create
from ui import classic_scenario_edit_moves_original as moves
from ui import classic_scenario_edit_unit_original as edit
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-unit-objective.json"
UNIT_EVIDENCE = DIRECTORY / "observations/smac-gog-classic-scenario-edit-unit.json"
PARAMETERS = (
    "OBJECTIVES REQUIRED FOR VICTORY:", "OBJECTIVES FOR SUDDEN DEATH VICTORY:",
    "POINTS FOR EACH OBJECTIVE ACHIEVED:", "BONUS POINTS FOR ACHIEVING VICTORY:",
    "STARTING YEAR OF TIME FRAME:", "FINAL YEAR OF SCENARIO:", "CURRENT SUNSPOT TURNS-TO-GO:",
)


def fingerprint():
    digest = hashlib.sha256(edit.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, UNIT_EVIDENCE, Path(moves.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def scenario_parameters(image, ocr, target, drafting):
    fields = []
    for index, (label, raw) in enumerate(zip(PARAMETERS, (target, "9999", "0", "0", "2100", "2600", "-1"), strict=True)):
        y = 292 + index * 23
        typing = index == 0 and drafting
        selected = image.getpixel((457, y + 3)) == edit.DATA_SELECTION
        if selected == typing:
            raise vision.VisionError(f"Original Scenario Parameters selection differs for {label}")
        selection = hq.bounds(image, (455, y, 501, y + 22), {edit.DATA_SELECTION}) if selected else None
        ink = edit.BLACK if selected else edit.LIGHT
        left, right = (selection[0], selection[2]) if selection else (456, 456 + 8 * len(raw))
        glyph_box = (left, y + 5, right, y + 19)
        actual = (hq.lab.text_from_palette(image, ocr, glyph_box, {ink}, (3, 4, 5))[0] if raw == "-1" else
                  pixels.text(image, glyph_box, ink, ocr, compact=True))
        if actual != raw:
            raise vision.VisionError(f"Original Scenario Parameters read {actual!r} in {label}, expected {raw}")
        fields.append({
            "label": hq.text(image, ocr, (198, y + 2, 456, y + 21), {edit.LIGHT}, label),
            "value": int(actual), "value_bounds": hq.bounds(image, glyph_box, {ink}), "selection": selection,
        })
    return {
        "title": edit.editor.label(image, ocr, (406, 259, 624, 282), "SCENARIO PARAMETERS"),
        "title_frame": hq.bounds(image, (187, 257, 836, 285), {edit.editor.OUTLINE}),
        "field_frame": hq.bounds(image, (190, 288, 831, 462), {edit.editor.OUTLINE}),
        "fields": fields,
        "buttons": {
            "ok": edit.editor.button(image, ocr, (194, 470, 509, 494), (331, 474, 373, 490), "OK"),
            "cancel": edit.editor.button(image, ocr, (512, 470, 828, 494), (617, 474, 718, 490), "CANCEL"),
        },
    }


def scenario_review(image, ocr, achieved):
    lines = []
    for i, label in enumerate((
        "SCENARIO OBJECTIVES", "OBJECTIVES NEEDED FOR VICTORY: 2",
        "OBJECTIVES NEEDED FOR SUDDEN DEATH VICTORY: 9999", f"OBJECTIVES ACHIEVED SO FAR: {achieved}",
    )):
        y = 313 + 40 * i
        lines.append(hq.text(image, ocr, (243, y - 3, 786, y + 18), {edit.editor.BLUE}, label))
    return {
        "title": edit.editor.label(image, ocr, (454, 258, 568, 282), "SCENARIO"),
        "title_frame": hq.bounds(image, (171, 257, 852, 285), {edit.editor.OUTLINE}),
        "body_frame": hq.bounds(image, (173, 286, 850, 477), {edit.editor.OUTLINE}),
        "lines": lines,
        "required": 2, "sudden_death": 9999, "achieved": achieved,
        "ok": edit.editor.button(image, ocr, (179, 480, 844, 504), (490, 484, 532, 501), "OK"),
    }


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    if view == "parameters":
        paint = {"parameters": scenario_parameters(image, ocr, step["target"], step.get("draft", False))}
    elif view == "objectives":
        paint = {"objectives": scenario_review(image, ocr, step["achieved"])}
    else:
        if view in ("opened-map", "closed-map") and all(
                image.getpixel((x, 259)) == edit.editor.OUTLINE for x in range(180, 843)):
            raise vision.VisionError("Original Scenario Objectives modal covered the expected map")
        point = edit.read_view(image, ocr, menu_ocr, step)
        if "unit" in point["paint"]:
            # Keep the sampled animated sprite extent beside the private frame.
            point["private"]["scout_portrait"] = point["paint"]["unit"].pop("portrait")
        return point
    paint["year"] = landing.caption(image, ocr, pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                   hud.TEAL_TEXT, compact=True)
    paint["energy"], reserves = hq.map_reserves(image, ocr)
    return {"paint": paint, "private": {"reserves": reserves, "tile": create.tile_view(image, ocr)}}


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Scout objective differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {"tile": create.tile_view(image, ocr), "reserves": hq.map_reserves(image, ocr)[1],
                   "map_anchor": create.map_anchor(image, ocr)}
    trace, private = [], {}
    for step in config["steps"]:
        moves.execute(driver, step["actions"])
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: observe(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[step["id"]] = details
        if details["reserves"] != opening["reserves"]:
            raise ProtocolError(f"Classic Scout objective changed treasury at {step['id']}")
        if "tile" in details and details["tile"]["coordinates"] != opening["tile"]["coordinates"]:
            raise ProtocolError(f"Classic Scout objective changed the selected tile at {step['id']}")
        if "map_anchor" in details and (details["tile"] != opening["tile"] or details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Classic Scout objective changed exposed tile or base paint at {step['id']}")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    if trace[:4] != accepted["trace"][:4]:
        raise ProtocolError("Classic Scout objective differs from the prior original editor activation")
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
        raise ProtocolError("Expected the declared classic Scout objective case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(UNIT_EVIDENCE), read_json(edit.CASES))[config["editor_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-unit-objective-", dir=args.artifacts))
    print(f"Private original Scout objective frames: {folder}", file=sys.stderr, flush=True)
    ocr, menu_ocr = vision.MenuVision(), edit.menus.glyphs.IngameMenuVision()
    try:
        driver = landing.classic.ClassicDriver(args.assets, args.wine, folder)
        try:
            result = capture(driver, ocr, menu_ocr, folder, config, accepted)
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
        menu_ocr.close()
    if initial != fingerprint():
        raise ProtocolError("Classic Scout objective recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
