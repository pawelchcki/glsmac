#!/usr/bin/env python3
"""Observe classic Secret Project Reports and Satellite Survey through normal input."""

import argparse
import hashlib
from itertools import groupby
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import base_operations_locations_original as layout
from ui import classic_base_operations_original as baseops
from ui import classic_city_production_locations_original as city
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import ingame_menu_locations_original as menu
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-project-orbital-reports.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
PROJECT_NAME = "THE WEATHER PARADIGM"
CITY_NAME = "GAIA'S LANDING"
SATELLITE_TITLE = "GAIAN SATELLITE SURVEY"
PROJECT_TITLE = "GAIAN SECRET PROJECT REPORTS"
ROW_FIELD = (193, 31, 830, 502)
LOCATOR = (784, 596, 1015, 722)
MARKER_COLORS = {(224, 44, 20), (232, 64, 20)}
WHITE = (255, 255, 255)
ARTWORK = (173, 196, 192)
PROJECT_GLYPHS = {hq.BRIGHT, (255, 0, 0), ARTWORK}
TABS = (
    ("satellite-summary", "tab", (190, 30, 512, 53)),
    ("orbital-attack-view", "tab", (512, 30, 834, 53)),
)


def fingerprint():
    digest = hashlib.sha256(hq.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX, Path(layout.__file__), Path(baseops.__file__),
                 Path(city.__file__), Path(city.city.__file__), Path(city.picker.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def text_lines(image, region, expected):
    left, top, right, bottom = region
    rows = [y for y in range(top, bottom)
            if any(image.getpixel((x, y)) == hq.BLUE for x in range(left, right))]
    lines = []
    for _, adjacent in groupby(enumerate(rows), key=lambda pair: pair[1] - pair[0]):
        group = list(adjacent)
        lines.append(hq.bounds(image, (left, group[0][1], right, group[-1][1] + 1), {hq.BLUE}))
    if len(lines) != expected:
        raise vision.VisionError("Classic report explanatory lines differ")
    return lines


def report_frame(image, ocr, title, report_icon):
    buttons = [layout.control_geometry(image, ocr, name, mode, region)
               for name, mode, region in layout.CONTROLS[-2:]]
    if [item["label"]["text"] for item in buttons] != ["DATALINKS", "CLOSE"]:
        raise vision.VisionError("Classic project/orbital footer differs")
    return {
        "title": hq.text(image, ocr, (385, 6, 641, 29), {hq.BLUE}, title, scales=(4, 5, 6)),
        "panes": {
            "heading": hq.bounds(image, (188, 4, 836, 30), hq.FRAME),
            "main": hq.bounds(image, (188, 29, 837, 505), hq.FRAME),
            "footer": hq.bounds(image, (261, 506, 763, 533), {(49, 78, 44)}),
            "summary": hq.bounds(image, (263, 578, 763, 682), hq.FRAME),
        },
        "buttons": buttons,
        "summary": {
            "title": hq.text(image, ocr, (395, 580, 711, 604), {hq.BLUE}, f"{title}, M.Y. 2101", scales=(4, 5, 6)),
            "faction_emblem": spatial.measure_bounds(image, (277, 594, 346, 661),
                                                     lambda pixel: pixel not in {(0, 0, 0), (13, 23, 36)}),
        },
        "report_icons": hq.report_icons(image, report_icon),
    }


def project_report(image, ocr, stage):
    paint = report_frame(image, ocr, PROJECT_TITLE, 3)
    rows = []
    if stage == "empty":
        remaining = [ROW_FIELD]
    else:
        selected = stage == "selected"
        row_region = (190, 31, 514, 87)
        has_selection = layout.SELECTED_GREEN in set(image.crop(row_region).getdata())
        if has_selection is not selected:
            raise vision.VisionError("Classic Project Reports selection differs")
        rows.append({
            "bounds": hq.bounds(image, row_region, {layout.SELECTED_GREEN if selected else layout.ROW_EDGE}),
            "selected": has_selection,
            "icon": hq.bounds(image, (195, 32, 246, 84), {ARTWORK}),
            "title": hq.text(image, ocr, (246, 35, 417, 49), {hq.BRIGHT}, PROJECT_NAME, scales=(4, 5, 6)),
            "base": hq.text(image, ocr, (246, 49, 417, 64), {hq.BRIGHT}, CITY_NAME, scales=(4, 5, 6)),
            "status": hq.text(image, ocr, (246, 63, 417, 78), {(255, 0, 0)}, "UNDER CONSTRUCTION", scales=(4, 5, 6)),
        })
        remaining = [(514, 31, 830, 86), (193, 86, 830, 502)]
    if any(not PROJECT_GLYPHS.isdisjoint(image.crop(region).getdata()) for region in remaining):
        raise vision.VisionError("Classic Project Reports shows unexpected project rows")
    paint["rows"] = rows
    paint["description"] = {
        "frame": hq.bounds(image, (2, 566, 244, 763), hq.FRAME),
        "title": hq.text(image, ocr, (12, 573, 222, 596), {hq.BLUE}, "PROJECT DESCRIPTION", scales=(4, 5, 6)),
        "lines": text_lines(image, (11, 596, 240, 751), 6 if stage == "selected" else 2),
    }
    outline_pixels = WHITE in set(image.crop(LOCATOR).getdata())
    paint["locator"] = {
        "frame": hq.bounds(image, (780, 567, 1019, 722), hq.FRAME),
        "title": hq.text(image, ocr, (820, 572, 983, 594), {hq.BLUE}, "BASE LOCATOR"),
        "map_frame": hq.bounds(image, (780, 595, 1020, 723), {hud.GREEN_OUTLINE}),
    }
    paint["campaign_footer"], reserves = baseops.campaign_footer(image, ocr)
    if outline_pixels != (stage != "empty"):
        raise vision.VisionError("Classic Project Reports locator viewport outline differs")
    paint["locator"]["viewport_outline_visible"] = outline_pixels
    return paint, {
        "reserves": reserves,
        "locator_outline": hq.bounds(image, LOCATOR, {WHITE}) if outline_pixels else None,
        "terrain_paint": spatial.measure_bounds(
            image, LOCATOR, lambda pixel: pixel[0] > pixel[1] > pixel[2] and pixel[0] < 150,
        ),
    }


def target_panel(image, ocr, left, name):
    if not {hq.BLUE, hq.GREEN, hq.BRIGHT, ARTWORK}.isdisjoint(image.crop((left + 11, 598, left + 237, 755)).getdata()):
        raise vision.VisionError("Classic Orbital Attack View unexpectedly shows a target")
    return {
        "frame": hq.bounds(image, (left + 2, 566, left + 244, 763), hq.FRAME),
        "title": hq.text(image, ocr, (left + 16, 572, left + 233, 595), {hq.BLUE}, name, scales=(4, 5, 6)),
        "rows": [],
    }


def satellite_report(image, ocr, active):
    paint = report_frame(image, ocr, SATELLITE_TITLE, 4)
    tabs = [layout.control_geometry(image, ocr, *item) for item in TABS]
    if ([item["label"]["text"] for item in tabs] != ["SATELLITE SUMMARY", "ORBITAL ATTACK VIEW"] or
            [item["id"] for item in tabs if item["selected"]] != [active]):
        raise vision.VisionError("Classic Satellite Survey tab selection differs")
    paint["tabs"] = tabs
    if active == "satellite-summary":
        paint["spaceflight_prerequisite"] = hq.text(image, ocr, (380, 240, 651, 274), {hq.BLUE},
                                                    "ORBITAL SPACEFLIGHT NOT YET ACHIEVED.", scales=(4, 5, 6))
        paint["explanation"] = {
            "satellite_summary": {"frame": hq.bounds(image, (2, 566, 244, 763), hq.FRAME),
                                  "lines": text_lines(image, (11, 574, 240, 758), 9)},
            "defense_pods": {"frame": hq.bounds(image, (778, 566, 1022, 764), hq.FRAME),
                             "lines": text_lines(image, (785, 574, 1014, 758), 5)},
        }
    else:
        paint["orbital_view"] = {
            "frame": hq.bounds(image, (220, 163, 804, 385), {(73, 108, 61)}),
            "globe": spatial.measure_bounds(image, (229, 173, 796, 376), any),
        }
        paint["target_panels"] = {
            "faction": target_panel(image, ocr, 0, "SELECT FACTION TARGET"),
            "satellite": target_panel(image, ocr, 776, "SELECT SATELLITE TARGET"),
        }
    return paint


def weather_city(image, ocr):
    forecast_region = (25, 724, 121, 744)
    forecast, forecast_bounds = hq.lab.text_from_palette(image, ocr, forecast_region, {(68, 100, 160)}, (4, 5, 6))
    if not forecast.startswith("TURNS:"):
        raise vision.VisionError("Classic city Weather Paradigm turn forecast has not appeared")
    paint = {
        "title": city.glyph(image, ocr, (396, 585, 633, 618), city.city.TITLE, CITY_NAME),
        "project": [
            hq.text(image, ocr, (17, 638, 129, 654), {(235, 235, 235)}, "THE WEATHER", scales=(4, 5, 6)),
            hq.text(image, ocr, (17, 653, 129, 672), {(235, 235, 235)}, "PARADIGM", scales=(4, 5, 6)),
        ],
        "project_icon": hq.bounds(image, (25, 586, 115, 638), {ARTWORK}),
        "forecast_visible": True,
        "controls": {name: city.paint.bounds(image, box, colors)
                     for name, box, colors in (*city.UPPER_CONTROLS, *city.LOWER_CONTROLS)},
    }
    return paint, {"weather_forecast": {"text": forecast, "bounds": forecast_bounds}}


def weather_picker(image, ocr, focus):
    if focus != 4:
        return city.production_view(image, ocr, focus)
    choices = []
    for index, label in enumerate(city.OPTIONS):
        left = 175 + 135 * index
        crop = image.crop((left + 2, 73, left + 133, 91))
        colors = city.picker.TITLE_COLORS.intersection(crop.getdata())
        if len(colors) != 1:
            raise vision.VisionError("Classic production picker card has ambiguous title paint")
        mask = ocr.Image.new("L", crop.size, 255)
        mask.putdata([0 if pixel in colors else 255 for pixel in crop.getdata()])
        mask = ocr.ImageOps.expand(mask.crop(mask.point(lambda pixel: 255 - pixel).getbbox()), 7, 255)
        allowed = {label, "THE WEATHER PARADIGIR"} if label == PROJECT_NAME else {label}
        if any(ocr.text(mask.resize((mask.width * 2, mask.height * 2), method)) not in allowed
               for method in (ocr.Image.Resampling.NEAREST, ocr.Image.Resampling.LANCZOS)):
            raise vision.VisionError(f"Classic production picker card title differs for {label}")
        choices.append({"id": label.lower().removeprefix("the ").replace(" ", "-"), "label": label})
    cards, focused = city.picker.painted_cards(image, choices)
    if focused != [focus]:
        raise vision.VisionError("Classic production picker did not focus The Weather Paradigm")
    buttons = {}
    for identity, box in city.picker.FOOTER:
        measure = city.paint.bounds(image, box, spatial.CONTROL_FILL)
        left, top, right, bottom = measure
        ink = city.glyph(image, ocr, (left + 4, top + 3, right - 4, bottom - 3), city.BLACK, identity.upper())
        buttons[identity] = {"bounds": measure, "label": ink}
    return {"view": "production-picker", "selected_index": focused[0], "cards": cards, "buttons": buttons,
            "frame_bounds": city.paint.bounds(image, (175, 68, 850, 500), city.picker.CARD_EDGE)}


def map_readback(image, ocr):
    label, reserves = hq.map_reserves(image, ocr)
    return {"paint": landing.read_map(image, ocr, pixels, hud), "energy": label,
            "private": {"reserves": reserves,
                        "tile_panel_sha256": hashlib.sha256(image.crop((143, 572, 239, 696)).tobytes()).hexdigest()}}


def read_view(image, ocr, menu_ocr, step):
    kind = step["view"]
    if kind == "hq":
        paint = menu.observe(image, menu_ocr)
        if not paint["child"] or paint["child"]["parent_index"] != 1:
            raise vision.VisionError("Classic Headquarters menu has not appeared")
        rows = {row.get("label") for row in paint["child"]["rows"]}
        if not {"SECRET PROJECT DATA...", "ORBITAL AND SPACE STATUS..."}.issubset(rows):
            raise vision.VisionError("Classic Headquarters project/orbital commands are missing")
        return {"paint": paint}
    if kind == "projects":
        paint, details = project_report(image, ocr, step["stage"])
        return {"paint": paint, "private": details}
    if kind == "satellite":
        return {"paint": satellite_report(image, ocr, step["tab"])}
    if kind in ("city-tour", "city"):
        return {"paint": city.city_view(image, ocr, tour=kind == "city-tour")}
    if kind == "picker":
        paint = weather_picker(image, ocr, step["focus"])
        forecasts = {}
        for card in paint["cards"]:
            option = card["option"]
            if option is None or option["id"] == "stockpile-energy":
                continue
            bounds = option["detail_bounds"].pop(0)
            ink = bytes(pixel == city.picker.DETAIL_COLOR for pixel in image.crop(bounds).getdata())
            forecasts[option["id"]] = {"bounds": bounds, "paint_sha256": hashlib.sha256(ink).hexdigest()}
        return {"paint": paint, "private": {"picker_forecasts": forecasts}}
    if kind == "weather-city":
        paint, details = weather_city(image, ocr)
        return {"paint": paint, "private": details}
    return map_readback(image, ocr)


def marker_sample(driver, ocr, path):
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline:
        driver.snapshot(path)
        with ocr.Image.open(path) as screenshot:
            image = screenshot.convert("RGB")
        if not MARKER_COLORS.isdisjoint(image.crop(LOCATOR).getdata()):
            return hq.bounds(image, LOCATOR, MARKER_COLORS)
        time.sleep(.15)
    raise vision.VisionError("Classic Project Reports did not paint its selected-city locator marker")


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = json.loads(json.dumps(landing.capture(driver, ocr, folder, pixels, hud)))
    if prefix != expected_prefix:
        raise ProtocolError("Classic project/orbital route did not match the accepted landing prefix")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        opening = map_readback(file.convert("RGB"), ocr)
    trace = []
    readbacks = {"opening": opening["private"]}
    for step in config["steps"]:
        if "key" in step:
            driver.key(step["key"])
        for x, y in step.get("clicks", []):
            driver.click(x, y)
            if len(step["clicks"]) > 1:
                time.sleep(.35)
        selected_city = step.get("stage") == "selected"
        if selected_city:
            marker = marker_sample(driver, ocr, folder / "weather-locator-marker.png")
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: read_view(image, ocr, menu_ocr, step))
        if "private" in point:
            readbacks[step["id"]] = point.pop("private")
        if selected_city:
            readbacks[step["id"]]["city_marker"] = marker
            point["paint"]["locator"]["city_marker_observed"] = True
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-report-readbacks.json").write_text(json.dumps(readbacks, indent=2) + "\n")
    if any(value.get("reserves", opening["private"]["reserves"]) != opening["private"]["reserves"]
           for value in readbacks.values()):
        raise ProtocolError("Classic project/orbital route changed the observed energy reserves")
    if any(readbacks[step["id"]] != opening["private"] for step in config["steps"] if step["view"] == "map"):
        raise ProtocolError("Classic project/orbital route changed the visible tile panel")
    if readbacks["production-open"] != readbacks["weather-focused"]:
        raise ProtocolError("Classic project/orbital route changed the visible production picker forecasts on focus")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
            "opening_energy": opening["energy"],
            "preserved": {"treasury": True, "tile_panel_paint": True, "picker_forecasts_on_focus": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic project/orbital case")
    case, = request["cases"]
    expected_prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[case["input"]["prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-project-orbit-", dir=args.artifacts))
    print(f"Private classic project/orbital frames: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("Classic project/orbital recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
