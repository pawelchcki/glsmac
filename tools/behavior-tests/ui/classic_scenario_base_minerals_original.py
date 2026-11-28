#!/usr/bin/env python3
"""Record original Classic base mineral edits through the editor, city and Base Operations."""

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
from ui import classic_base_operations_original as operations
from ui import classic_scenario_base_population_original as base


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-base-minerals.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-scenario-base-population.json"
STOCK_COLORS = (base.MENU_TEXT, (231, 235, 231))
CELL_COLORS = {*STOCK_COLORS, (120, 164, 212), (92, 124, 188), (53, 61, 115)}
FRAME = {base.edit.editor.OUTLINE}


def fingerprint():
    digest = hashlib.sha256((base.fingerprint() + operations.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def stock_grid(image, expected):
    cells = []
    for row, (top, sample) in enumerate(((659, 663), (691, 700))):
        for col in range(10):
            left = 17 + 11 * col
            filled = image.getpixel((left + 5, sample)) == STOCK_COLORS[row]
            bounds = base.hq.bounds(image, (left, top, left + 11, top + 31), CELL_COLORS)
            cells.append({"index": row * 10 + col + 1, "bounds": bounds, "filled": filled})
    observed = [cell["index"] for cell in cells if cell["filled"]]
    if observed != list(range(1, expected + 1)):
        raise base.vision.VisionError(f"Original mineral grid light cells differ for stock {expected}")
    return {"stock": len(observed), "cells": cells}


def mineral_field(image, ocr, raw, draft):
    selected = image.getpixel((252, 371)) == base.edit.DATA_SELECTION
    if selected == draft:
        raise base.vision.VisionError("Original Minerals input focus differs")
    ink = base.edit.BLACK if selected else base.edit.LIGHT
    field_box = (252, 374, 268, 386)
    actual = base.pixels.text(image, field_box, ink, ocr, compact=True)
    if actual != raw:
        raise base.vision.VisionError(f"Original Minerals field reads {actual!r}, expected {raw!r}")
    return {
        "title": base.edit.editor.label(image, ocr, (389, 337, 629, 359), "SET MINERALS ACCUMULATED"),
        "title_frame": base.hq.bounds(image, (175, 333, 849, 359), FRAME),
        "field_frame": base.hq.bounds(image, (178, 365, 843, 399), FRAME),
        "label": base.hq.text(image, ocr, (183, 372, 251, 389), {base.edit.LIGHT, base.MENU_TEXT}, "MINERALS:"),
        "value": int(actual),
        "value_bounds": base.hq.bounds(image, field_box, {ink}),
        "selection": base.hq.bounds(image, (251, 366, 276, 396), {base.edit.DATA_SELECTION}) if selected else None,
        "buttons": {
            "ok": base.edit.editor.button(image, ocr, (177, 407, 510, 434), (315, 411, 375, 429), "OK"),
            "cancel": base.edit.editor.button(image, ocr, (512, 407, 844, 434), (628, 411, 724, 429), "CANCEL"),
        },
    }


def production_report(image, ocr, expected):
    has_outline = (255, 255, 255) in set(image.crop((784, 598, 1014, 721)).getdata())
    guards = {"tab": "production", "lower_tab": "governor", "selected": False, "locator_outline": has_outline}
    paint, readback = operations.report(image, ocr, guards)
    paint["base_locator"].pop("selection_outline")
    production = readback["production"]
    if production["stock"] != expected:
        raise base.vision.VisionError(f"Original Base Operations read {production['stock']} minerals instead of {expected}")
    ink = {operations.layout.TEXT_GREEN}
    amount, bounds = base.hq.lab.text_from_palette(image, ocr, (816, 69, 830, 89), ink, (4, 5, 6))
    if not amount.isdecimal() or (expected == 19 and amount != "1"):
        raise base.vision.VisionError(f"Original Base Operations turn estimate differs: {amount!r}")
    paint["project_stock"] = {"amount": production["stock"], "cost": production["cost"],
                              "bounds": production["stock_paint"]}
    if expected == 19:
        paint["turn_estimate"] = {"amount": int(amount), "bounds": bounds}
    readback["turn_estimate"] = {"amount": int(amount), "bounds": bounds}
    readback["locator_outline_visible"] = has_outline
    readback["reserves"] = readback["treasury"]["amount"]
    return {"paint": paint, "private": readback}


def starting_base_anchor(image, ocr):
    color = base.create.MAP_LABEL
    left, top, right, bottom = base.hq.bounds(image, (307, 8, 767, 510), {color})
    caption = base.landing.caption(image, ocr, base.pixels, (left - 3, top - 1, right + 3, top + 12),
                                   base.create.COLONY, color, compact=True)
    production = base.hq.text(image, ocr, (left - 3, top + 12, right + 3, bottom + 1), {color},
                              "(GOV. FORMERS)", alternate="(GOV: FORMERS)")
    marker = base.hq.bounds(image, (left - 12, max(0, top - 82), left + 6, top - 23), base.hud.FLAG)
    return {"caption": caption, "production": production, "base_marker": marker}


def map_readback(image, ocr):
    if all(image.getpixel((4, y)) == base.create.ROOT_MENU_BORDER for y in range(349, 511)):
        raise base.vision.VisionError("Original map menu has not closed after the mineral route")
    paint = {"menu_open": False, **base.edit.scout(image, ocr, "VERY GREEN (+)")}
    anchor = starting_base_anchor(image, ocr)
    private = {"tile": base.create.tile_view(image, ocr), "map_anchor": anchor,
               "scout_portrait": paint["unit"].pop("portrait")}
    private["map_population"] = base.population_badge(image, ocr, anchor["base_marker"], 1)
    paint["map_population"] = base.caption_relative_badge(private["map_population"], anchor["caption"])
    paint["stack_population"] = base.population_badge(image, ocr, (141, 703, 161, 727), 1)
    paint["year"] = base.landing.caption(image, ocr, base.pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                          base.hud.TEAL_TEXT, compact=True)
    paint["energy"], private["reserves"] = base.hq.map_reserves(image, ocr)
    return {"paint": paint, "private": private}


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    if view == "map":
        return map_readback(image, ocr)
    if view == "production-report":
        return production_report(image, ocr, step["stock"])
    if view == "minerals":
        expected = step["stock"]
        paint = {
            "editor": mineral_field(image, ocr, step["field"], step.get("draft", False)),
            "grid": stock_grid(image, expected), "year": base.city_year(image, ocr),
            "project": base.city.glyph(image, ocr, (20, 640, 128, 657), (53, 61, 115), "FORMERS"),
            "population": base.population_badge(image, ocr, (460, 145, 482, 169), 1),
            "inhabitants": base.citizen_portraits(image, 1),
        }
        reserves = base.home.city_guards(image, ocr)["city_reserves"]
        return {"paint": paint, "private": {"reserves": reserves}}
    result = base.observe(image, ocr, menu_ocr, step)
    if view == "city" and "stock" in step:
        stock = step["stock"]
        result["paint"]["grid"] = stock_grid(image, stock)
        estimate = result["private"]["production"]["turn_estimate"]
        if stock == 19:
            if estimate["amount"] != 1:
                raise base.vision.VisionError("Original city forecast did not show one remaining turn")
            result["paint"]["turn_estimate"] = estimate
    return result


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic mineral edit differs from the prior original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        opening_image = file.convert("RGB")
    opening = {
        "tile": base.create.tile_view(opening_image, ocr),
        "reserves": base.hq.map_reserves(opening_image, ocr)[1]["amount"],
        "map_anchor": starting_base_anchor(opening_image, ocr),
    }
    trace, private = [], {}
    for step in config["steps"]:
        base.moves.execute(driver, step["actions"])
        identity = step["id"]
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                     lambda image: observe(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[identity] = details
        reserves = details["reserves"]
        if (reserves["amount"] if isinstance(reserves, dict) else reserves) != opening["reserves"]:
            raise ProtocolError(f"Original Mineral edit changed treasury at {identity}")
        if "tile" in details and (details["tile"] != opening["tile"] or details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Original Mineral edit changed the selected tile or base location at {identity}")
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    if trace[:9] != accepted["trace"][:9]:
        raise ProtocolError("Classic mineral edit differs from prior first-city and editor original observations")
    economy = private["editor-city"]["production"]
    for step in config["steps"]:
        if step["view"] != "city":
            continue
        detail = private[step["id"]]["production"]
        if detail["mineral_intake"] != economy["mineral_intake"]:
            raise ProtocolError(f"Original Mineral edit changed mineral intake at {step['id']}")
        if step.get("stock", 12) == 12 and detail["turn_estimate"] != economy["turn_estimate"]:
            raise ProtocolError(f"Original Mineral edit did not preserve or restore the prior city forecast at {step['id']}")
    for identity, city_point in (("report-increased", "minerals-increased"), ("report-restored", "minerals-restored")):
        report_forecast = private[identity]["turn_estimate"]["amount"]
        if report_forecast != private[city_point]["production"]["turn_estimate"]["amount"]:
            raise ProtocolError(f"Original city and Base Operations turn forecasts disagree at {identity}")
    (folder / "private-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {
        "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
        "preserved": {"selected_tile": True, "map_base_anchor": True, "treasury": True, "city_mineral_intake": True},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic mineral stock edit case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(PREFIX), read_json(base.CASES))[config["city_editor_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-base-minerals-", dir=args.artifacts))
    print(f"Private original mineral stock frames: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("Classic mineral recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
