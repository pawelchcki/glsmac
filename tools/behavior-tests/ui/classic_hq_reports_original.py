#!/usr/bin/env python3
"""Record classic Energy Banks and Laboratory navigation from rendered original output."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import energy_banks_locations_original as budget_geometry
from ui import ingame_menu_locations_original as menu
from ui import laboratory_locations_original as lab
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-hq-reports.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
BLUE = (104, 140, 196)
GREEN = (88, 140, 44)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
FRAME = {(49, 78, 44), (35, 59, 34)}
REPORT_ICONS = {(53, 61, 115), (17, 49, 79), (92, 124, 188), (120, 164, 212)}
BRIGHT = (16, 228, 0)
PALE = (173, 196, 192)


def fingerprint():
    paths = (Path(__file__), CASES, PREFIX, landing.CASES, Path(landing.__file__),
             *(Path(module.__file__) for module in (landing.rules, landing.faction, landing.classic, landing.drivers,
                                                     hud, pixels, spatial, vision, lab, budget_geometry, menu, menu.glyphs)))
    digest = hashlib.sha256()
    for source in paths:
        digest.update(source.read_bytes())
    return digest.hexdigest()


def bounds(image, region, colors):
    return spatial.measure_bounds(image, region, colors.__contains__)


def text(image, ocr, region, colors, expected, alternate=None, scales=(3, 4, 5)):
    actual, shape = lab.text_from_palette(image, ocr, region, colors, scales)
    if actual not in (expected, alternate):
        raise vision.VisionError(f"Classic HQ expected {expected!r}, read {actual!r}")
    return {"label": expected, "bounds": shape}


def report_icons(image, selected):
    result = []
    for index, left in enumerate(range(260, 516, 42)):
        region = (left, 711, left + 36, 751)
        highlighted = (120, 164, 212) in set(image.crop(region).getdata())
        if highlighted != (index == selected):
            raise vision.VisionError("Classic HQ report icon selection differs")
        result.append({"index": index, "bounds": bounds(image, region, REPORT_ICONS), "selected": highlighted})
    return result


def button(image, ocr, region, lines, ink={BLACK}):
    return {"bounds": bounds(image, region, spatial.CONTROL_FILL),
            "labels": [text(image, ocr, area, ink, label) for area, label in lines]}


def energy(image, ocr):
    reserve_box = (451, 58, 507, 75)
    reserve_text, _ = lab.text_from_palette(image, ocr, reserve_box, {BRIGHT}, (4, 5, 6))
    if not reserve_text.isdecimal():
        raise vision.VisionError("Classic Energy Banks reserves are not readable")
    reserves = int(reserve_text)
    report = budget_geometry.read_panel(image, ocr, reserves)["elements"]
    if "2101" not in report["allocation-title"]["text"]:
        raise vision.VisionError("Classic budget changed the displayed year")
    values = {}
    for name, top, bottom, label in (
        ("total-maintenance", 102, 116, "-0"), ("total-loan", 116, 132, "0"),
        ("headquarters", 55, 72, "0"), ("total-cost", 89, 105, "0"),
    ):
        x = (801, 830) if name in {"headquarters", "total-cost"} else (451, 507)
        color = GREEN if name == "headquarters" else BRIGHT
        values[name] = text(image, ocr, (x[0], top, x[1], bottom), {color}, label,
                            "-O" if name == "total-maintenance" else None)

    variable = {}
    for name in ("reserves-value", "total-income-value", "net-income-value", "city-expenses-value",
                 "allocation-reserves"):
        entry = report.pop(name)
        region = entry["bounds"]
        variable[name] = {"bounds": region, "paint_sha256": hashlib.sha256(image.crop(region).tobytes()).hexdigest()}
    report["faction-emblem"] = {"bounds": spatial.measure_bounds(
        image, (277, 594, 346, 661), lambda pixel: pixel not in {(0, 0, 0), (13, 23, 36)},
    )}
    public = {"elements": report, "observed_values": values, "report_icons": report_icons(image, 1)}
    return public, {"reserves": reserves, "variable_fields": variable}


def graph(image, ocr, card):
    ecology = card == "ecology"
    lower = "CENTAURI ECOLOGY" if ecology else "CENTAURI EMPATHY"
    core = {
        "frame": bounds(image, (412, 189, 612, 388), FRAME),
        "title": text(image, ocr, (432, 196, 594, 215), {WHITE if ecology else BLUE}, lower),
        "discipline": text(image, ocr, (465, 216, 569, 238), {GREEN}, "EXPLORE 1" if ecology else "EXPLORE 3"),
        "icon": bounds(image, (486, 238, 541, 291), {GREEN}),
    }
    core["detail_lines"] = []
    for top in range(292, 376, 17):
        core["detail_lines"].append(bounds(image, (417, top, 608, top + 16), {BLUE}))

    if ecology:
        right = [
            button(image, ocr, (635, 237, 834, 285), (((659, 248, 812, 274), "CENTAURI EMPATHY"),)),
            button(image, ocr, (635, 293, 834, 341), (((675, 299, 798, 315), "ECOLOGICAL"),
                                                     ((675, 316, 804, 334), "ENGINEERING"))),
        ]
        left = []
    else:
        right = [button(image, ocr, (635, 265, 834, 313), (((643, 276, 826, 299), "CENTAURI MEDITATION"),))]
        left = [
            button(image, ocr, (191, 237, 389, 284), (((195, 244, 384, 260), "SECRETS OF THE HUMAN"),
                                                     ((250, 260, 335, 277), "BRAIN"))),
            button(image, ocr, (191, 292, 389, 341), (((207, 305, 374, 329), "CENTAURI ECOLOGY"),), {WHITE}),
        ]
    return {"card": core, "left_links": left, "right_links": right,
            "left_connector": bounds(image, (390, 248, 414, 328), {(49, 78, 44)}) if left else None,
            "right_connector": bounds(image, (610, 246, 636, 330), {(49, 78, 44)})}


def read_counters(image, ocr, region):
    crop = image.crop(region)
    mask = ocr.Image.new("L", crop.size)
    mask.putdata([0 if pixel == GREEN else 255 for pixel in crop.getdata()])
    mask = ocr.ImageOps.expand(mask, 8, fill=255)
    reads = []
    for scale in (4, 5, 6):
        sample = mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS)
        values = re.findall(r":\s*([O0-9]+)\b", ocr.text(sample))
        if len(values) == 3:
            reads.append(tuple(int(value.replace("O", "0")) for value in values))
    most_common = Counter(reads).most_common(1)
    if not most_common or most_common[0][1] < 2:
        raise vision.VisionError("Classic Laboratory progress decimals are unreadable")
    return most_common[0][0]


def laboratory(image, ocr, card):
    tabs = {}
    for name, left, right, anchor in (("technology", 10, 124, 18), ("bases", 124, 239, 134)):
        tabs[name] = button(image, ocr, (left, 573, right, 598), (((left + 3, 578, right - 3, 594), name.upper()),))
        tabs[name]["selected"] = image.getpixel((anchor, 576)) in {(120, 164, 212), (104, 140, 196)}
    selected_tabs = [name for name, value in tabs.items() if value["selected"]]
    if len(selected_tabs) != 1:
        raise vision.VisionError("Classic Laboratory does not show one selected list tab")
    selected, = selected_tabs

    schedule = (196, 28, 708, 47)
    schedule_colors = {BLUE, GREEN}
    stats_region = (388, 602, 738, 618)
    cost, accumulated, per_turn = read_counters(image, ocr, stats_region)
    if (cost, accumulated) != (13, 0) or per_turn <= 0:
        raise vision.VisionError(f"Classic Laboratory observed unexpected counters: {cost}, {accumulated}, {per_turn}")
    track = (190, 51, 833, 75)
    marker = bounds(image, track, {(202, 220, 211), (137, 166, 166)})
    # These original areas depend on generated terrain. Compare their full pixels
    # within the run, then publish the repeated invariant geometry and values.
    private = {"per_turn": per_turn, "schedule_paint": bounds(image, schedule, schedule_colors),
               "marker_paint": marker,
               "variable_region_sha256": [hashlib.sha256(image.crop(region).tobytes()).hexdigest()
                                          for region in (schedule, track, stats_region)]}
    if selected == "technology":
        row = text(image, ocr, (11, 602, 128, 625), {GREEN, BRIGHT}, "CENTAURI ECOLOGY", "CENTAURI ECOLOOY")
        value_bounds = bounds(image, (201, 602, 239, 625), {GREEN, BRIGHT})
    else:
        row = text(image, ocr, (11, 602, 128, 625), {GREEN}, "GAIA'S LANDING")
        value_bounds = bounds(image, (164, 602, 239, 625), {GREEN})
        private["base_value_bounds"] = value_bounds

    progress = {}
    for name, top, color, track_colors in (
        ("EXPLORE", 599, GREEN, {(35, 59, 34), (11, 29, 17), (73, 108, 61), (116, 156, 56)}),
        ("DISCOVER", 640, PALE, {(42, 49, 48), (13, 18, 15)}),
        ("BUILD", 681, (232, 212, 140), {(52, 29, 9), (82, 66, 12)}),
        ("CONQUER", 722, (218, 134, 119), {(136, 12, 12), (32, 8, 6)}),
    ):
        # The selected portrait's bright shade can differ from the other rows.
        shades = {color, (116, 156, 56)} if name == "EXPLORE" else {color}
        label = text(image, ocr, (788, top + 17, 910, min(top + 37, 759)), shades,
                     name + (" 4%" if name == "EXPLORE" else " 0%"))
        progress[name.lower()] = {"track": bounds(image, (788, top, 1012, top + 16), track_colors),
                                  "label": label}
        if name == "EXPLORE":
            progress[name.lower()]["fill"] = bounds(image, (788, top, 1012, top + 16),
                                                   {(73, 108, 61), (116, 156, 56)})
    return {
        "heading": text(image, ocr, (430, 10, 605, 28), {BLUE}, "LABORATORY SUMMARY"),
        "header_frame": bounds(image, (190, 5, 834, 51), FRAME),
        "forecast_label": text(image, ocr, (197, 29, 311, 47), {GREEN}, "BREAKTHROUGHS EVERY"),
        "forecast_track": bounds(image, track, {(42, 49, 48), (13, 18, 15)} | FRAME),
        "forecast_marker_start": marker[:2],
        "graph": graph(image, ocr, card),
        "footer": [button(image, ocr, (262, 508, 512, 534), (((340, 510, 439, 530), "DATALINKS"),)),
                   button(image, ocr, (512, 508, 762, 534), (((601, 510, 670, 530), "CLOSE"),))],
        "tabs": tabs, "list_row": row, "list_value_right": value_bounds[2],
        "year_caption": text(image, ocr, (405, 581, 704, 603), {BLUE}, "GAIAN LABORATORY SUMMARY, M.Y. 2101",
                             scales=(5, 6, 7)),
        "breakthrough": {"tech_cost": cost, "accumulated": accumulated},
        "tech_progress_title": text(image, ocr, (819, 573, 976, 595), {BLUE}, "TECH PROGRESS", "TEGH PROGRESS"),
        "panes": [bounds(image, box, FRAME) for box in ((4, 568, 242, 762), (265, 578, 760, 680), (780, 569, 1019, 762))],
        "tech_progress": progress,
        "report_icons": report_icons(image, 0),
    }, private


def read_view(image, ocr, menu_ocr, step):
    panel = step["view"]
    if panel == "hq":
        state = menu.observe(image, menu_ocr)
        child = state["child"]
        if not child or child["parent_index"] != 1:
            raise vision.VisionError("Classic Headquarters cascade has not appeared")
        labels = {row.get("label") for row in child["rows"]}
        if not {"DATALINKS...", "LABORATORIES STATUS...", "ENERGY BANKS..."} <= labels:
            raise vision.VisionError("Classic Headquarters report commands are absent")
        return {"paint": state}
    if panel == "budget":
        paint, numbers = energy(image, ocr)
        return {"paint": paint, "private_budget": numbers}
    if panel == "laboratory":
        paint, private = laboratory(image, ocr, step["card"])
        if not paint["tabs"][step["tab"]]["selected"]:
            raise vision.VisionError("Classic Laboratory list selection has not settled")
        return {"paint": paint, "private_forecast": private}
    label, reserve = map_reserves(image, ocr)
    return {"paint": landing.read_map(image, ocr, pixels, hud), "reserve_readback": label,
            "private_map_reserves": reserve}


def map_reserves(image, ocr):
    actual, reserve_bounds = lab.text_from_palette(image, ocr, (784, 740, 902, 756), {hud.TEAL_TEXT}, (3, 4, 5))
    match = re.fullmatch(r"ENER[GO]Y:\s*(\d+)", actual)
    if not match:
        raise vision.VisionError("Classic map Energy reserves are not readable")
    label = text(image, ocr, (784, 740, 829, 756), {hud.TEAL_TEXT}, "ENERGY:", "ENEROY:")
    return label, {"amount": int(match[1]), "bounds": reserve_bounds}


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = json.loads(json.dumps(landing.capture(driver, ocr, folder, pixels, hud)))
    if prefix != expected_prefix:
        raise ProtocolError("Classic HQ reports did not reproduce the frozen landing prefix")
    with ocr.Image.open(folder / "map-after-close.png") as image:
        before, opening_amount = map_reserves(image.convert("RGB"), ocr)
    trace = []
    forecasts = {}
    budgets = {}
    closing_amount = None
    for step in config["steps"]:
        for coordinates in step["clicks"]:
            driver.click(*coordinates)
            if len(step["clicks"]) > 1:
                time.sleep(.35)
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: read_view(image, ocr, menu_ocr, step))
        if "private_forecast" in point:
            forecasts[step["id"]] = point.pop("private_forecast")
        if "private_budget" in point:
            budgets[step["id"]] = point.pop("private_budget")
        if "private_map_reserves" in point:
            closing_amount = point.pop("private_map_reserves")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    points = {point["id"]: point for point in trace}
    (folder / "private-report-values.json").write_text(json.dumps({
        "opening_map": opening_amount, "closing_map": closing_amount, "budgets": budgets, "forecasts": forecasts,
    }, indent=2) + "\n")
    baseline = forecasts["lab-from-budget"]
    for row in forecasts.values():
        if {key: value for key, value in row.items() if key != "base_value_bounds"} != baseline:
            raise ProtocolError("Classic Laboratory tab or technology link changed the displayed forecast")
    if (points["energy-open"]["paint"] != points["energy-returned"]["paint"]
            or budgets["energy-open"] != budgets["energy-returned"]):
        raise ProtocolError("Classic original budget changed after returning from Laboratory")
    if points["lab-from-budget"]["paint"] != points["ecology-restored"]["paint"]:
        raise ProtocolError("Classic Laboratory Ecology graph did not restore after its return link")
    if (points["closed-map"]["reserve_readback"] != before or closing_amount != opening_amount
            or budgets["energy-open"]["reserves"] != opening_amount["amount"]):
        raise ProtocolError("Classic map and budget reserve readbacks do not agree")
    return {"prefix": prefix, "map_reserves_before": before, "trace": trace,
            "preserved": {"budget": True, "laboratory_forecasts": True, "map_reserves": True,
                          "map_budget_reserves_agree": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Headquarters reports case")
    case, = request["cases"]
    expected_prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[case["input"]["prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-reports-", dir=args.artifacts))
    print(f"Private classic HQ captures: {folder}", file=sys.stderr, flush=True)
    ocr = vision.MenuVision()
    menu_ocr = menu.glyphs.IngameMenuVision()
    try:
        driver = landing.classic.ClassicDriver(args.assets, args.wine, folder)
        try:
            output = capture(driver, ocr, menu_ocr, folder, case["input"], expected_prefix)
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
        menu_ocr.close()
    if initial != fingerprint():
        raise ProtocolError("Classic HQ reports recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
