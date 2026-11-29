#!/usr/bin/env python3
"""Observe original Classic Scout movement and the ordinary Set Home Base order."""

import argparse
from contextlib import ExitStack
import ctypes
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_headquarters_relocation_original as relocation
from ui import classic_menu_modes_original as menus
from ui import classic_preferences_gamma_original as preferences
from ui import classic_queue_template_original as queue
from ui import classic_queued_facility_original as production


base, scope, hq = queue.base, queue.scope, queue.hq
editor = scope.editor
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-home-transfer.json"
ORIGIN, TARGET = scope.NAMES
ACTION = "SET HOME BASE"
SCOUT = "SCOUT PATROL"


def fingerprint():
    digest = hashlib.sha256(relocation.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, scope.CASES, Path(menus.__file__), Path(preferences.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def tile_readback(image, ocr):
    field = b"tessedit_char_whitelist"
    set_option = ocr.tess.TessBaseAPISetVariable
    set_option.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
    set_option.restype = ctypes.c_int
    if not set_option(ocr.handle, field, b"0123456789(),"):
        raise base.vision.VisionError("Could not isolate original map coordinate digits")
    try:
        label, bounds = hq.lab.text_from_palette(image, ocr, (183, 679, 239, 694), {base.hud.GREEN_TEXT}, (3, 4, 5))
    finally:
        set_option(ocr.handle, field, b"")
    match = re.fullmatch(r"\((\d+),(\d+)\)", label.replace(" ", ""))
    if not match:
        raise base.vision.VisionError(f"Classic Scout map coordinates are unreadable: {label!r}")
    return {"coordinates": [int(value) for value in match.groups()], "glyph": label, "bounds": bounds}


def scout(image, ocr, menu, step):
    lines = (
        ("name", SCOUT, (28, 638, 124, 654)), ("stats", "(1-1-1)", (32, 652, 118, 668)),
        ("morale", "VERY GREEN (+)", (10, 668, 126, 683)), ("home", step["home"], (10, 681, 123, 696)),
        ("moves", "MOVES:1", (10, 696, 126, 710)), ("order", "NO ORDERS", (10, 707, 131, 725)),
    )
    paint = {name: base.landing.caption(image, ocr, base.pixels, area, label, base.hud.GREEN_TEXT, compact=True)
             for name, label, area in lines}
    position = step["at"]
    left = 142 if position == "field" else 208
    paint["stack"] = {
        "frame": hq.bounds(image, (137, 702, 766, 761), {base.hud.GREEN_OUTLINE}),
        "flag": hq.bounds(image, (left, 706, left + 65, 739), base.hud.FLAG),
        "stats": hq.text(image, ocr, (left + 11, 741, left + 61, 756), production.prior.STATS, "1-1-1"),
    }
    paint["location"] = {"tile": position, "steps_from_origin": ("source", "field", "target").index(position)}
    paint["year"] = production.campaign(image, ocr, step["year"])
    child = step.get("menu")
    if child == "action":
        panel = menus.menu_projection(image, menu, 4)
        rows = [row for row in panel["child"]["rows"] if row.get("label") == ACTION]
        if len(rows) != (0 if position == "field" else 1):
            raise base.vision.VisionError("Classic Scout Set Home Base visibility differs")
        for row in rows:
            if row["tone"] != "light":
                raise base.vision.VisionError("Classic Set Home Base row is unavailable")
            row["shortcut"] = hq.text(image, ocr, row["right_glyph_bounds"], {(176, 212, 235)}, "CTRL+H")
        paint["menu"] = panel
    elif child == "root":
        paint["menu"] = menus.menu_projection(image, menu, None)
    elif base.edit.menus.observe(image, menu)["headers"]:
        raise base.vision.VisionError("Original Scout map still has the menu open")
    paint["energy"], reserves = hq.map_reserves(image, ocr)
    return {"paint": paint, "private": {"tile": tile_readback(image, ocr), "reserves": reserves}}


def city(image, ocr, step):
    name = scope.NAMES[step["city"]]
    mineral_text, mineral_bounds = hq.lab.text_from_palette(image, ocr, (454, 353, 511, 366), {base.MINERALS}, (3, 4, 5))
    flow = re.fullmatch(r"(\d{3})\s*-\s*000", mineral_text)
    if not flow:
        raise base.vision.VisionError(f"Classic Scout city mineral intake/use differs: {mineral_text!r}")
    area = (787, 598, 1012, 755)
    support = lambda pixel: pixel not in base.home.PANE_BACKGROUND
    has_support = any(map(support, image.crop(area).getdata()))
    if has_support != step["supported"]:
        raise base.vision.VisionError("Classic Scout city's visible support roster differs")
    stationary = hq.bounds(image, (242, 698, 766, 764), {base.city.city.OUTLINE})
    area_stationed = (246, 705, 763, 749)
    has_unit = bool(base.hud.FLAG & set(image.crop(area_stationed).getdata()))
    if has_unit != step["stationed"]:
        raise base.vision.VisionError("Classic Scout city's stationed unit count differs")
    local_unit = None
    if has_unit:
        flag = hq.bounds(image, area_stationed, base.hud.FLAG)
        if not (248 <= flag[0] < flag[2] <= 278):
            raise base.vision.VisionError("Classic Scout city shows unexpected stationed unit slots")
        local_unit = {"flag": flag, "stats": hq.text(image, ocr, (253, 744, 299, 759), production.prior.STATS, "1-1-1")}
    support_image = base.spatial.measure_bounds(image, area, support) if has_support else None
    if support_image and not (882 <= support_image[0] < support_image[2] <= 914 and 650 <= support_image[1] < support_image[3] <= 694):
        raise base.vision.VisionError("Classic Scout city shows unexpected support icons")
    if editor.NORMAL & set(image.crop((718, 295, 842, 318)).getdata()):
        raise base.vision.VisionError("Classic Scout city unexpectedly shows the Scenario Editor")
    year = step.get("year", 2101)
    paint = {
        "name": base.city.glyph(image, ocr, (390, 585, 640, 618), base.city.city.TITLE, name),
        "year": hq.text(image, ocr, (180, 453, 251, 471), base.home.CITY_STATUS, f"M.Y. {year}", f"M.¥. {year}"),
        "project": hq.text(image, ocr, (13, 640, 132, 657), {(53, 61, 115)}, step["project"]),
        "tabs": production.prior.city_tabs(image, ocr, step.get("tab", "resource")),
        "mineral_flow": {"bounds": mineral_bounds, "consumption": 0},
        "governor": scope.governor.strip(image, ocr, step.get("active", False), None),
        "queue": queue.read_queue(image, ocr, [], None),
        "stationed": {"frame": stationary, "units": [local_unit] if local_unit else []},
        "support": {
            "title": hq.text(image, ocr, (805, 573, 994, 595), {base.home.BLUE}, "FORCES SUPPORTED"),
            "frame": hq.bounds(image, (782, 569, 1018, 764), {base.city.city.OUTLINE}),
            "units": [{"slot": 1, "unit": SCOUT}] if support_image else [],
        },
        "arrows": {"previous": hq.bounds(image, (265, 580, 292, 620), editor.NORMAL),
                   "next": hq.bounds(image, (733, 580, 759, 620), editor.NORMAL)},
        "ok": editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
    }
    raw = {"reserves": base.home.city_guards(image, ocr)["city_reserves"], "mineral_intake": int(flow[1]),
           "support_icon_bounds": support_image}
    if step.get("measure_stock"):
        minerals = production.minerals
        count = sum(image.getpixel((22 + col * 11, y)) == minerals.STOCK_COLORS[row]
                    for row, y in enumerate((663, 700)) for col in range(10))
        grid = minerals.stock_grid(image, count)
        paint["stock_grid"] = {"capacity": len(grid["cells"]), "cells": [cell["bounds"] for cell in grid["cells"]]}
        raw["stock"] = grid["stock"]
    elif "stock" in step:
        paint["stock_grid"] = production.minerals.stock_grid(image, step["stock"])
    return {"paint": paint, "private": raw}


def report(image, ocr):
    layout = scope.layout
    if image.getpixel((206, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Classic Scout route Base Operations lost the Production tab")
    rows, stocks = [], []
    for index, name in enumerate(scope.NAMES):
        dy = 42 * index
        text, bounds = hq.lab.text_from_palette(image, ocr, (710, 69 + dy, 772, 89 + dy), {layout.TEXT_GREEN}, (3, 4, 5))
        amount = re.fullmatch(r"\((\d+)/20\)", text)
        if not amount:
            raise base.vision.VisionError(f"Classic Scout route Formers stock is unreadable: {text!r}")
        stocks.append(int(amount[1]))
        rows.append({
            "bounds": hq.bounds(image, (190, 56 + dy, 835, 101 + dy), {layout.ROW_EDGE}),
            "name": hq.text(image, ocr, (236, 61 + dy, 402, 77 + dy), {scope.operations.BLUE}, name),
            "project": hq.text(image, ocr, (487, 69 + dy, 612, 89 + dy), {scope.operations.GREEN, layout.TEXT_GOLD}, "FORMERS"),
            "status": hq.text(image, ocr, (235, 82 + dy, 385, 98 + dy), {scope.operations.BLUE}, "GOVERNOR OFF"),
            "stock": {"cost": 20, "bounds": bounds},
        })
    return {"paint": {
        "title": hq.text(image, ocr, (400, 6, 650, 28), {scope.operations.BLUE}, "GAIAN BASE OPERATIONS"),
        "controls": [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS],
        "panes": {name: hq.bounds(image, region, {color}) for name, (region, color) in layout.PANES.items()},
        "rows": rows, "year": production.campaign(image, ocr, 2103),
    }, "private": {"reserves": hq.map_reserves(image, ocr)[1], "stocks": stocks}}


def observe(image, ocr, menu, step):
    view = step["view"]
    if view == "scout":
        return scout(image, ocr, menu, step)
    if view == "city":
        return city(image, ocr, step)
    if view == "picker":
        return relocation.picker(image, ocr, step)
    if view == "report":
        return report(image, ocr)
    if view == "preferences":
        paint = preferences.preferences(image, ocr, "basic")
        row, = (row for row in paint["rows"] if row["label"] == "TUTORIAL MESSAGES.")
        if row["checked"] != step["tutorial"]:
            raise base.vision.VisionError("Classic Scout route tutorial checkbox state differs")
        return {"paint": paint}
    raise ProtocolError(f"Unknown Classic Scout transfer viewpoint {view}")


def dry_tile(image, ocr, destination):
    elevation = base.pixels.text(image, (143, 618, 238, 637), base.hud.GREEN_TEXT, ocr, compact=True)
    if not elevation.startswith(("ELEV:", "OCEANSHELF", "OCEAN", "DEEP")):
        raise base.vision.VisionError(f"Classic Scout route elevation is unreadable: {elevation!r}")
    feature_area = (143, 650, 238, 666)
    has_feature = base.hud.GREEN_TEXT in set(image.crop(feature_area).getdata())
    additional_ink = base.hud.GREEN_TEXT in set(image.crop((143, 666, 238, 679)).getdata())
    viable = elevation.startswith("ELEV:") and (not has_feature or (destination and not additional_ink))
    return {"tile": tile_readback(image, ocr) if viable else None, "terrain": elevation, "usable": viable}


def find_route(driver, ocr, folder, origin, choices):
    queue.execute(driver, ["v"])
    tested = []
    for index, (outbound, inbound, dx, dy) in enumerate(choices):
        if not 0 <= origin[1] + dy < 80:
            continue
        midpoint = [(origin[0] + dx // 2) % 80, origin[1] + dy // 2]
        destination = [(origin[0] + dx) % 80, origin[1] + dy]
        path = []
        for ordinal, (action, coords) in enumerate(zip(outbound, (midpoint, destination), strict=True), 1):
            queue.execute(driver, [action])
            state = base.landing.settled(driver, ocr, folder / f"route-{index}-{ordinal}.png",
                                         lambda image: dry_tile(image, ocr, ordinal == 2))
            path.append(state)
            if not state["usable"]:
                break
            if state["tile"]["coordinates"] != coords:
                raise ProtocolError("Classic Scout transfer cursor did not match the declared map offset")
        tested.append(path)
        (folder / "private-plot-search.json").write_text(json.dumps(tested, indent=2) + "\n")
        if len(path) == 2 and all(state["usable"] for state in path):
            return {"terrain": "land", "steps_from_capital": 2}, {
                **path[-1], "tiles": {"source": origin, "field": midpoint, "target": destination}, "moves": outbound,
            }
        queue.execute(driver, inbound[:len(path)])
        restored = base.landing.settled(driver, ocr, folder / f"route-{index}-return.png",
                                        lambda image: tile_readback(image, ocr))
        if restored["coordinates"] != origin:
            raise ProtocolError("Classic Scout plot search did not return to the original home tile")
    raise ProtocolError("Classic Scout transfer found no verified two-step dry path")


def founding(driver, ocr, folder, config, accepted):
    prefix, trace, raw = queue.capture_founding(driver, ocr, folder, {**config, "steps": config["steps"][:3]}, accepted)
    for step in config["steps"][3:12]:
        identity, view = step["id"], step["view"]
        if view == "find-plot":
            queue.execute(driver, step["actions"])
            paint, details = find_route(driver, ocr, folder, raw["stock-map"]["tile"]["coordinates"], config["plots"])
            point = {"size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "paint": paint}
        else:
            actions = [raw["pod-ready-editor-off"]["sprite"]["click"] if action == {"click": "pod-sprite"}
                       else action for action in step["actions"]]
            if identity == "build-name-default":
                placement, command = actions
                actions = [placement, "a", command]
            queue.execute(driver, actions)
            point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                         lambda image: scope.observe(image, ocr, step))
            details = point.pop("private", {})
            if view == "pod-ready" and details["tile"]["coordinates"] != raw["build-site"]["tile"]["coordinates"]:
                raise ProtocolError("Classic founding Pod differs from the verified route endpoint")
        raw[identity] = details
        trace.append({"id": identity, "view": view, **point})
        if trace[-1] != accepted["trace"][len(trace) - 1]:
            raise ProtocolError(f"Classic Scout transfer differs from the accepted founding at {identity}")
    return prefix, trace, raw


def treasury(private, identity):
    return production.unit_turn.amount(private[identity]["reserves"])


def capture(driver, ocr, menu, folder, config, original_founding, accepted):
    prefix, trace, setup = founding(driver, ocr, folder, original_founding, accepted)
    route, private = setup["build-site"], {}
    for step in config["steps"]:
        identity = step["id"]
        actions = [route["moves"][action["move"] - 1] if isinstance(action, dict) else action for action in step["actions"]]
        queue.execute(driver, actions)
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                     lambda image: observe(image, ocr, menu, step))
        raw = point.pop("private", {})
        if "at" in step and raw["tile"]["coordinates"] != route["tiles"][step["at"]]:
            raise ProtocolError(f"Classic Scout is not at the verified route tile at {identity}")
        private[identity] = raw
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    before = treasury(private, "target-action")
    if any(treasury(private, step) != before for step in (
        "target-before-support", "source-before-support", "target-home-set", "target-after-support",
        "source-after-support", "production-reread",
    )):
        raise ProtocolError("Classic Scout rehoming changed the treasury within one Mission Year")
    if private["source-before-support"]["support_icon_bounds"] != private["target-after-support"]["support_icon_bounds"]:
        raise ProtocolError("Classic Scout transfer did not preserve the measured support icon bounds within the run")
    for index, name in enumerate(("source", "target")):
        before_city, after_city = (private[f"{name}-{phase}-support"] for phase in ("before", "after"))
        if before_city["mineral_intake"] != after_city["mineral_intake"]:
            raise ProtocolError(f"Classic Scout transfer changed {name} mineral intake during the exchange")
        stocks = (before_city["stock"], after_city["stock"], private["production-before"]["stocks"][index],
                  private["production-reread"]["stocks"][index])
        if len(set(stocks)) != 1:
            raise ProtocolError(f"Classic Scout transfer changed {name} stock during the exchange: {stocks}")
    (folder / "private-readbacks.json").write_text(json.dumps({"founding": setup, "steps": private}, indent=2) + "\n")
    return {"prefix": prefix, "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "trace": trace,
            "guards": {"same_treasury_during_rehoming": True, "observed_route_tiles": 3,
                       "same_support_icon_bounds_within_run": True, "same_city_minerals_during_rehoming": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Classic Scout transfer case")
    case, = request["cases"]
    config = case["input"]
    prior = read_json(scope.CASES)
    setup, = (entry["input"] for entry in prior["cases"] if entry["id"] == config["founding_prefix"])
    accepted = validate_observations(read_json(queue.FOUNDING), prior)[config["founding_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-home-transfer-", dir=args.artifacts))
    print(f"Private original Classic Scout transfer: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        menu = base.edit.menus.glyphs.IngameMenuVision()
        close.callback(menu.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, menu, folder, config, setup, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic Scout transfer recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
