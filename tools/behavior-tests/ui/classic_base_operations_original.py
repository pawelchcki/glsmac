#!/usr/bin/env python3
"""Observe classic original Base Operations tabs, selection, and city navigation."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import base_operations_locations_original as layout
from ui import classic_city_production_locations_original as city
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import ingame_menu_locations_original as menu
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-base-operations.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
BLUE = (104, 140, 196)
GREEN = (88, 140, 44)
FRAME = {(49, 78, 44), (35, 59, 34)}
NAME = "GAIA'S LANDING"
GOVERNOR_BUTTONS = ("SELECT ALL", "SET TO EXPLORE", "SET TO DISCOVER", "SET TO BUILD",
                    "SET TO CONQUER", "ADVANCED SETTINGS", "TURN GOVERNOR OFF")
BEST_BASES = ("MINERALS:", "NUTRIENT:", "ENERGY RESERVES:", "LAB OUTPUT:", "PSYCH OUTPUT:",
              "POPULATION:", "GARRISON:", "INFRASTRUCTURE:")


def fingerprint():
    digest = hashlib.sha256(hq.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX, Path(layout.__file__), Path(city.__file__),
                 Path(city.city.__file__), Path(city.picker.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def row_paint(image, ocr, tab, selected):
    row_selected = layout.SELECTED_GREEN in set(image.crop((192, 58, 831, 61)).getdata())
    if row_selected is not selected:
        raise vision.VisionError("Classic Base Operations row selection differs")
    if BLUE in set(image.crop((237, 103, 388, 488)).getdata()):
        raise vision.VisionError("Classic Base Operations has another city row in this opening")
    result = {
        "outline_bounds": hq.bounds(image, layout.ROW_REGION, {layout.SELECTED_GREEN if selected else layout.ROW_EDGE}),
        "selected": selected,
        "city": hq.text(image, ocr, (236, 61, 402, 76), {BLUE}, NAME),
        "city_icon": spatial.measure_bounds(image, (194, 62, 231, 96),
                                           lambda pixel: pixel not in layout.ROW_BACKGROUND),
    }
    production = None
    if tab == "production":
        result["project"] = hq.text(image, ocr, (488, 68, 570, 91), {layout.TEXT_GOLD}, "FORMERS")
        result["project_icon"] = spatial.measure_bounds(image, (437, 64, 487, 96),
                                                        lambda pixel: pixel not in layout.ROW_BACKGROUND)
        status, stock_bounds = hq.lab.text_from_palette(image, ocr, (720, 69, 775, 89),
                                                       {layout.TEXT_GREEN}, (3, 4, 5))
        values = re.fullmatch(r"\((\d+)/(\d+)\)", status)
        if not values or int(values[2]) != 20:
            raise vision.VisionError(f"Classic Base Operations unreadable or unexpected project status: {status!r}")
        result["project_cost"] = int(values[2])
        result["turns_label"] = hq.text(image, ocr, (775, 69, 816, 89), {layout.TEXT_GREEN}, "TURNS:")
        forecast_bounds = hq.bounds(image, (816, 69, 830, 89), {layout.TEXT_GREEN})
        forecast_ink = bytes(pixel == layout.TEXT_GREEN for pixel in image.crop(forecast_bounds).getdata())
        production = {"stock": int(values[1]), "cost": int(values[2]), "stock_paint": stock_bounds,
                      "turn_forecast_paint": forecast_bounds, "turn_forecast_sha256": hashlib.sha256(forecast_ink).hexdigest()}
    elif tab == "citizens":
        result["citizen_portrait"] = hq.bounds(image, (788, 60, 829, 98), {(224, 192, 96)})
    else:
        result["garrison_sprite"] = spatial.measure_bounds(image, (788, 61, 829, 98),
                                                           lambda pixel: pixel not in layout.ROW_BACKGROUND)
    return result, production


def lower_tabs(image, ocr, active):
    controls = []
    for identity, left, right, anchor in (("governor", 10, 124, 18), ("best-bases", 124, 240, 132)):
        control = layout.control_geometry(image, ocr, identity, "tab", (left, 573, right, 598))
        selected = image.getpixel((anchor, 578)) in layout.ACTIVE_FILL
        if selected != (identity == active) or control["label"]["text"] != identity.upper().replace("-", " "):
            raise vision.VisionError("Classic Base Operations lower tab or focus differs")
        controls.append(control)
    if active == "governor":
        choices = []
        for index, label in enumerate(GOVERNOR_BUTTONS):
            top = 602 + 22 * index
            control = layout.control_geometry(image, ocr, label.lower().replace(" ", "-"), "button",
                                              (10, top - 1, 239, top + 21))
            if control["label"]["text"] != label:
                raise vision.VisionError("Classic Governor button differs from the recorded stock layout")
            choices.append(control)
        return {"tabs": controls, "governor_buttons": choices, "best_bases": []}

    ranks = []
    for index, label in enumerate(BEST_BASES):
        top = 604 + 17 * index
        left = hq.text(image, ocr, (11, top, 144, top + 16), {GREEN}, label)
        right = hq.text(image, ocr, (145, top, 239, top + 16), {GREEN}, NAME)
        ranks.append({"category": left, "base": right})
    return {"tabs": controls, "governor_buttons": [], "best_bases": ranks}


def campaign_footer(image, ocr):
    energy_label, reserves = hq.map_reserves(image, ocr)
    return {
        "frame": hud.frame(image, (784, 724, 902, 760), hud.DARK_OUTLINE),
        "year": hq.text(image, ocr, (784, 726, 900, 741), {hud.TEAL_TEXT}, "MISSION YEAR 2101"),
        "energy": energy_label,
        "globe": hq.bounds(image, (900, 722, 961, 761), {(92, 124, 188), (120, 164, 212)}),
        "map_display": hq.bounds(image, (957, 722, 1024, 765), {(53, 61, 115)}),
    }, reserves


def report(image, ocr, step):
    tab, lower, selected = step["tab"], step["lower_tab"], step["selected"]
    title = hq.text(image, ocr, (400, 6, 650, 28), {BLUE}, "GAIAN BASE OPERATIONS")
    controls = [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS]
    if [value["label"]["text"] for value in controls] != [entry[0].upper() for entry in layout.CONTROLS]:
        raise vision.VisionError("Classic Base Operations report labels differ")
    if [value["id"] for value in controls if value.get("selected")] != [tab]:
        raise vision.VisionError("Classic Base Operations main tab selection differs")
    panes = {name: hq.bounds(image, region, {color}) for name, (region, color) in layout.PANES.items()}
    row, production = row_paint(image, ocr, tab, selected)
    side = lower_tabs(image, ocr, lower)
    locator_region = (784, 598, 1014, 721)
    has_outline = (255, 255, 255) in set(image.crop(locator_region).getdata())
    if has_outline is not step["locator_outline"]:
        raise vision.VisionError("Classic Base Locator outline differs")
    locator_outline = hq.bounds(image, locator_region, {(255, 255, 255)}) if has_outline else None
    terrain_paint = spatial.measure_bounds(
        image, (787, 597, 1014, 718), lambda color: color[0] > color[1] > color[2] and color[0] < 150,
    )
    reserve_text, reserve_bounds = hq.lab.text_from_palette(image, ocr, (479, 601, 638, 621), {GREEN}, (3, 4, 5))
    reserve = re.fullmatch(r"ENER[GS]Y RESERVES:\s*(\d+)", reserve_text)
    if not reserve:
        raise vision.VisionError(f"Classic Base Operations treasury is unreadable: {reserve_text!r}")
    footer, campaign_energy = campaign_footer(image, ocr)
    if campaign_energy["amount"] != int(reserve[1]):
        raise vision.VisionError("Classic Base Operations report and footer energy values differ")
    paint = {
        "title": title, "panes": panes, "controls": controls, "row": row,
        "lower_panel": {
            **side,
            "frame": hq.bounds(image, (4, 568, 243, 762), FRAME),
        },
        "base_locator": {
            "title": hq.text(image, ocr, (820, 572, 983, 594), {BLUE}, "BASE LOCATOR"),
            "frame": hq.bounds(image, (780, 567, 1019, 722), FRAME),
            "map_frame": hq.bounds(image, (780, 595, 1020, 723), {hud.GREEN_OUTLINE}),
            "selection_outline": has_outline,
        },
        "summary": {
            "title": hq.text(image, ocr, (405, 580, 693, 603), {BLUE}, "GAIAN BASE OPERATIONS, M.Y. 2101",
                             scales=(5, 6, 7)),
            "frame": hq.bounds(image, (264, 578, 762, 682), FRAME),
            "reserves_label": hq.text(image, ocr, (479, 601, 597, 621), {GREEN}, "ENERGY RESERVES:",
                                      alternate="ENERSY RESERVES:"),
            "faction_emblem": spatial.measure_bounds(image, (277, 594, 346, 661),
                                                     lambda pixel: pixel not in {(0, 0, 0), (13, 23, 36)}),
        },
        "campaign_footer": footer,
        "report_icons": hq.report_icons(image, 2),
    }
    return paint, {"treasury": {"amount": int(reserve[1]), "bounds": reserve_bounds},
                   "production": production, "locator_outline": locator_outline,
                   "terrain_paint": terrain_paint}


def view(image, ocr, menu_ocr, step):
    kind = step["view"]
    if kind == "hq":
        panel = menu.observe(image, menu_ocr)
        if not panel["child"] or panel["child"]["parent_index"] != 1:
            raise vision.VisionError("Classic Headquarters cascade has not appeared")
        if not any(row.get("label") == "BASE OPERATIONS STATUS..." for row in panel["child"]["rows"]):
            raise vision.VisionError("Classic Headquarters Base Operations command is missing")
        return {"paint": panel}
    if kind == "report":
        paint, quantities = report(image, ocr, step)
        return {"paint": paint, "private_quantities": quantities}
    if kind in ("city-tour", "city"):
        return {"paint": city.city_view(image, ocr, tour=kind == "city-tour")}
    label, reserves = hq.map_reserves(image, ocr)
    return {"paint": landing.read_map(image, ocr, pixels, hud), "energy": label, "private_reserves": reserves}


def dispatch(driver, step):
    if "key" in step:
        driver.key(step["key"])
    if "double" in step:
        subprocess.run(["xdotool", "mousemove", *map(str, step["double"]), "sleep", ".20",
                        "click", "--repeat", "2", "--delay", "140", "1", "sleep", ".20", "mousemove", "10", "10"],
                       env=driver.env, check=True, timeout=10)
    for xy in step.get("clicks", []):
        driver.click(*xy)
        if len(step["clicks"]) > 1:
            time.sleep(.35)


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = json.loads(json.dumps(landing.capture(driver, ocr, folder, pixels, hud)))
    if prefix != expected_prefix:
        raise ProtocolError("Classic Base Operations did not reproduce the accepted landing prefix")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        opening_energy, initial_reserves = hq.map_reserves(file.convert("RGB"), ocr)
    trace = []
    quantities = {}
    final_reserves = None
    for step in config["steps"]:
        dispatch(driver, step)
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: view(image, ocr, menu_ocr, step))
        if "private_quantities" in point:
            quantities[step["id"]] = point.pop("private_quantities")
        if "private_reserves" in point:
            final_reserves = point.pop("private_reserves")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-report-values.json").write_text(json.dumps(quantities, indent=2) + "\n")
    baseline = quantities["production-open"]["production"]
    if any(value["production"] not in (None, baseline) for value in quantities.values()):
        raise ProtocolError("Classic Base Operations navigation changed the displayed project progress")
    located = quantities["locate-city"]["locator_outline"]
    if any(value["locator_outline"] not in (None, located) for value in quantities.values()):
        raise ProtocolError("Classic Base Operations navigation moved the visible Base Locator outline")
    if (final_reserves != initial_reserves or
            any(value["treasury"]["amount"] != initial_reserves["amount"] for value in quantities.values())):
        raise ProtocolError("Classic Base Operations and map reserve readbacks differ")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE,
            "prefix": prefix, "trace": trace, "opening_energy": opening_energy,
            "preserved": {"production_progress": True, "treasury": True, "locator_position": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Base Operations case")
    case, = request["cases"]
    expected_prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[case["input"]["prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-baseops-", dir=args.artifacts))
    print(f"Private classic Base Operations frames: {folder}", file=sys.stderr, flush=True)
    ocr = vision.MenuVision()
    menu_ocr = menu.glyphs.IngameMenuVision()
    try:
        driver = landing.classic.ClassicDriver(args.assets, args.wine, folder)
        try:
            result = capture(driver, ocr, menu_ocr, folder, case["input"], expected_prefix)
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
        menu_ocr.close()
    if initial != fingerprint():
        raise ProtocolError("Classic Base Operations recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
