#!/usr/bin/env python3
"""Compare one original Classic turn with Conquer automation left on or switched off."""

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
from ui import classic_city_governor_original as governor
from ui import classic_first_turn_warning_original as turn


base, operations, minerals = governor.base, governor.operations, governor.minerals
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-city-governor-turn.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-city-governor.json"
STATS = {(235, 235, 235)}
SALMON = {(218, 134, 119)}
SCOUT, POD = "SCOUT PATROL", "COLONY POD"


def fingerprint():
    digest = hashlib.sha256(governor.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX, Path(turn.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def empty_queue(image, ocr):
    return [
        base.hq.text(image, ocr, (144, y, 235, y + 14), {(36, 91, 110)}, f"{i}. EMPTY SLOT")
        for i, y in enumerate(range(599, 711, 14), 1)
    ]


def city_roster(image, ocr, completed):
    stationed = []
    for left in ((246, 306) if completed else (246,)):
        stationed.append({
            "flag": base.hq.bounds(image, (left, 706, left + 55, 747), base.hud.FLAG),
            "stats": base.hq.text(image, ocr, (left + 4, 744, left + 48, 759), STATS, "1-1-1"),
        })
    empty = (362 if completed else 306, 706, 762, 739)
    if base.hud.FLAG & set(image.crop(empty).getdata()):
        raise base.vision.VisionError("Classic Governor turn city has extra stationed units")
    region = (787, 598, 1012, 755)
    supported = []
    if set(image.crop(region).getdata()) - base.home.PANE_BACKGROUND:
        icon = base.spatial.measure_bounds(image, region, lambda pixel: pixel not in base.home.PANE_BACKGROUND)
        x1, y1, x2, y2 = icon
        if not (882 <= x1 < x2 <= 914 and 650 <= y1 < y2 <= 694):
            raise base.vision.VisionError("Classic Governor turn has unexpected Forces Supported paint")
        supported.append(icon)
    if len(supported) != int(completed):
        raise base.vision.VisionError("Classic Governor turn supported-unit count differs")
    return {
        "stationed_frame": base.hq.bounds(image, (242, 698, 766, 764), {base.city.city.OUTLINE}),
        "stationed": stationed,
        "support_frame": base.hq.bounds(image, (782, 569, 1018, 764), {base.city.city.OUTLINE}),
        "support_title": base.hq.text(image, ocr, (805, 573, 994, 595), {base.home.BLUE}, "FORCES SUPPORTED"),
        "supported_count": len(supported),
    }, supported


def city_tabs(image, ocr, selected):
    result = {}
    for name, left in (("resource", 317), ("support", 447), ("psych", 578)):
        active = image.getpixel((left + 5, 305)) in base.city.city.SELECTED_TAB
        if active != (name == selected):
            raise base.vision.VisionError(f"Classic city Governor {name} tab selection differs")
        result[name] = {
            "label": base.hq.text(image, ocr, (left + 7, 302, left + 120, 318), {base.edit.BLACK}, name.upper()),
            "bounds": base.hq.bounds(image, (left - 1, 297, left + 130, 321), base.city.city.BUTTON),
            "selected": active,
        }
    return result


def ready_city(image, ocr, active, editor):
    economy = base.city_production_readback(image, ocr)
    roster, _ = city_roster(image, ocr, False)
    paint = {
        "base": base.city.glyph(image, ocr, (396, 585, 633, 618), base.city.city.TITLE, base.create.COLONY),
        "year": base.city_year(image, ocr),
        "governor": governor.strip(image, ocr, active, "CONQUER" if active else None),
        "tabs": city_tabs(image, ocr, "resource"), "roster": roster,
        "queue": empty_queue(image, ocr),
        "project": base.city.glyph(image, ocr, (20, 640, 128, 657), (53, 61, 115), SCOUT),
        "turns": base.hq.text(image, ocr, (22, 725, 122, 747), {base.TURNS}, "TURNS: 0"),
        "ok": base.edit.editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
        "population": base.population_badge(image, ocr, (460, 145, 482, 169), 1),
        "inhabitants": base.citizen_portraits(image, 1),
    }
    if editor:
        paint["edit_base"] = base.edit.editor.button(image, ocr, (716, 294, 845, 319),
                                                     (734, 299, 826, 316), "EDIT BASE")
    elif {(103, 91, 181), (28, 80, 99)} & set(image.crop((718, 295, 842, 318)).getdata()):
        raise base.vision.VisionError("Classic Governor normal city still has the active editor button")
    economy["reserves"] = base.home.city_guards(image, ocr)["city_reserves"]
    return {"paint": paint, "private": economy}


def mineral_setup(image, ocr, step):
    if "amount" in step:
        amount = step["amount"]
    else:
        amount = base.pixels.text(image, (252, 374, 268, 386), base.edit.BLACK, ocr, compact=True)
        if not amount.isdecimal() or int(amount) < 10:
            raise base.vision.VisionError("Original Conquer fixture has no ready mineral stock")
    field = minerals.mineral_field(image, ocr, amount, step.get("draft", False))
    private = {"reserves": base.home.city_guards(image, ocr)["city_reserves"], "opening_field": field.copy()}
    if "amount" not in step:
        field.pop("value")
        field.pop("value_bounds")
    return {"paint": {"field": field, "year": base.city_year(image, ocr)}, "private": private}


def next_city(image, ocr, step, active):
    project = POD if active else SCOUT
    tabs = city_tabs(image, ocr, step["tab"])
    roster, icons = city_roster(image, ocr, True)
    economy = base.city_production_readback(image, ocr)
    if economy["turn_estimate"]["amount"] <= 0:
        raise base.vision.VisionError("Classic city should display a positive next-project estimate")
    paint = {
        "base": base.city.glyph(image, ocr, (396, 585, 633, 618), base.city.city.TITLE, base.create.COLONY),
        "year": base.hq.text(image, ocr, (180, 453, 251, 471), base.home.CITY_STATUS, "M.Y. 2102", "M.¥. 2102"),
        "governor": governor.strip(image, ocr, active, "CONQUER" if active else None),
        "tabs": tabs, "roster": roster, "queue": empty_queue(image, ocr),
        "project": base.city.glyph(image, ocr, (20, 640, 128, 657), (53, 61, 115), project),
        "production_grid": base.hq.bounds(image, (15, 657, 129, 724), governor.GRID_COLORS),
        "ok": base.edit.editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
        "inhabitants": base.citizen_portraits(image, 1),
    }
    if step["tab"] == "resource":
        paint["population"] = base.population_badge(image, ocr, (460, 145, 482, 169), 1)
    economy["reserves"] = base.home.city_guards(image, ocr)["city_reserves"]
    economy["supported_icons"] = icons
    return {"paint": paint, "private": economy}


def completed_map(image, ocr, show_notice, active):
    if all(image.getpixel((4, y)) == base.create.ROOT_MENU_BORDER for y in range(349, 511)):
        raise base.vision.VisionError("Classic Governor turn map menu is still visible")
    anchor = governor.map_anchor(image, ocr)
    paint = {
        "year": turn.label(image, ocr, (784, 726, 900, 741), "MISSION YEAR 2102", base.hud.TEAL_TEXT, compact=True),
        "population": base.caption_relative_badge(base.population_badge(image, ocr, anchor["base_marker"], 1), anchor["caption"]),
        "stack_frame": base.hq.bounds(image, (137, 702, 766, 761), {base.hud.GREEN_OUTLINE}),
        "base_flag": base.hq.bounds(image, (142, 705, 205, 755), base.hud.FLAG),
        "units": [],
    }
    for left in (210, 276):
        paint["units"].append({
            "flag": base.hq.bounds(image, (left, 707, left + 64, 740), base.hud.FLAG),
            "stats": base.hq.text(image, ocr, (left + 14, 741, left + 59, 756), STATS, "1-1-1"),
        })
    if base.hud.FLAG & set(image.crop((342, 707, 752, 740)).getdata()):
        raise base.vision.VisionError("Classic Governor turn map has unexpected extra unit slots")
    if show_notice:
        prefix = "GOVERNOR OF " if active else ""
        text = f"{prefix}GAIA'S LANDING BUILDS SCOUT PATROL."
        paint["completion"] = base.hq.text(image, ocr, (290, 584, 744, 603), {base.hud.TEAL_TEXT}, text,
                                           alternate=text.replace("'", "’"))
    private = {"anchor": anchor, "tile": base.create.tile_view(image, ocr),
               "reserves": base.hq.map_reserves(image, ocr)[1]}
    return {"paint": paint, "private": private}


def production_report(image, ocr, after_turn, active):
    hq, layout = base.hq, operations.layout
    if image.getpixel((206, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Original Governor Base Operations screen is not on Production")
    name = POD if after_turn and active else SCOUT
    text, ratio_bounds = hq.lab.text_from_palette(image, ocr, (720, 69, 771, 89), {layout.TEXT_GREEN}, (3, 4, 5))
    ratio = re.fullmatch(r"\((\d+)/(\d+)\)", text)
    if not ratio:
        raise base.vision.VisionError(f"Original Governor report has unreadable mineral stock {text!r}")
    stock, cost = map(int, ratio.groups())
    forecast, forecast_bounds = hq.lab.text_from_palette(image, ocr, (775, 69, 831, 89), {layout.TEXT_GREEN}, (3, 4, 5))
    turns = re.fullmatch(r"TURNS:\s*(\d+)", forecast)
    if not turns:
        raise base.vision.VisionError(f"Original Governor report has unreadable estimate {forecast!r}")
    remaining = int(turns[1])
    if cost != (30 if name == POD else 10):
        raise base.vision.VisionError(f"Original Governor report project cost differs for {name}")
    if after_turn:
        if not 0 < stock < cost or remaining <= 0:
            raise base.vision.VisionError("Original Governor has not started a new production cycle")
    elif stock != 11 or remaining != 0:
        raise base.vision.VisionError(f"Original shared pre-turn stock and forecast differ: {text!r}, {forecast!r}")
    row = {
        "bounds": hq.bounds(image, layout.ROW_REGION, {layout.ROW_EDGE}),
        "city": hq.text(image, ocr, (236, 61, 402, 76), {operations.BLUE}, base.create.COLONY),
        "status": hq.text(image, ocr, (235, 82, 385, 98), SALMON if active else {operations.BLUE},
                          "CONQUER" if active else "GOVERNOR OFF"),
        "project": hq.text(image, ocr, (487, 69, 574, 89), {operations.GREEN, layout.TEXT_GOLD}, name,
                           alternate="COLONY POX" if name == POD else None),
        "production": {"cost": cost, "meets_cost": stock >= cost, "ready": remaining == 0},
    }
    if not after_turn:
        row["production"]["stock"] = stock
        row["production"]["bounds"] = ratio_bounds
    year = 2102 if after_turn else 2101
    paint = {
        "title": hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS"),
        "controls": [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS],
        "panes": {label: hq.bounds(image, region, {color}) for label, (region, color) in layout.PANES.items()},
        "governor": operations.lower_tabs(image, ocr, "governor"),
        "row": row, "year": turn.label(image, ocr, (784, 726, 900, 741), f"MISSION YEAR {year}",
                                      base.hud.TEAL_TEXT, compact=True),
    }
    return {"paint": paint, "private": {"reserves": base.hq.map_reserves(image, ocr)[1],
                                       "stock": stock, "stock_bounds": ratio_bounds,
                                       "forecast": remaining, "forecast_bounds": forecast_bounds}}


def observe(image, ocr, menu_ocr, step, active):
    view = step["view"]
    if view == "ready-city":
        return ready_city(image, ocr, active, False)
    if view == "fixture-city":
        return ready_city(image, ocr, True, step.get("editor", False))
    if view == "fixture-minerals":
        return mineral_setup(image, ocr, step)
    if view in ("scenario", "warning", "base-menu"):
        return base.observe(image, ocr, menu_ocr, step)
    if view == "pre-map":
        point = governor.map_view(image, ocr)
        point["paint"]["turn_complete"] = {
            "label": turn.label(image, ocr, (833, 574, 977, 591), "TURN COMPLETE", base.hud.ORANGE_TEXT),
            "bounds": base.hq.bounds(image, (780, 569, 1019, 598), {base.hud.ORANGE_TEXT}),
        }
        return point
    if view == "turn-warning":
        paint = {"dialog": turn.warned(image, ocr, step.get("yes", False))}
        paint["year"] = turn.label(image, ocr, (784, 726, 900, 741), "MISSION YEAR 2101", base.hud.TEAL_TEXT, compact=True)
        return {"paint": paint, "private": {"reserves": base.hq.map_reserves(image, ocr)[1]}}
    if view == "post-map":
        return completed_map(image, ocr, step.get("notice", False), active)
    if view == "next-city":
        return next_city(image, ocr, step, active)
    if view == "report":
        return production_report(image, ocr, step.get("after_turn", False), active)
    return governor.observe(image, ocr, step)


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Governor turn differs from the frozen original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {"tile": base.create.tile_view(image, ocr), "anchor": governor.map_anchor(image, ocr),
                   "reserves": base.hq.map_reserves(image, ocr)[1]["amount"]}
    trace, private = [], {}
    for step in config["steps"]:
        base.moves.execute(driver, step["actions"])
        identity = step["id"]
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                     lambda im: observe(im, ocr, menu_ocr, step, config["governor_active"]))
        raw = point.pop("private")
        private[identity] = raw
        if not step.get("after_turn"):
            reserves = raw["reserves"]
            if (reserves["amount"] if isinstance(reserves, dict) else reserves) != opening["reserves"]:
                raise ProtocolError(f"Classic Governor turn changed pre-turn treasury at {identity}")
        if "tile" in raw:
            anchor = raw.get("anchor", raw.get("map_anchor"))
            if (raw["tile"]["coordinates"] != opening["tile"]["coordinates"] or
                    any(anchor[k] != opening["anchor"][k] for k in ("caption", "base_marker"))):
                raise ProtocolError(f"Classic Governor turn moved the observed starting tile/base at {identity}")
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    if trace[:8] != accepted["trace"][:8]:
        raise ProtocolError("Classic Governor turn differs from earlier original priority setup")
    if private["next-project-report"]["forecast"] != private["post-turn-city"]["turn_estimate"]["amount"]:
        raise ProtocolError("Classic Governor next-project estimate differs between city and Base Operations")
    (folder / "private-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {
        "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
        "preserved": {"selected_tile": True, "map_base_anchor": True, "pre_turn_treasury": True},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected both declared Classic Governor turn cases")
    prior = validate_observations(read_json(PREFIX), read_json(governor.CASES))
    initial = fingerprint()
    metadata = None
    results = []
    args.artifacts.mkdir(parents=True, exist_ok=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        menu_ocr = base.edit.menus.glyphs.IngameMenuVision()
        close.callback(menu_ocr.close)
        for case in request["cases"]:
            config = case["input"]
            folder = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
            print(f"Private original Governor turn frames: {folder}", file=sys.stderr, flush=True)
            driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
            try:
                result = capture(driver, ocr, menu_ocr, folder, config, prior[config["governor_prefix"]])
                observed = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                                ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
            finally:
                driver.close()
            if metadata is not None and metadata != observed:
                raise ProtocolError("Classic Governor turn cases used different original executable receipts")
            metadata = observed
            results.append({"id": case["id"], "status": "ok", "output": result})
    if initial != fingerprint():
        raise ProtocolError("Classic Governor turn recorder changed during capture")
    write_response(metadata, results)


if __name__ == "__main__":
    main()
