#!/usr/bin/env python3
"""Trace the original Classic city Scrap and Recycle flow after editor deactivation."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_scenario_base_facilities_original as facilities
from ui import classic_scenario_base_minerals_original as minerals
from ui import classic_scenario_base_population_original as base


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-sell-facility.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-scenario-base-facilities.json"
TANKS = "RECYCLING TANKS"
ART_BACKGROUND = {(0, 0, 0), (13, 23, 36), (12, 12, 16), base.edit.editor.OUTLINE}


def fingerprint():
    digest = hashlib.sha256(facilities.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def dialog_rows(image, ocr, labels, first, pitch, focus):
    rows = []
    editor = base.edit.editor
    for index, label in enumerate(labels):
        top = first + pitch * index
        selected = image.getpixel((792, top + 7)) in editor.SELECTED
        if selected != (index == focus):
            raise base.vision.VisionError(f"Classic Scrap dialog selection differs at {label}")
        rows.append({
            "label": base.hq.text(image, ocr, (184, top + 2, 836, top + 19), {base.edit.BLACK}, label),
            "bounds": base.hq.bounds(image, (181, top, 841, top + 20), editor.SELECTED if selected else editor.NORMAL),
            "selected": selected,
        })
    return rows


def sale_dialog(image, ocr, step):
    view = step["view"]
    editor = base.edit.editor
    title = "OPERATIONS DIRECTOR"
    if view == "facility-menu":
        name = step.get("facility", TANKS)
        title = f"FACILITY {name}"
        title_box, art_top, body_bottom, ok_top = (174, 243, 851, 270), 273, 373, 501
        options = ("NEVER MIND.", "CONSULT DATALINKS.", "SCRAP AND RECYCLE.", f"SCRAP AND RECYCLE {name} AT ALL BASES.")
        rows = dialog_rows(image, ocr, options, 399, 22, step.get("focus", 0))
        lines = []
    elif view == "scrap-confirm":
        title_box, art_top, body_bottom, ok_top = (174, 264, 851, 291), 294, 342, 479
        rows = dialog_rows(image, ocr, ("NEVER MIND.", "SCRAP AND RECYCLE."), 427, 21, step.get("focus", 0))
        first = "IF SCRAPPED AND RECYCLED, THE RECYCLING TANKS WOULD INCREASE OUR"
        lines = [
            base.hq.text(image, ocr, (385, 297, 847, 316), {editor.BLUE}, first, alternate=f"L{first[1:]}"),
            base.hq.text(image, ocr, (385, 317, 847, 336), {editor.BLUE}, "ENERGY RESERVES BY 20 CREDITS."),
        ]
    else:
        title_box, art_top, body_bottom, ok_top = (174, 289, 851, 317), 319, 350, 454
        rows = []
        lines = [
            base.hq.text(image, ocr, (385, 322, 847, 341), {editor.BLUE},
                         "ONLY ONE BASE FACILITY PER TURN CAN BE SCRAPPED AND RECYCLED."),
        ]
    data = {
        "title": editor.label(image, ocr, (370, title_box[1] + 3, 654, title_box[3] - 2), title),
        "title_frame": base.hq.bounds(image, title_box, {editor.OUTLINE}),
        "illustration": base.spatial.measure_bounds(image, (178, art_top, 378, art_top + 120),
                                                     lambda pixel: pixel not in ART_BACKGROUND),
        "body_frame": base.hq.bounds(image, (380, art_top, 849, body_bottom), {editor.OUTLINE}),
        "lines": lines,
        "choices": rows,
        "ok": editor.button(image, ocr, (179, ok_top - 2, 842, ok_top + 23),
                            (484, ok_top + 2, 540, ok_top + 19), "OK"),
    }
    if view == "scrap-confirm":
        data["offered_energy"] = 20
    return data


def normal_city(image, ocr, menu_ocr, step):
    result = base.observe(image, ocr, menu_ocr, {**step, "view": "city", "active": False})
    if {(103, 91, 181), (28, 80, 99)} & set(image.crop((718, 295, 842, 318)).getdata()):
        raise base.vision.VisionError("Original city has the scenario Edit Base control during normal scrap")
    labels, amounts = facilities.city_intakes(image, ocr)
    paint, private = result["paint"], result["private"]
    paint["facilities"] = facilities.facility_list(image, ocr, step["installed"])
    paint["intakes"] = labels
    paint["stock_grid"] = minerals.stock_grid(image, 12)
    paint["editor_available"] = False
    amount = private["reserves"]
    energy = base.hq.text(image, ocr, (181, 472, 249, 486), base.home.CITY_STATUS, f"ENERGY: {amount}",
                          alternate=f"ENEROY: {amount}")
    paint["reserves"] = {**energy, "amount": amount}
    private["reserve_glyph"] = energy
    private["intakes"] = amounts
    return result


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    if view in ("facility-menu", "scrap-confirm", "scrap-limit"):
        paint = {
            "dialog": sale_dialog(image, ocr, step),
            "facilities": facilities.facility_list(image, ocr, step["installed"]),
            "stock_grid": minerals.stock_grid(image, 12),
        }
        return {"paint": paint, "private": {}}
    if view == "normal-city":
        return normal_city(image, ocr, menu_ocr, step)
    result = facilities.observe(image, ocr, menu_ocr, step)
    if view == "map" and "balance_delta" in step:
        result["paint"]["reserves"] = result["private"]["reserves"]
    return result


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic facility sale differs from the prior original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {
            "tile": base.create.tile_view(image, ocr), "reserves": base.hq.map_reserves(image, ocr)[1]["amount"],
            "map_anchor": minerals.starting_base_anchor(image, ocr),
        }
    trace, private = [], {}
    for step in config["steps"]:
        base.moves.execute(driver, step["actions"])
        if "move" in step:
            subprocess.run(["xdotool", "mousemove", *map(str, step["move"])], env=driver.env, check=True, timeout=10)
        identity = step["id"]
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                     lambda image: observe(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[identity] = details
        if "reserves" in details:
            reserve = details["reserves"]
            amount = reserve["amount"] if isinstance(reserve, dict) else reserve
            change = amount - opening["reserves"]
            if change != step.get("balance_delta", 0):
                raise ProtocolError(f"Original Scrap route treasury differs at {identity}")
            if "reserves" in point["paint"]:
                glyph = point["paint"]["reserves"]
                point["paint"]["reserves"] = {"bounds": glyph["bounds"], "change_from_opening": change}
        if "tile" in details and (details["tile"] != opening["tile"] or details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Original Scrap route changed the selected tile or base location at {identity}")
        if "intake_delta" in step:
            initial = private["editor-city"]["intakes"]
            for resource, label in point["paint"]["intakes"].items():
                delta = details["intakes"][resource]["amount"] - initial[resource]["amount"]
                if delta != step["intake_delta"]:
                    raise ProtocolError(f"Original city intake delta is {delta} for {resource} at {identity}")
                point["paint"]["intakes"][resource] = {"label": label, "change_from_start": delta}
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    if trace[:15] != accepted["trace"][:15]:
        raise ProtocolError("Classic Scrap fixture differs from the prior original Recycling Tanks installation")
    (folder / "private-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {
        "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
        "preserved": {"selected_tile": True, "map_base_anchor": True},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic facility sale case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(PREFIX), read_json(facilities.CASES))[config["installation_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-sell-facility-", dir=args.artifacts))
    print(f"Private original facility sale frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        menu_ocr = base.edit.menus.glyphs.IngameMenuVision()
        close.callback(menu_ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        result = capture(driver, ocr, menu_ocr, folder, config, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic facility sale recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
