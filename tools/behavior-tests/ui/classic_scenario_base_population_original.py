#!/usr/bin/env python3
"""Measure reversible Classic Scenario Editor base population edits through the city and map."""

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
from ui import classic_city_production_locations_original as city
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import classic_scenario_create_unit_original as create
from ui import classic_scenario_edit_home_original as home
from ui import classic_scenario_edit_moves_original as moves
from ui import classic_scenario_edit_unit_original as edit
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-base-population.json"
CITY_EVIDENCE = DIRECTORY / "observations/smac-gog-classic-city-production-locations.json"
UNIT_EVIDENCE = DIRECTORY / "observations/smac-gog-classic-scenario-edit-unit.json"
MENU_TEXT = (176, 212, 235)
MENU_FACE = {(103, 91, 181), (28, 80, 99)}
MENU_RULE = (9, 0, 0)
POPULATION_GREEN = (0, 235, 0)
CITIZEN_FACE = (224, 192, 96)
FOOD = (116, 156, 56)
MINERALS = (144, 184, 228)
TURNS = (68, 100, 160)
MENU_ROWS = (
    "INCREASE BASE POPULATION", "DECREASE BASE POPULATION", None,
    "COPY BASE FACILITIES (FROM ANOTHER BASE)", "COPY BASE FACILITIES (TO ANOTHER BASE)",
    "CLEAR ALL FACILITIES", "ADD ALL AVAILABLE FACILITIES", None, "MARK BASE AS OBJECTIVE", None,
    "EDIT BASE FACILITIES", "EDIT SECRET PROJECTS", None, "EDIT MINERALS", "EDIT NUTRIENT", None,
    "CHANGE OWNER", "CHANGE FORMER OWNER", "DELETE BASE",
)


