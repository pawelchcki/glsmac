#!/usr/bin/env python3
"""Measure classic Edit Vehicle Data Moves Expended confirmation and restoration."""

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
from ui import classic_scenario_edit_unit_original as edit
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-edit-moves.json"
UNIT_EVIDENCE = DIRECTORY / "observations/smac-gog-classic-scenario-edit-unit.json"


def fingerprint():
    digest = hashlib.sha256(edit.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, UNIT_EVIDENCE):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def vehicle_data(image, ocr, phase):
    fields = []
    for index, label in enumerate(edit.DATA_LABELS):
        y = 292 + index * 23
        typing = index == 1 and phase == "restore-draft"
        color = edit.LIGHT if typing else edit.BLACK
        observed_selection = image.getpixel((432, y + 3)) == edit.DATA_SELECTION
        if observed_selection == typing:
            raise vision.VisionError(f"Original Moves Expended selection differs for {label}")
        bounds = (430 if typing else 431, y + 5, 438, y + 19)
        raw = pixels.text(image, bounds, color, ocr, compact=True)
        expected = "2" if index == 1 and phase == "committed" else "0"
        if raw != expected:
            raise vision.VisionError(f"Original Vehicle Data read {raw!r} in {label}, expected {expected!r}")
        fields.append({
            "label": hq.text(image, ocr, (213, y + 2, 431, y + 21), {edit.LIGHT}, label),
            "value": int(raw), "rendered_value": raw, "value_bounds": hq.bounds(image, bounds, {color}),
            "selection": hq.bounds(image, (430, y, 445, y + 22), {edit.DATA_SELECTION}) if observed_selection else None,
        })
    return {
        **edit.modal_header(image, ocr, "EDIT VEHICLE DATA"),
        "field_frame": hq.bounds(image, (206, 287, 816, 371), {edit.editor.OUTLINE}),
        "fields": fields, "buttons": edit.modal_buttons(image, ocr, 380),
    }


def fractional_scout(image, ocr):
    captions = (
        ("name", create.SCOUT, (28, 638, 124, 654)), ("stats", "(1-1-1)", (32, 652, 118, 668)),
        ("morale", "VERY GREEN (+)", (10, 668, 126, 683)), ("home", "INDEPENDENT", (10, 681, 121, 694)),
        ("moves", "MOVES: 0 1/3", (10, 696, 126, 710)), ("order", "NO ORDERS", (10, 707, 131, 725)),
    )
    return {
        "frame": hud.frame(image, (4, 568, 138, 763), hud.GREEN_OUTLINE),
        "flag": hq.bounds(image, (16, 579, 47, 612), hud.FLAG),
        "portrait": spatial.measure_bounds(image, (45, 575, 117, 633),
                                           lambda color: color not in create.ICON_BACKGROUND),
        **{name: landing.caption(image, ocr, pixels, box, expected, hud.GREEN_TEXT, compact=True)
           for name, expected, box in captions},
    }


def observe(image, ocr, menu_ocr, step):
    phase = step.get("phase")
    if phase in ("committed", "restore-draft"):
        paint = {"data": vehicle_data(image, ocr, phase)}
    elif phase == "fractional":
        if not all(image.getpixel((4, y)) == create.ROOT_MENU_BORDER for y in range(349, 511)):
            raise vision.VisionError("Original vehicle confirmation did not return to the open map menu")
        paint = {"menu_open": True, "unit": fractional_scout(image, ocr),
                 "stack": create.occupants(image, ocr, create.SCOUT, False)}
    else:
        return edit.read_view(image, ocr, menu_ocr, step)
    private = {"tile": create.tile_view(image, ocr)}
    if phase == "fractional":
        private["map_anchor"] = create.map_anchor(image, ocr)
    paint["year"] = landing.caption(image, ocr, pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                   hud.TEAL_TEXT, compact=True)
    paint["energy"], private["reserves"] = hq.map_reserves(image, ocr)
    return {"paint": paint, "private": private}


def execute(driver, actions):
    for action in actions:
        if isinstance(action, str):
            subprocess.run(["xdotool", "keydown", "--clearmodifiers", action, "sleep", ".18", "keyup", action],
                           env=driver.env, check=True, timeout=10)
        else:
            driver.click(*action)
        time.sleep(.35)


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Moves Expended differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {"tile": create.tile_view(image, ocr), "reserves": hq.map_reserves(image, ocr)[1],
                   "map_anchor": create.map_anchor(image, ocr)}
    trace, private = [], {}
    for step in config["steps"]:
        execute(driver, step["actions"])
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: observe(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[step["id"]] = details
        if details["reserves"] != opening["reserves"]:
            raise ProtocolError(f"Classic Moves Expended changed treasury at {step['id']}")
        if "tile" in details and details["tile"]["coordinates"] != opening["tile"]["coordinates"]:
            raise ProtocolError(f"Classic Moves Expended changed the selected tile at {step['id']}")
        if "map_anchor" in details and (details["tile"] != opening["tile"] or
                                        details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Classic Moves Expended changed exposed tile or base paint at {step['id']}")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    prefix_count = config["vehicle_edit_prefix_checkpoints"]
    if canonical(trace[:prefix_count]) != canonical(accepted["trace"][:prefix_count]):
        raise ProtocolError("Classic Moves Expended differs from the prior original draft trace")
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
        raise ProtocolError("Expected the declared classic Moves Expended case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(UNIT_EVIDENCE), read_json(edit.CASES))[config["vehicle_edit_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-edit-moves-", dir=args.artifacts))
    print(f"Private original Moves Expended frames: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("Classic Moves Expended recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
