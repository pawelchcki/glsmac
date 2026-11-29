#!/usr/bin/env python3
"""Measure original classic Scout home assignment and the base's support roster."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_production_locations_original as city
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import classic_scenario_create_unit_original as create
from ui import classic_scenario_edit_unit_original as edit
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-edit-home.json"
CITY_EVIDENCE = DIRECTORY / "observations/smac-gog-classic-city-production-locations.json"
BLUE = (53, 61, 115)
LIGHT = (176, 212, 235)
CITY_STATUS = {(68, 100, 160), (120, 164, 212)}
PANE_BACKGROUND = {(13, 23, 36), (0, 0, 0)}
UNIT_MENU = ("ACTIVATE UNIT", "EDIT UNIT", None, "SLEEP / BOARD TRANSPORT", "HOLD", "DISBAND")
SUPPORTED_TITLE = "FORCES SUPPORTED"


def fingerprint():
    digest = hashlib.sha256(edit.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, CITY_EVIDENCE, city.CASES, Path(city.__file__),
                 Path(city.city.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def city_guards(image, ocr):
    number = hq.lab.text_from_palette(image, ocr, (225, 472, 248, 486), CITY_STATUS, (3, 4, 5))[0]
    if not number.isdecimal():
        raise vision.VisionError(f"Original city treasury read {number!r}")
    return {
        "city_reserves": int(number),
        "minerals_sha256": hashlib.sha256(image.crop((451, 351, 784, 369)).tobytes()).hexdigest(),
    }


def unit_home(image, ocr, city_pane=False):
    if city_pane:
        lines = (
            ("name", create.SCOUT, (18, 638, 129, 655), BLUE),
            ("stats", "(1-1-1)", (32, 658, 118, 672), hud.GREEN_TEXT),
            ("morale", "VERY GREEN (+)", (10, 672, 126, 685), hud.GREEN_TEXT),
            ("home", create.COLONY, (10, 685, 125, 699), hud.GREEN_TEXT),
            ("moves", "MOVES:1", (10, 699, 126, 713), hud.GREEN_TEXT),
            ("order", "NO ORDERS", (10, 713, 131, 728), hud.GREEN_TEXT),
        )
    else:
        lines = (
            ("name", create.SCOUT, (28, 638, 124, 654), hud.GREEN_TEXT),
            ("stats", "(1-1-1)", (32, 652, 118, 668), hud.GREEN_TEXT),
            ("morale", "VERY GREEN (+)", (10, 668, 126, 683), hud.GREEN_TEXT),
            ("home", create.COLONY, (10, 681, 121, 696), hud.GREEN_TEXT),
            ("moves", "MOVES:1", (10, 696, 126, 710), hud.GREEN_TEXT),
            ("order", "NO ORDERS", (10, 707, 131, 725), hud.GREEN_TEXT),
        )
    frame_box = (4, 568, 138, 763)
    frame = (hq.bounds(image, frame_box, {city.city.OUTLINE}) if city_pane else
             hud.frame(image, frame_box, hud.GREEN_OUTLINE))
    flag_box = (37, 585, 61, 623) if city_pane else (16, 579, 47, 612)
    portrait_box = (57, 589, 94, 633) if city_pane else (45, 575, 117, 633)
    portrait_palette = create.ICON_BACKGROUND | hud.FLAG
    readouts = {}
    for key, label, area, color in lines:
        if city_pane and key == "home":
            readouts[key] = hq.text(image, ocr, area, {color}, label, alternate="GAIA’S LANDINA")
        else:
            readouts[key] = landing.caption(image, ocr, pixels, area, label, color, compact=True)
    return {
        "frame": frame, "flag": hq.bounds(image, flag_box, hud.FLAG),
        "portrait": spatial.measure_bounds(image, portrait_box, lambda p: p not in portrait_palette),
        **readouts,
    }


def support_menu(image, ocr):
    rows = []
    for index, label in enumerate(UNIT_MENU):
        top = 550 + 20 * index
        row = {"bounds": hq.bounds(image, (715, top, 901, top + 20), edit.editor.NORMAL)}
        if label:
            row["glyph"] = hq.text(image, ocr, (723, top + 2, 896, top + 20), {LIGHT}, label)
        else:
            row["separator"] = True
        rows.append(row)
    return {"frame": hq.bounds(image, (715, 550, 901, 673), edit.editor.NORMAL), "rows": rows}


def support_panel(image, ocr, assigned):
    stationary_area = (246, 705, 763, 750)
    stationary_flag = hq.bounds(image, stationary_area, hud.FLAG)
    if not (248 <= stationary_flag[0] < stationary_flag[2] <= 278):
        raise vision.VisionError("Unexpected occupied slots in original city unit stack")
    across = (787, 598, 1012, 755)
    color_counts = image.crop(across).getcolors(256)
    has_icon = bool({color for _, color in color_counts} - PANE_BACKGROUND)
    if has_icon != assigned:
        raise vision.VisionError("Original Forces Supported icon count differs")
    roster = [] if not has_icon else [spatial.measure_bounds(image, across, lambda p: p not in PANE_BACKGROUND)]
    if roster and not (882 <= roster[0][0] < roster[0][2] <= 914 and 650 <= roster[0][1] < roster[0][3] <= 694):
        raise vision.VisionError("Unexpected additional paint in the original Forces Supported roster")
    return {
        "frame": hq.bounds(image, (782, 569, 1018, 764), {city.city.OUTLINE}),
        "title": hq.text(image, ocr, (805, 573, 994, 595), {BLUE}, SUPPORTED_TITLE),
        "supported_icons": roster,
        "stationed": {
            "frame": hq.bounds(image, (242, 698, 766, 764), {city.city.OUTLINE}),
            "flag": stationary_flag,
            "stats": hq.text(image, ocr, (253, 745, 299, 759), {(235, 235, 235)}, "1-1-1"),
        },
    }


def city_support(image, ocr, step):
    tabs = {}
    for action, name, x in (("resource", "RESOURCE", 317), ("support", "SUPPORT", 447), ("psych", "PSYCH", 578)):
        selected = image.getpixel((x + 5, 305)) in city.city.SELECTED_TAB
        if selected != (action == "support"):
            raise vision.VisionError(f"Original city Support pane has wrong highlight at {name}")
        tabs[action] = {
            "bounds": hq.bounds(image, (x - 1, 297, x + 130, 321), city.city.BUTTON),
            "glyph": hq.text(image, ocr, (x + 7, 302, x + 120, 318), {edit.BLACK}, name),
            "selected": selected,
        }
    report = {
        "base": city.glyph(image, ocr, (396, 585, 633, 618), city.city.TITLE, create.COLONY),
        "tabs": tabs,
        "ok": edit.editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
    }
    if step["view"] == "support-context":
        report["unit_menu"] = support_menu(image, ocr)
        report["selected_unit"] = unit_home(image, ocr, city_pane=True)
    else:
        report["roster"] = support_panel(image, ocr, step.get("assigned", False))
    if step.get("active"):
        report["edit_base"] = edit.editor.button(image, ocr, (716, 294, 845, 319),
                                                (734, 299, 826, 316), "EDIT BASE")
    return report


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    if view in ("city-tour", "city-resource"):
        return {"paint": city.city_view(image, ocr, tour=view == "city-tour"), "private": city_guards(image, ocr)}
    if view in ("city-support", "support-context"):
        return {"paint": city_support(image, ocr, step), "private": city_guards(image, ocr)}
    if not step.get("assigned") or view not in ("opened-map", "closed-map"):
        return edit.read_view(image, ocr, menu_ocr, step)
    menu_open = all(image.getpixel((4, y)) == create.ROOT_MENU_BORDER for y in range(349, 511))
    if menu_open != (view == "opened-map"):
        raise vision.VisionError("Original Home edit has wrong map menu visibility")
    paint = {
        "menu_open": menu_open, "unit": unit_home(image, ocr),
        "stack": create.occupants(image, ocr, create.SCOUT, False),
        "year": landing.caption(image, ocr, pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                hud.TEAL_TEXT, compact=True),
    }
    paint["energy"], reserves = hq.map_reserves(image, ocr)
    return {"paint": paint, "private": {"reserves": reserves, "tile": create.tile_view(image, ocr),
                                       "map_anchor": create.map_anchor(image, ocr)}}


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Home edit differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {"tile": create.tile_view(image, ocr), "reserves": hq.map_reserves(image, ocr)[1],
                   "map_anchor": create.map_anchor(image, ocr)}
    trace, private = [], {}
    minerals = None
    for step in config["steps"]:
        for action in step["actions"]:
            if isinstance(action, str):
                driver.key(action)
            else:
                driver.click(*action)
            time.sleep(.35)
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: observe(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[step["id"]] = details
        if "city_reserves" in details:
            minerals = details["minerals_sha256"] if minerals is None else minerals
            if details["city_reserves"] != opening["reserves"]["amount"] or details["minerals_sha256"] != minerals:
                raise ProtocolError(f"Classic Home edit changed the city's visible reserves or minerals at {step['id']}")
        elif details["reserves"] != opening["reserves"]:
            raise ProtocolError(f"Classic Home edit changed the map treasury at {step['id']}")
        if "tile" in details and details["tile"]["coordinates"] != opening["tile"]["coordinates"]:
            raise ProtocolError(f"Classic Home edit changed the selected tile at {step['id']}")
        if "map_anchor" in details and (details["tile"] != opening["tile"] or details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Classic Home edit changed exposed tile or base paint at {step['id']}")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    for index in range(2):
        published = accepted["trace"][index]["locations"]
        prior_paint = {key: val for key, val in published.items() if key not in ("size", "space")}
        if trace[index]["paint"] != prior_paint:
            raise ProtocolError("Classic first city Tour or Resource view differs from accepted evidence")
    (folder / "private-map-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
            "preserved": {"selected_tile": True, "map_base_anchor": True, "treasury": True, "city_minerals": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Home edit case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(CITY_EVIDENCE), read_json(city.CASES))[config["city_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-edit-home-", dir=args.artifacts))
    print(f"Private original Home edit frames: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("Classic Home edit recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