def fingerprint():
    digest = hashlib.sha256(home.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, CITY_EVIDENCE, UNIT_EVIDENCE, Path(moves.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def population_badge(image, ocr, box, expected):
    bounds = hq.bounds(image, box, {POPULATION_GREEN})
    x1, y1, x2, y2 = bounds
    digit = hq.text(image, ocr, (x1 + 1, y1 + 1, x2 - 1, y2 - 1), {edit.BLACK}, str(expected),
                    scales=(4, 5, 6))
    return {"population": int(digit["label"]), "bounds": bounds, "digit": digit}


def caption_relative_badge(badge, caption):
    x, y = caption["bounds"][:2]
    digit = badge["digit"]

    def relative(bounds):
        return [value - offset for value, offset in zip(bounds, (x, y, x, y), strict=True)]

    return {
        "population": badge["population"], "space": "base-caption-top-left-pixels", "bounds": relative(badge["bounds"]),
        "digit": {"label": digit["label"], "bounds": relative(digit["bounds"])},
    }


def citizen_portraits(image, expected):
    portraits = []
    for left in range(267, 700, 48):
        box = (left, 627, min(left + 43, 706), 678)
        if CITIZEN_FACE in set(image.crop(box).getdata()):
            portraits.append({"bounds": hq.bounds(image, box, {CITIZEN_FACE})})
    if len(portraits) != expected:
        raise vision.VisionError(f"Original inhabitants panel has {len(portraits)} portraits, expected {expected}")
    return portraits


def population_menu(image, ocr):
    rows = []
    for index, label in enumerate(MENU_ROWS):
        y = 308 + 20 * index
        bounds = hq.bounds(image, (488, y, 781, y + 20), MENU_FACE)
        if label is None:
            rows.append({"separator": hq.bounds(image, (488, y, 781, y + 20), {MENU_RULE}), "bounds": bounds})
            continue
        clipped = (496, y + 2, 748 if index < 2 else 780, y + 20)
        alternate = label.replace(")", "}") if index in (3, 4) else None
        row = {"label": label, "glyph": hq.text(image, ocr, clipped, {MENU_TEXT}, label, alternate), "bounds": bounds}
        if index < 2:
            glyph = "+" if index == 0 else "-"
            hq.text(image, ocr, (496, y + 2, 780, y + 20), {MENU_TEXT}, f"{label} {glyph}")
            row["shortcut"] = {"label": glyph, "bounds": hq.bounds(image, (748, y + 2, 780, y + 20), {MENU_TEXT})}
        rows.append(row)
    return {"bounds": hq.bounds(image, (488, 308, 781, 690), MENU_FACE), "rows": rows}


def city_year(image, ocr):
    return hq.text(image, ocr, (180, 453, 251, 471), home.CITY_STATUS, "M.Y. 2101", "M.¥. 2101")


def city_production_readback(image, ocr):
    mineral_intake, mineral_bounds = hq.lab.text_from_palette(image, ocr, (454, 351, 479, 368),
                                                             {MINERALS}, (3, 4, 5))
    turns, turn_bounds = hq.lab.text_from_palette(image, ocr, (22, 725, 122, 747), {TURNS}, (3, 4, 5))
    match = re.fullmatch(r"TURNS:\s*(\d+)", turns)
    if not re.fullmatch(r"\d{3}", mineral_intake) or not match:
        raise vision.VisionError(f"Original mineral intake and Formers estimate read {mineral_intake!r}, {turns!r}")
    return {
        "mineral_intake": {"amount": int(mineral_intake), "bounds": mineral_bounds},
        "turn_estimate": {"amount": int(match[1]), "bounds": turn_bounds},
    }


def city_state(image, ocr, expected, active):
    if all(image.getpixel((x, 340)) in MENU_FACE for x in (490, 760, 775)):
        raise vision.VisionError("Classic Edit Base menu still overlays the city")
    record = {
        "city": city.city_view(image, ocr), "year": city_year(image, ocr),
        "population": population_badge(image, ocr, (460, 145, 482, 169), expected),
        "inhabitants": citizen_portraits(image, expected),
        "nutrient_consumption": hq.text(image, ocr, (486, 333, 506, 349), {FOOD}, {1: "002", 2: "004"}[expected]),
        "production_grid": hq.bounds(image, (15, 658, 129, 725), {(231, 235, 231), MENU_TEXT, (120, 164, 212), (92, 124, 188)}),
    }
    if active:
        record["edit_base"] = edit.editor.button(image, ocr, (716, 294, 845, 319), (734, 299, 826, 316), "EDIT BASE")
    return record


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    expected = step.get("population", 1)
    if view in ("scenario", "warning"):
        return edit.read_view(image, ocr, menu_ocr, step)
    if view == "city-tour":
        return {"paint": {"city": city.city_view(image, ocr, tour=True)},
                "private": {"reserves": home.city_guards(image, ocr)["city_reserves"]}}
    if view in ("city", "base-menu"):
        if view == "base-menu":
            paint = {
                "menu": population_menu(image, ocr), "year": city_year(image, ocr),
                "population": population_badge(image, ocr, (460, 145, 482, 169), expected),
                "inhabitants": citizen_portraits(image, expected),
            }
            private = {}
        else:
            paint = city_state(image, ocr, expected, step.get("active", False))
            private = {"production": city_production_readback(image, ocr)}
        private["reserves"] = home.city_guards(image, ocr)["city_reserves"]
        return {"paint": paint, "private": private}
    result = edit.read_view(image, ocr, menu_ocr, {"view": "closed-map"})
    paint, private = result["paint"], result["private"]
    private["scout_portrait"] = paint["unit"].pop("portrait")
    anchor = private["map_anchor"]
    private["map_population"] = population_badge(image, ocr, anchor["base_marker"], expected)
    paint["map_population"] = caption_relative_badge(private["map_population"], anchor["caption"])
    paint["stack_population"] = population_badge(image, ocr, (141, 703, 161, 727), expected)
    return result


def capture(driver, ocr, menu_ocr, folder, config, accepted_city, accepted_unit):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(accepted_city["prefix"]):
        raise ProtocolError("Classic base edit differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {
            "tile": create.tile_view(image, ocr), "reserves": hq.map_reserves(image, ocr)[1]["amount"],
            "map_anchor": create.map_anchor(image, ocr),
        }
    trace, private = [], {}
    for step in config["steps"]:
        moves.execute(driver, step["actions"])
        identity = step["id"]
        point = landing.settled(driver, ocr, folder / f"{identity}.png",
                                lambda image: observe(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[identity] = details
        reserves = details["reserves"]
        if (reserves["amount"] if isinstance(reserves, dict) else reserves) != opening["reserves"]:
            raise ProtocolError(f"Original base population edit changed treasury at {identity}")
        if "tile" in details and (details["tile"] != opening["tile"] or details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Original base population edit changed the selected tile or base location at {identity}")
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    if trace[0]["paint"]["city"] != {key: val for key, val in accepted_city["trace"][0]["locations"].items()
                                   if key not in ("space", "size")}:
        raise ProtocolError("Classic base population edit differs from the prior first city Tour")
    if trace[3:7] != accepted_unit["trace"][:4]:
        raise ProtocolError("Classic base population edit differs from the prior editor activation")
    (folder / "private-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {
        "size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
        "preserved": {"selected_tile": True, "map_base_anchor": True, "treasury": True},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic base population case")
    case, = request["cases"]
    config = case["input"]
    accepted_city = validate_observations(read_json(CITY_EVIDENCE), read_json(city.CASES))[config["city_prefix"]]
    accepted_unit = validate_observations(read_json(UNIT_EVIDENCE), read_json(edit.CASES))[config["editor_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-base-population-", dir=args.artifacts))
    print(f"Private original base population frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = vision.MenuVision()
        close.callback(ocr.close)
        menu_ocr = edit.menus.glyphs.IngameMenuVision()
        close.callback(menu_ocr.close)
        driver = landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        result = capture(driver, ocr, menu_ocr, folder, config, accepted_city, accepted_unit)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic base population recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
