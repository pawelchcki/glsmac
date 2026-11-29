#!/usr/bin/env python3
"""Trace the original Classic city Governor strip and current production choices."""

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
from ui import classic_base_operations_original as operations
from ui import classic_scenario_base_minerals_original as minerals
from ui import classic_scenario_base_population_original as base


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-city-governor.json"
CITY_EVIDENCE = DIRECTORY / "observations/smac-gog-classic-city-production-locations.json"
GOVERNOR_OFF = {(68, 32, 12), (136, 12, 12)}
HIGHLIGHT = {(228, 120, 24), (235, 92, 0)}
ORANGE_TEXT = (228, 104, 24)
OFF_TEXT = (232, 64, 20)
RED_GRID = {(232, 64, 20), (212, 24, 24)}
GRID_COLORS = minerals.CELL_COLORS | RED_GRID
OBJECTIVES = {"governor-explore": "EXPLORE", "governor-discover": "DISCOVER",
              "governor-build": "BUILD", "governor-conquer": "CONQUER"}


def fingerprint():
    digest = hashlib.sha256((minerals.fingerprint() + operations.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, CITY_EVIDENCE):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def strip(image, ocr, active, focus):
    measured = {}
    for control, area, normal in base.city.UPPER_CONTROLS[:7]:
        details = {}
        if control in OBJECTIVES:
            selected = sum(pixel in HIGHLIGHT for pixel in image.crop(area).getdata()) > 500
            name = OBJECTIVES[control]
            if selected != (name == focus):
                raise base.vision.VisionError(f"Original Governor objective {name} highlight differs")
            colors = HIGHLIGHT if selected else normal
            details["selected"] = selected
            ink = base.edit.BLACK if selected else ORANGE_TEXT
        elif control == "governor":
            enabled = sum(pixel in normal for pixel in image.crop(area).getdata()) > 500
            if enabled != active:
                raise base.vision.VisionError("Original Governor automation state differs")
            colors = normal if enabled else GOVERNOR_OFF
            name = "GOVERNOR"
            details["enabled"] = enabled
            ink = base.edit.BLACK if enabled else OFF_TEXT
        else:
            measured[control] = {"bounds": base.hq.bounds(image, area, normal)}
            continue
        left, _, right, _ = area
        details["label"] = base.hq.text(image, ocr, (left + 8, 74, right - 6, 90), {ink}, name)
        details["bounds"] = base.hq.bounds(image, area, colors)
        measured[control] = details
    return measured


def city_view(image, ocr, step):
    active, project = step["active"], step["project"]
    if image.getpixel((321, 306)) not in base.city.city.SELECTED_TAB:
        raise base.vision.VisionError("Classic Governor city Resource tab is not selected")
    controls = {identity: base.hq.bounds(image, box, colors) for identity, box, colors in
                (*base.city.UPPER_CONTROLS[7:], *base.city.LOWER_CONTROLS)}
    panes = {identity: base.hq.bounds(image, box, colors) for identity, box, colors in base.city.PANES}
    production = {
        "project": base.city.glyph(image, ocr, (20, 640, 128, 657), (53, 61, 115), project),
        "grid": base.hq.bounds(image, (15, 657, 129, 724), GRID_COLORS),
        "illustration": base.spatial.measure_bounds(image, (20, 579, 128, 641),
                                                    lambda pixel: pixel not in {(0, 0, 0), (13, 23, 36)}),
        "queue_rows": [base.hq.bounds(image, (147, top, 234, top + 14), {(36, 91, 110)})
                       for top in range(600, 699, 14)],
    }
    raw = base.city_production_readback(image, ocr)
    if project == "FORMERS":
        count = sum(image.getpixel((22 + 11 * col, y)) == minerals.STOCK_COLORS[row]
                    for row, y in enumerate((663, 700)) for col in range(10))
        raw["stock_grid"] = minerals.stock_grid(image, count)
    if project == "SCOUT PATROL":
        production["turns"] = base.hq.text(image, ocr, (22, 725, 122, 747), {base.TURNS}, "TURNS: 0")
        raw["red_grid_bounds"] = base.hq.bounds(image, (15, 690, 131, 724), RED_GRID)
        production["red_cells_visible"] = True
    paint = {
        "base": base.city.glyph(image, ocr, (396, 585, 633, 618), base.city.city.TITLE, base.create.COLONY),
        "governor": strip(image, ocr, active, step.get("focus")), "controls": controls,
        "panes": panes, "selected_tab": "resource", "production": production, "year": base.city_year(image, ocr),
        "population": base.population_badge(image, ocr, (460, 145, 482, 169), 1),
        "inhabitants": base.citizen_portraits(image, 1),
    }
    raw["reserves"] = base.home.city_guards(image, ocr)["city_reserves"]
    return {"paint": paint, "private": raw}


def map_anchor(image, ocr):
    color = base.create.MAP_LABEL
    left, top, right, bottom = base.hq.bounds(image, (307, 8, 767, 510), {color})
    caption = base.landing.caption(image, ocr, base.pixels, (left - 3, top - 1, right + 3, top + 12),
                                   base.create.COLONY, color, compact=True)
    cx = caption["bounds"][0]
    marker = base.hq.bounds(image, (cx - 12, max(0, top - 82), cx + 6, top - 23), base.hud.FLAG)
    region = (left - 3, top + 12, right + 3, bottom + 1)
    production = {"bounds": base.hq.bounds(image, region, {color})}
    try:
        production["visible_text"] = base.hq.lab.text_from_palette(image, ocr, region, {color}, (3, 4, 5))[0]
    except base.vision.VisionError:
        production["visible_text"] = None
    return {"caption": caption, "base_marker": marker, "production": production}


def map_view(image, ocr):
    if all(image.getpixel((4, y)) == base.create.ROOT_MENU_BORDER for y in range(349, 511)):
        raise base.vision.VisionError("Classic Governor route gameplay menu is still open")
    anchor = map_anchor(image, ocr)
    population = base.population_badge(image, ocr, anchor["base_marker"], 1)
    paint = {"map_population": base.caption_relative_badge(population, anchor["caption"]),
             **base.edit.scout(image, ocr, "VERY GREEN (+)")}
    private = {"map_anchor": anchor, "tile": base.create.tile_view(image, ocr),
               "scout_portrait": paint["unit"].pop("portrait")}
    paint["year"] = base.landing.caption(image, ocr, base.pixels, (784, 726, 900, 741), "MISSION YEAR 2101",
                                          base.hud.TEAL_TEXT, compact=True)
    paint["energy"], private["reserves"] = base.hq.map_reserves(image, ocr)
    return {"paint": paint, "private": private}


def report_view(image, ocr):
    layout, hq = operations.layout, base.hq
    if image.getpixel((300, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Base Operations Production tab is not active")
    raw, stock_bounds = hq.lab.text_from_palette(image, ocr, (720, 69, 775, 89), {layout.TEXT_GREEN}, (3, 4, 5))
    count = re.fullmatch(r"\((\d+)/(\d+)\)", raw)
    if not count or int(count[2]) != 10 or int(count[1]) < int(count[2]):
        raise base.vision.VisionError(f"Original Scout stock/cost differ: {raw!r}")
    footer, reserves = operations.campaign_footer(image, ocr)
    paint = {
        "title": hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS"),
        "controls": [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS],
        "panes": {name: hq.bounds(image, region, {color}) for name, (region, color) in layout.PANES.items()},
        "governor": operations.lower_tabs(image, ocr, "governor"),
        "row": {
            "bounds": hq.bounds(image, layout.ROW_REGION, {layout.ROW_EDGE}),
            "city": hq.text(image, ocr, (236, 61, 402, 76), {operations.BLUE}, base.create.COLONY),
            "status": hq.text(image, ocr, (235, 82, 385, 98), {operations.BLUE}, "GOVERNOR OFF"),
            "project": hq.text(image, ocr, (487, 68, 576, 89), {operations.GREEN}, "SCOUT PATROL"),
            "stock": {"cost": int(count[2]), "meets_cost": int(count[1]) >= int(count[2]), "bounds": stock_bounds},
            "turns": hq.text(image, ocr, (775, 69, 830, 89), {layout.TEXT_GREEN}, "TURNS: 0"),
        },
        "campaign_footer": footer,
    }
    return {"paint": paint, "private": {"reserves": reserves, "production_stock": int(count[1])}}


def observe(image, ocr, step):
    view = step["view"]
    if view == "city-tour":
        return {"paint": {"city": base.city.city_view(image, ocr, tour=True)},
                "private": {"reserves": base.home.city_guards(image, ocr)["city_reserves"]}}
    if view == "city":
        return city_view(image, ocr, step)
    if view == "map":
        return map_view(image, ocr)
    return report_view(image, ocr)


def capture(driver, ocr, folder, config, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Governor route differs from the original frozen landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {
            "tile": base.create.tile_view(image, ocr), "reserves": base.hq.map_reserves(image, ocr)[1]["amount"],
            "anchor": map_anchor(image, ocr),
        }
    trace, private = [], {}
    for step in config["steps"]:
        base.moves.execute(driver, step["actions"])
        identity = step["id"]
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png", lambda im: observe(im, ocr, step))
        details = point.pop("private")
        private[identity] = details
        reserves = details["reserves"]
        if (reserves["amount"] if isinstance(reserves, dict) else reserves) != opening["reserves"]:
            raise ProtocolError(f"Original Governor route changed treasury at {identity}")
        if "tile" in details:
            anchor = details["map_anchor"]
            if details["tile"] != opening["tile"] or any(anchor[k] != opening["anchor"][k] for k in ("caption", "base_marker")):
                raise ProtocolError(f"Original Governor route changed map tile or base marker at {identity}")
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    tour = accepted["trace"][0]["locations"]
    if trace[0]["paint"]["city"] != {key: val for key, val in tour.items() if key not in ("space", "size")}:
        raise ProtocolError("Classic Governor city Tour differs from prior original inspection")
    opening_stock = private["default-city"]["stock_grid"]
    if any(private[key]["stock_grid"] != opening_stock for key in ("default-governor-off", "off-formers-reopened")):
        raise ProtocolError("Original first Governor deactivation did not preserve Formers stock")
    (folder / "private-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {
        "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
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
        raise ProtocolError("Expected the declared Classic city Governor case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(CITY_EVIDENCE), read_json(base.city.CASES))[config["city_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-city-governor-", dir=args.artifacts))
    print(f"Private original city Governor frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        result = capture(driver, ocr, folder, config, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic city Governor recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
