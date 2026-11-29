#!/usr/bin/env python3
"""Measure original classic damage edits, including the Scout HUD's 100 percent display cap."""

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
CASES = DIRECTORY / "cases/classic-scenario-edit-damage.json"
UNIT_EVIDENCE = DIRECTORY / "observations/smac-gog-classic-scenario-edit-unit.json"
BRIGHT_GREEN = (0, 255, 0)
YELLOW = (255, 255, 0)
RED = (255, 0, 0)
STATUS_PALETTE = {BRIGHT_GREEN, YELLOW, RED}


def fingerprint():
    digest = hashlib.sha256(edit.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, UNIT_EVIDENCE, Path(moves.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def damage_data(image, ocr, expected, drafting):
    fields = []
    for index, label in enumerate(edit.DATA_LABELS):
        y = 292 + index * 23
        typing = index == 0 and drafting
        desired = expected if index == 0 else "0"
        selected = image.getpixel((432, y + 3)) == edit.DATA_SELECTION
        if selected == typing:
            raise vision.VisionError(f"Original Damage Data field selection differs for {label}")
        left = 430 if typing else 431
        region = (left, y + 5, 430 + 8 * len(desired), y + 19)
        ink = edit.LIGHT if typing else edit.BLACK
        raw = pixels.text(image, region, ink, ocr, compact=True)
        if raw != desired:
            raise vision.VisionError(f"Original Damage Data read {raw!r} in {label}, expected {desired!r}")
        selection = hq.bounds(image, (430, y, 452, y + 22), {edit.DATA_SELECTION}) if selected else None
        if selection and selection[2] - selection[0] != 8 * len(raw):
            raise vision.VisionError("Original Damage Data digit count differs")
        fields.append({
            "label": hq.text(image, ocr, (213, y + 2, 431, y + 21), {edit.LIGHT}, label),
            "value": int(raw), "rendered_value": raw,
            "value_bounds": hq.bounds(image, region, {ink}), "selection": selection,
        })
    return {
        **edit.modal_header(image, ocr, "EDIT VEHICLE DATA"),
        "field_frame": hq.bounds(image, (206, 287, 816, 371), {edit.editor.OUTLINE}),
        "fields": fields, "buttons": edit.modal_buttons(image, ocr, 380),
    }


def flag_bars(image, percent):
    palette = {0: {BRIGHT_GREEN}, 50: {YELLOW}, 100: set()}[percent]
    bars = {}
    for identity, search in (("unit", (16, 578, 37, 607)), ("stack", (212, 708, 234, 739))):
        colors = {pixel for pixel in image.crop(search).getdata() if pixel in STATUS_PALETTE}
        if colors != palette:
            raise vision.VisionError(f"Original {identity} flag status colors differ")
        bars[identity] = ({"bounds": hq.bounds(image, search, colors), "rgb": list(next(iter(colors)))}
                          if colors else None)
    return bars


def damaged_scout(image, ocr, percent):
    lines = (
        ("name", create.SCOUT, (28, 638, 124, 654)), ("stats", "(1-1-1)", (32, 652, 118, 668)),
        ("morale", "VERY GREEN (+)", (10, 668, 126, 683)), ("home", "INDEPENDENT", (10, 681, 121, 694)),
        ("moves", "MOVES:1", (10, 696, 126, 710)), ("order", "NO ORDERS", (10, 724, 131, 739)),
    )
    color = YELLOW if percent == 50 else RED
    damage = {
        "label": landing.caption(image, ocr, pixels, (10, 708, 73, 724), "DAMAGED:", hud.GREEN_TEXT, compact=True),
        "amount": landing.caption(image, ocr, pixels, (74, 707, 115, 724), f"{percent}%", color, compact=True),
        "rgb": list(color),
    }
    return {
        "frame": hud.frame(image, (4, 568, 138, 763), hud.GREEN_OUTLINE),
        "flag": hq.bounds(image, (16, 579, 47, 612), hud.FLAG),
        "portrait": spatial.measure_bounds(image, (45, 575, 117, 633),
                                           lambda p: p not in create.ICON_BACKGROUND),
        **{name: landing.caption(image, ocr, pixels, box, caption, hud.GREEN_TEXT, compact=True)
           for name, caption, box in lines},
        "damage": damage,
    }


def observe(image, ocr, menu_ocr, step):
    if step["view"] == "data" and "raw" in step:
        paint = {"data": damage_data(image, ocr, step["raw"], step.get("draft", False))}
    elif "percent" in step and step["percent"]:
        if not all(image.getpixel((4, y)) == create.ROOT_MENU_BORDER for y in range(349, 511)):
            raise vision.VisionError("Original Damage Data did not return to the open map")
        paint = {"menu_open": True, "unit": damaged_scout(image, ocr, step["percent"]),
                 "stack": create.occupants(image, ocr, create.SCOUT, False),
                 "flag_bars": flag_bars(image, step["percent"])}
    else:
        point = edit.read_view(image, ocr, menu_ocr, step)
        if "percent" in step:
            if any(pixel in (YELLOW, RED) for pixel in image.crop((74, 707, 115, 724)).getdata()):
                raise vision.VisionError("Original restored Scout still shows colored damage")
            point["paint"]["unit"]["damage"] = None
            point["paint"]["flag_bars"] = flag_bars(image, 0)
        return point
    private = {"tile": create.tile_view(image, ocr)}
    if "percent" in step:
        private["map_anchor"] = create.map_anchor(image, ocr)
    paint["year"] = landing.caption(image, ocr, pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                   hud.TEAL_TEXT, compact=True)
    paint["energy"], private["reserves"] = hq.map_reserves(image, ocr)
    return {"paint": paint, "private": private}


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Damage edit differs from the accepted original landing")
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
            raise ProtocolError(f"Classic Damage edit changed treasury at {step['id']}")
        if "tile" in details and details["tile"]["coordinates"] != opening["tile"]["coordinates"]:
            raise ProtocolError(f"Classic Damage edit changed the selected tile at {step['id']}")
        if "map_anchor" in details and (details["tile"] != opening["tile"] or details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Classic Damage edit changed exposed tile or base paint at {step['id']}")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    prefix_count = config["vehicle_edit_prefix_checkpoints"]
    if trace[1:1 + prefix_count] != accepted["trace"][:prefix_count]:
        raise ProtocolError("Classic Damage edit differs from the prior original Edit Unit and zero Data trace")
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
        raise ProtocolError("Expected the declared classic Damage Data case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(UNIT_EVIDENCE), read_json(edit.CASES))[config["vehicle_edit_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-edit-damage-", dir=args.artifacts))
    print(f"Private original Damage Data frames: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("Classic Damage Data recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
