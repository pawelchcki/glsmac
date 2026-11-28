#!/usr/bin/env python3
"""Measure original classic owner transfer and reversal on a guarded Scout tile."""

import argparse
import hashlib
import json
from pathlib import Path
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
CASES = DIRECTORY / "cases/classic-scenario-edit-owner.json"
GAIAN = (0, 235, 0)
HIVE = (0, 0, 255)
OWNER_COLORS = {GAIAN: "GAIANS", HIVE: "HIVE"}
HIGHLIGHT = (116, 192, 160)
PICKER_BACKGROUND = {edit.BLACK, (13, 18, 15), HIGHLIGHT}


def fingerprint():
    digest = hashlib.sha256(home.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, Path(moves.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def ownership_marker(image, region, expected):
    seen = {color for _, color in image.crop(region).getcolors(256) if color in OWNER_COLORS}
    if len(seen) != 1 or OWNER_COLORS[next(iter(seen))] != expected:
        raise vision.VisionError(f"Original owner marker differs for {expected}")
    color, = seen
    return {"owner": expected, "rgb": list(color), "bounds": hq.bounds(image, region, seen)}


def unit_picker(image, ocr, focus):
    rows = []
    for index, (name, owner) in enumerate((("GREEN FORMERS", "GAIANS"), ("GREEN SCOUT PATROL", "HIVE"))):
        y = 343 + 40 * index
        area = (210, y, 263, y + 40)
        selected = any(p == HIGHLIGHT for p in image.crop(area).getdata())
        if selected != (index == focus):
            raise vision.VisionError(f"Original View mode unit picker focus differs for {name}")
        rows.append({
            "glyph": hq.text(image, ocr, (264, y + 7, 550, y + 31), {edit.LIGHT}, name),
            "icon": spatial.measure_bounds(image, area, lambda p: p not in PICKER_BACKGROUND),
            "owner_marker": ownership_marker(image, (218, y + 1, 230, y + 23), owner),
            "selected": selected,
            "highlight": hq.bounds(image, area, {HIGHLIGHT}) if selected else None,
        })
    return {
        "title": edit.editor.label(image, ocr, (410, 306, 611, 330), "SELECT UNIT TO EDIT"),
        "title_frame": hq.bounds(image, (203, 304, 820, 333), {edit.editor.OUTLINE}),
        "list_frame": hq.bounds(image, (207, 336, 815, 429), {edit.editor.OUTLINE}),
        "rows": rows, "buttons": edit.modal_buttons(image, ocr, 439),
    }


def map_stack(image, ocr, selected, scout_owner):
    rows = []
    for index in range(9):
        x = 141 + 66 * index
        area = (x + 1, 707, x + 34, 739)
        if index > 2:
            if any(p in OWNER_COLORS for p in image.crop(area).getdata()):
                raise vision.VisionError("Original transfer added an unexpected stack occupant")
            continue
        label = (create.COLONY, create.FORMERS, create.SCOUT)[index]
        owner = scout_owner if index == 2 else "GAIANS"
        focused = image.getpixel((x + 2, 729)) == create.STACK_HIGHLIGHT
        if focused != (label == selected):
            raise vision.VisionError(f"Original transfer stack focus differs for {label}")
        row = {"name": label, "selected": focused, "owner_marker": ownership_marker(image, area, owner),
               "frame": hq.bounds(image, (x + 1, 705, x + 68, 757), {hud.DARK_OUTLINE, create.STACK_HIGHLIGHT})}
        if focused:
            row["highlight"] = hq.bounds(image, (x + 1, 706, x + 67, 756), {create.STACK_HIGHLIGHT})
        if index:
            row["stats"] = hq.text(image, ocr, (x + 10, 741, x + 64, 756), create.STACK_STATS,
                                   "0-1-1" if index == 1 else "1-1-1")
        rows.append(row)
    return {"frame": hud.frame(image, (138, 701, 765, 762), hud.GREEN_OUTLINE), "occupants": rows}


def city_support(image, ocr, scout_owner):
    tabs = {}
    for name, x in (("RESOURCE", 317), ("SUPPORT", 447), ("PSYCH", 578)):
        selected = image.getpixel((x + 5, 305)) in city.city.SELECTED_TAB
        if selected != (name == "SUPPORT"):
            raise vision.VisionError("Original transfer city Support tab selection differs")
        tabs[name.lower()] = {
            "bounds": hq.bounds(image, (x - 1, 297, x + 130, 321), city.city.BUTTON),
            "glyph": hq.text(image, ocr, (x + 7, 302, x + 120, 318), {edit.BLACK}, name),
            "selected": selected,
        }
    roster_region = (787, 598, 1012, 755)
    roster_icon = spatial.measure_bounds(image, roster_region, lambda p: p not in home.PANE_BACKGROUND)
    left, top, right, bottom = roster_icon
    if not (876 <= left < right <= 925 and 656 <= top < bottom <= 695):
        raise vision.VisionError("Original transfer shows unexpected extra support roster paint")
    stationed = []
    for name, x, owner, stats in ((create.FORMERS, 247, "GAIANS", "0-1-1"),
                                  (create.SCOUT, 308, scout_owner, "1-1-1")):
        stationed.append({
            "name": name, "owner_marker": ownership_marker(image, (x, 706, x + 27, 737), owner),
            "stats": hq.text(image, ocr, (x + 5, 746, x + 49, 758), create.STACK_STATS, stats,
                             alternate="F-1-1" if name == create.FORMERS else None),
        })
    if any(p in OWNER_COLORS for p in image.crop((372, 706, 761, 737)).getdata()):
        raise vision.VisionError("Original transfer city has an unexpected additional unit")
    return {
        "base": city.glyph(image, ocr, (396, 585, 633, 618), city.city.TITLE, create.COLONY),
        "tabs": tabs,
        "ok": edit.editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
        "edit_base": edit.editor.button(image, ocr, (716, 294, 845, 319), (734, 299, 826, 316), "EDIT BASE"),
        "supported": {
            "frame": hq.bounds(image, (782, 569, 1018, 764), {city.city.OUTLINE}),
            "title": hq.text(image, ocr, (805, 573, 994, 595), {home.BLUE}, "FORCES SUPPORTED"),
            "icon": {"bounds": roster_icon, "label": "Supported Formers"},
        },
        "stationed": {"frame": hq.bounds(image, (242, 698, 766, 764), {city.city.OUTLINE}), "units": stationed},
    }


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    if view in ("city-tour", "city-resource", "city-support"):
        if view == "city-support":
            paint = city_support(image, ocr, step["scout_owner"])
        else:
            paint = city.city_view(image, ocr, tour=view == "city-tour")
        private = home.city_guards(image, ocr)
        if view == "city-support":
            private["support_pixels"] = hashlib.sha256(image.crop((787, 598, 1012, 755)).tobytes()).hexdigest()
        return {"paint": paint, "private": private}
    if view == "design":
        paint = {"design": create.design_chooser(image, ocr, step)}
    elif view == "unit-picker":
        paint = {"unit_picker": unit_picker(image, ocr, step["focus"])}
    elif view in ("guard-open-map", "guard-closed-map"):
        menu_open = all(image.getpixel((4, y)) == create.ROOT_MENU_BORDER for y in range(349, 511))
        if menu_open != (view == "guard-open-map"):
            raise vision.VisionError("Original transfer map menu visibility differs")
        selected = step["selected"]
        paint = {"menu_open": menu_open, "unit": create.unit_selection(image, ocr, selected),
                 "stack": map_stack(image, ocr, selected, step["scout_owner"])}
    else:
        return edit.read_view(image, ocr, menu_ocr, step)
    paint["year"] = landing.caption(image, ocr, pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                   hud.TEAL_TEXT, compact=True)
    paint["energy"], reserves = hq.map_reserves(image, ocr)
    private = {"reserves": reserves, "tile": create.tile_view(image, ocr)}
    if view in ("guard-open-map", "guard-closed-map"):
        private["map_anchor"] = create.map_anchor(image, ocr)
    return {"paint": paint, "private": private}


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = landing.capture(driver, ocr, folder, pixels, hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic ownership transfer differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {"tile": create.tile_view(image, ocr), "reserves": hq.map_reserves(image, ocr)[1],
                   "map_anchor": create.map_anchor(image, ocr)}
    trace, private = [], {}
    minerals, support = None, None
    for step in config["steps"]:
        moves.execute(driver, step["actions"])
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: observe(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[step["id"]] = details
        if "city_reserves" in details:
            minerals = details["minerals_sha256"] if minerals is None else minerals
            if details["city_reserves"] != opening["reserves"]["amount"] or details["minerals_sha256"] != minerals:
                raise ProtocolError(f"Classic ownership transfer changed city fiscal paint at {step['id']}")
            if "support_pixels" in details:
                support = details["support_pixels"] if support is None else support
                if details["support_pixels"] != support:
                    raise ProtocolError(f"Classic ownership transfer changed city support paint at {step['id']}")
        elif details["reserves"] != opening["reserves"]:
            raise ProtocolError(f"Classic ownership transfer changed treasury at {step['id']}")
        if "tile" in details and details["tile"]["coordinates"] != opening["tile"]["coordinates"]:
            raise ProtocolError(f"Classic ownership transfer changed the selected tile at {step['id']}")
        if "map_anchor" in details and (details["tile"] != opening["tile"] or details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Classic ownership transfer changed exposed tile or base paint at {step['id']}")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-map-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
            "preserved": {"selected_tile": True, "map_base_anchor": True, "treasury": True,
                          "city_minerals": True, "city_supported_roster": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic ownership transfer case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(home.CITY_EVIDENCE), read_json(city.CASES))[config["city_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-edit-owner-", dir=args.artifacts))
    print(f"Private original ownership transfer frames: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("Classic ownership transfer recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
