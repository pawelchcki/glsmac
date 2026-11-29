#!/usr/bin/env python3
"""Trace an original Classic completion and promotion of a waiting production item."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_governor_turn_original as prior
from ui import classic_queue_template_original as queue


base, governor, operations = prior.base, prior.governor, prior.operations
hq, layout, minerals = base.hq, operations.layout, prior.minerals
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-queue-turn.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-city-governor-turn.json"
SETUP_LENGTH = 25
SCOUT = "SCOUT PATROL"
POD = "COLONY POD"


def fingerprint():
    digest = hashlib.sha256((prior.fingerprint() + queue.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX, prior.CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def pod_mineral_grid(image, expected):
    cells = []
    for row, top in enumerate((660, 681, 702)):
        for column in range(10):
            left = 17 + 11 * column
            color = image.getpixel((left + 5, top + 9))
            if color not in minerals.CELL_COLORS:
                raise base.vision.VisionError("Classic Colony Pod mineral grid has an unreadable cell")
            cells.append({
                "index": row * 10 + column + 1,
                "bounds": hq.bounds(image, (left, top, left + 11, top + 19), minerals.CELL_COLORS),
                "filled": color in minerals.STOCK_COLORS,
            })
    filled = [cell["index"] for cell in cells if cell["filled"]]
    if filled != list(range(1, expected + 1)):
        raise base.vision.VisionError(f"Classic Colony Pod grid expects {expected} stored minerals, sees {filled}")
    return {"amount": len(filled), "cost_cells": len(cells), "cells": cells}


def city(image, ocr, step):
    after = step.get("after_turn", False)
    project = POD if after else SCOUT
    tabs = prior.city_tabs(image, ocr, step["tab"])
    roster, icons = prior.city_roster(image, ocr, after)
    reserves = base.home.city_guards(image, ocr)["city_reserves"]
    details = base.city_production_readback(image, ocr)
    year = "M.Y. 2102" if after else "M.Y. 2101"
    paint = {
        "city": base.city.glyph(image, ocr, (393, 585, 633, 618), base.city.city.TITLE, base.create.COLONY),
        "year": hq.text(image, ocr, (180, 453, 251, 471), base.home.CITY_STATUS, year,
                        alternate=year.replace("Y", "¥")),
        "governor": governor.strip(image, ocr, False, None),
        "tabs": tabs,
        "roster": roster,
        "queue": queue.read_queue(image, ocr, step["waiting"], step.get("focus")),
        "project": hq.text(image, ocr, (20, 640, 128, 657), {(53, 61, 115)}, project,
                           alternate="COLONY POX" if after else None),
        "ok": base.edit.editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
    }
    if step["tab"] == "resource":
        paint["population"] = base.population_badge(image, ocr, (460, 145, 482, 169), 1)
        paint["inhabitants"] = base.citizen_portraits(image, 1)
    if after:
        paint["stock_grid"] = pod_mineral_grid(image, step["stock"])
    else:
        paint["ready"] = hq.text(image, ocr, (22, 725, 122, 747), {base.TURNS}, "TURNS: 0")
        paint["ready_grid_bounds"] = hq.bounds(image, (15, 658, 131, 691), set(minerals.STOCK_COLORS))
        paint["red_grid_bounds"] = hq.bounds(image, (15, 690, 131, 724), governor.RED_GRID)
    if base.edit.editor.NORMAL & set(image.crop((718, 295, 842, 318)).getdata()):
        raise base.vision.VisionError("Classic queue completion city still has the Scenario Editor button")
    return {"paint": paint, "private": {**details, "reserves": reserves, "supported_icons": icons}}


def after_report(image, ocr, expected_stock):
    if image.getpixel((206, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Classic queue completion Base Operations lost its Production tab")
    ink = {layout.TEXT_GREEN}
    ratio, bounds = hq.lab.text_from_palette(image, ocr, (710, 69, 772, 89), ink, (3, 4, 5))
    stock = re.fullmatch(r"\((\d+)/(\d+)\)", ratio)
    if not stock or (int(stock[1]), int(stock[2])) != (expected_stock, 30):
        raise base.vision.VisionError(f"Classic promoted Colony Pod mineral stock differs: {ratio!r}")
    remaining, turn_bounds = hq.lab.text_from_palette(image, ocr, (775, 69, 831, 89), ink, (3, 4, 5))
    turns = re.fullmatch(r"TURNS:\s*(\d+)", remaining)
    if not turns or int(turns[1]) <= 0:
        raise base.vision.VisionError(f"Classic promoted Colony Pod forecast differs: {remaining!r}")
    paint = {
        "title": hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS"),
        "controls": [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS],
        "panes": {label: hq.bounds(image, region, {color}) for label, (region, color) in layout.PANES.items()},
        "governor": operations.lower_tabs(image, ocr, "governor"),
        "row": {
            "bounds": hq.bounds(image, layout.ROW_REGION, {layout.ROW_EDGE}),
            "city": hq.text(image, ocr, (236, 61, 402, 76), {operations.BLUE}, base.create.COLONY),
            "status": hq.text(image, ocr, (235, 82, 385, 98), {operations.BLUE}, "GOVERNOR OFF"),
            "project": hq.text(image, ocr, (487, 69, 574, 89), {operations.GREEN, layout.TEXT_GOLD}, POD,
                               alternate="COLONY POX"),
            "stock": {"amount": int(stock[1]), "cost": int(stock[2]), "bounds": bounds},
        },
        "year": prior.turn.label(image, ocr, (784, 726, 900, 741), "MISSION YEAR 2102",
                                 base.hud.TEAL_TEXT, compact=True),
    }
    return {"paint": paint, "private": {"reserves": hq.map_reserves(image, ocr)[1],
                                       "forecast": int(turns[1]), "forecast_bounds": turn_bounds}}


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    if view == "queue-picker":
        return queue.read_visual(image, ocr, step)
    if view == "queue-city":
        return city(image, ocr, step)
    if view == "queue-report":
        return after_report(image, ocr, step["stock"])
    result = prior.observe(image, ocr, menu_ocr, step, False)
    if step.get("queue_notice"):
        result["paint"]["completion"] = hq.text(
            image, ocr, (290, 584, 485, 603), {base.hud.TEAL_TEXT},
            "GAIA'S LANDING BUILDS SCOUT PATROL.", "GAIA’S LANDING BUILDS SCOUT PATROL.",
        )
        result["paint"]["queue_notice"] = hq.text(
            image, ocr, (485, 584, 744, 603), {base.hud.TEAL_TEXT}, "2 ITEMS LEFT IN PRODUCTION QUEUE.",
        )
    return result


def amount(reserves):
    return reserves["amount"] if isinstance(reserves, dict) else reserves


def capture(driver, ocr, menu_ocr, folder, config, setup, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic queue completion differs from the accepted stock landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening_tile = base.create.tile_view(image, ocr)["coordinates"]
        opening_anchor = governor.map_anchor(image, ocr)
        opening_reserves = hq.map_reserves(image, ocr)[1]["amount"]
    trace, private = [], {}
    for step in (*setup[:SETUP_LENGTH], *config["steps"]):
        identity, view = step["id"], step["view"]
        queue.execute(driver, step["actions"])
        value = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                    lambda image: observe(image, ocr, menu_ocr, step))
        raw = value.pop("private")
        if not step.get("after_turn") and "reserves" in raw and amount(raw["reserves"]) != opening_reserves:
            raise ProtocolError(f"Classic queue completion changed treasury before the turn at {identity}")
        if "tile" in raw:
            anchor = raw.get("anchor", raw.get("map_anchor"))
            if (raw["tile"]["coordinates"] != opening_tile or any(
                anchor[k] != opening_anchor[k] for k in ("caption", "base_marker")
            )):
                raise ProtocolError(f"Classic queue completion moved the selected tile/base at {identity}")
        trace.append({"id": identity, "view": view, **value})
        private[identity] = raw
        if len(trace) <= SETUP_LENGTH and trace[-1] != accepted["trace"][len(trace) - 1]:
            raise ProtocolError(f"Classic queue completion differs from the accepted Scout fixture at {identity}")
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    if private["promoted-city"]["turn_estimate"]["amount"] != private["promoted-report"]["forecast"]:
        raise ProtocolError("Classic queue completion city and report turn forecasts differ")
    (folder / "private-readbacks.json").write_text(json.dumps(private, indent=2) + "\n")
    return {
        "prefix": prefix, "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "trace": trace,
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
        raise ProtocolError("Expected the declared Classic queue turn case")
    case, = request["cases"]
    config = case["input"]
    previous = read_json(prior.CASES)
    setup, = (other["input"]["steps"] for other in previous["cases"] if other["id"] == config["setup_prefix"])
    accepted = validate_observations(read_json(PREFIX), previous)[config["setup_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-queue-turn-", dir=args.artifacts))
    print(f"Private original queue turn frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        menu_ocr = base.edit.menus.glyphs.IngameMenuVision()
        close.callback(menu_ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        result = capture(driver, ocr, menu_ocr, folder, config, setup, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic queue completion recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
