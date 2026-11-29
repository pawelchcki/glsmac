#!/usr/bin/env python3
"""Observe original Classic Stockpile Energy and a Formers turn from one save."""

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
from ui import classic_queued_facility_original as shared
from ui import classic_queue_persistence_original as persistence


base, prior, queue, hq = shared.base, shared.prior, shared.queue, shared.hq
editor, operations, layout = shared.editor, shared.operations, shared.layout
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-stockpile-energy.json"
STOCKPILE = "STOCKPILE ENERGY"
FORMERS = "FORMERS"
OPENING_STEPS = 5


def fingerprint():
    digest = hashlib.sha256((shared.fingerprint() + persistence.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, prior.CASES, shared.PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def city_project(image, ocr, project):
    if project == FORMERS:
        return hq.text(image, ocr, (13, 640, 132, 657), {(53, 61, 115)}, project)
    return {"label": project, "lines": [
        hq.text(image, ocr, (20, top, 128, bottom), {(235, 235, 235)}, line)
        for top, bottom, line in ((640, 655, "STOCKPILE"), (655, 670, "ENERGY"))
    ]}


def city(image, ocr, step):
    stockpile = step["project"] == STOCKPILE
    edit_base = bool(editor.NORMAL & set(image.crop((718, 295, 842, 318)).getdata()))
    if edit_base != step.get("editor", False):
        raise base.vision.VisionError("Classic Stockpile city Editor button differs")
    intakes, resources = shared.facilities.city_intakes(image, ocr)
    if resources["minerals"]["amount"] != 2:
        raise base.vision.VisionError("Classic Stockpile city does not show the fixture's two mineral intake")
    roster, support = prior.city_roster(image, ocr, False)
    year = step.get("year", 2101)
    bonus = int(stockpile and year == 2102)
    bonus_area = (602, 443, 620, 460)
    gold = (232, 212, 140)
    digits, bonus_bounds = hq.lab.text_from_palette(image, ocr, bonus_area, {gold}, (3, 4, 5))
    if digits != f"{bonus}{'*' if stockpile else ''}":
        raise base.vision.VisionError(f"Classic Stockpile city Economy bonus reads {digits!r}")
    paint = {
        "name": hq.text(image, ocr, (392, 585, 634, 619), {queue.city.TITLE}, base.create.COLONY),
        "year": hq.text(image, ocr, (180, 453, 251, 471), base.home.CITY_STATUS, f"M.Y. {year}", f"M.¥. {year}"),
        "energy_label": hq.text(image, ocr, (181, 470, 222, 487), base.home.CITY_STATUS, "ENERGY:", "ENEROY:"),
        "project": city_project(image, ocr, step["project"]),
        "population": base.population_badge(image, ocr, (460, 145, 482, 169), 1),
        "inhabitants": base.citizen_portraits(image, 1),
        "facilities": shared.facilities.facility_list(image, ocr, False),
        "intakes": intakes,
        "minerals_intake": resources["minerals"],
        "economy": {
            "label": hq.text(image, ocr, (344, 444, 426, 458), {gold}, "ECONOMY"),
            "bonus": {"amount": bonus, "marked": stockpile, "bounds": bonus_bounds},
        },
        "tabs": prior.city_tabs(image, ocr, "resource"),
        "queue": queue.read_queue(image, ocr, [], None),
        "governor": shared.governor.strip(image, ocr, False, None),
        "roster": roster,
        "ok": editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
    }
    if stockpile:
        paint["project"]["icon_bounds"] = base.spatial.measure_bounds(
            image, (20, 578, 128, 640), lambda color: color not in {(0, 0, 0), (13, 23, 36)},
        )
    else:
        paint["stock_grid"] = shared.minerals.stock_grid(image, step["stock"])
    if edit_base:
        paint["edit_base"] = editor.button(image, ocr, (716, 294, 845, 319), (734, 299, 826, 316), "EDIT BASE")
    return {"paint": paint, "private": {"intakes": resources, "support": support,
                                       "reserves": base.home.city_guards(image, ocr)["city_reserves"]}}


def report(image, ocr, step):
    if image.getpixel((206, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Classic Stockpile report lost the Production tab")
    stock = step["stock"]
    project = step["project"]
    cost, turns = (0, 0) if project == STOCKPILE else (20, 4 if stock == 12 else 3)
    ratio = hq.text(image, ocr, (703, 69, 772, 90), {layout.TEXT_GREEN}, f"({stock}/{cost})")
    forecast = hq.text(image, ocr, (818, 69, 832, 89), {layout.TEXT_GREEN}, str(turns), scales=(4, 5, 6))
    report_value, _ = hq.lab.text_from_palette(image, ocr, (478, 599, 642, 620), {operations.GREEN}, (3, 4, 5))
    result = re.fullmatch(r"ENER[GS]Y RESERVES:\s*(\d+)", report_value)
    hud_label, reserves = hq.map_reserves(image, ocr)
    if not result or int(result[1]) != reserves["amount"]:
        raise base.vision.VisionError(f"Classic Stockpile Base Operations and map treasury differ: {report_value!r}")
    paint = {
        "title": hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS"),
        "controls": [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS],
        "panes": {label: hq.bounds(image, box, {color}) for label, (box, color) in layout.PANES.items()},
        "governor": operations.lower_tabs(image, ocr, "governor"),
        "year": shared.campaign(image, ocr, step.get("year", 2101)),
        "reserve_label": hq.text(image, ocr, (479, 601, 597, 621), {operations.GREEN}, "ENERGY RESERVES:",
                                 alternate="ENERSY RESERVES:"),
        "hud_energy": hud_label,
        "row": {
            "bounds": hq.bounds(image, layout.ROW_REGION, {layout.ROW_EDGE}),
            "city": hq.text(image, ocr, (236, 61, 402, 76), {operations.BLUE}, base.create.COLONY),
            "status": hq.text(image, ocr, (235, 82, 385, 98), {operations.BLUE}, "GOVERNOR OFF"),
            "project": hq.text(image, ocr, (487, 69, 612, 89), {operations.GREEN, layout.TEXT_GOLD}, project),
            "stock_display": {"amount": stock, "cost": cost, "bounds": ratio["bounds"]},
            "turns": {"amount": turns, "bounds": forecast["bounds"]},
        },
    }
    return {"paint": paint, "private": {"reserves": reserves}}


def map_view(image, ocr, step):
    anchor = shared.governor.map_anchor(image, ocr)
    name = step["project"]
    x, y, _, _ = anchor["caption"]["bounds"]
    x1, x2 = (14, 69) if name == FORMERS else (-10, 89)
    project = hq.text(image, ocr, (x + x1, y + 13, x + x2, y + 26), {base.create.MAP_LABEL}, f"({name})")
    left, top, right, bottom = project["bounds"]
    energy_label, reserves = hq.map_reserves(image, ocr)
    scout = base.edit.scout(image, ocr, "VERY GREEN (+)")
    scout["unit"].pop("portrait")
    return {"paint": {
        "caption": {"label": anchor["caption"]["label"], "bounds": [0, 0, anchor["caption"]["bounds"][2] - x,
                                                                    anchor["caption"]["bounds"][3] - y],
                    "space": "base-caption-top-left-pixels"},
        "project": {"label": name, "bounds": [left - x, top - y, right - x, bottom - y],
                    "space": "base-caption-top-left-pixels"},
        "year": shared.campaign(image, ocr, step.get("year", 2101)), "energy": energy_label,
        "scout": scout["unit"],
    }, "private": {"anchor": anchor, "tile": base.create.tile_view(image, ocr), "reserves": reserves}}


def picker(image, ocr, step):
    result = base.city.production_view(image, ocr, step["focus"])
    for card in result["cards"]:
        if card["option"]:
            card["option"].pop("detail_bounds")
    strip = {queue.picker.DETAIL_COLOR}
    result["stockpile"] = {
        "rate": hq.text(image, ocr, (590, 149, 706, 162), strip, "1 ENERGY PER TURN"),
        "conversion": hq.text(image, ocr, (590, 161, 706, 173), strip, "MINERALS TO ENERGY"),
    }
    return {"paint": result}


def observe(image, ocr, menu, step):
    view = step["view"]
    if view == "city":
        return city(image, ocr, step)
    if view == "map":
        return map_view(image, ocr, step)
    if view == "picker":
        return picker(image, ocr, step)
    if view == "report":
        return report(image, ocr, step)
    if view in ("save", "load", "summary"):
        return persistence.read_visual(image, ocr, step)
    if view == "turn-warning":
        return {"paint": {"dialog": prior.turn.warned(image, ocr, step.get("yes", False)),
                           "year": shared.campaign(image, ocr, 2101)},
                "private": {"reserves": hq.map_reserves(image, ocr)[1]}}
    if view in ("warning", "scenario"):
        paint = editor.read_frame(image, ocr, menu, step)
        paint["year"] = shared.campaign(image, ocr, 2102)
        return {"paint": paint, "private": {"reserves": hq.map_reserves(image, ocr)[1]}}
    if view == "mineral-readback":
        return {"paint": {"field": shared.mineral_field(image, ocr, step),
                           "project": city_project(image, ocr, STOCKPILE)},
                "private": {"reserves": base.home.city_guards(image, ocr)["city_reserves"]}}
    raise ProtocolError(f"Unknown original Stockpile Energy viewpoint {view}")


def observed_turns(raw):
    value = lambda identity: shared.unit_turn.amount(raw[identity]["reserves"])
    initial = value("control-before-report")
    if any(value(identity) != initial for identity in (
        "save-written", "loaded-map", "loaded-city", "stockpile-selected", "stockpile-before-report",
        "control-turn-confirm", "stockpile-turn-confirm",
    )):
        raise ProtocolError("Classic Stockpile Energy branches did not start with the same treasury")
    control, stockpile = value("control-after-report"), value("stockpile-after-report")
    for expected, prefix in ((control, "control"), (stockpile, "stockpile")):
        if any(value(f"{prefix}-{suffix}") != expected for suffix in ("turn-result", "after-city")):
            raise ProtocolError(f"Classic Stockpile Energy {prefix} treasury disagrees across original surfaces")
    if control <= initial or stockpile - control != 1 or value("stored-minerals") != stockpile:
        raise ProtocolError("Classic Stockpile Energy gained an unexpected amount during the observed turn")
    resource_before = raw["loaded-city"]["intakes"]
    for identity in ("control-after-city", "stockpile-after-city", "stockpile-selected"):
        if raw[identity]["intakes"] != resource_before:
            raise ProtocolError(f"Classic Stockpile Energy changed city intake at {identity}")
    return {"additional_treasury_credit": stockpile - control}


def capture(driver, ocr, menu, folder, config, setup, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Stockpile Energy differs from the accepted Gaian landing")
    filename = config["save_name"]
    if persistence.file_ui.named_saves(driver):
        raise ProtocolError("Classic Stockpile Energy fixture already has named saves")
    trace, raw, receipt = [], {}, None
    steps = (*setup[:OPENING_STEPS], *config["steps"])
    for index, step in enumerate(steps):
        identity = step["id"]
        queue.execute(driver, step["actions"])
        checkpoint = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                          lambda image: (shared.observe(image, ocr, menu, step) if index < OPENING_STEPS
                                                         else observe(image, ocr, menu, step)))
        raw[identity] = checkpoint.pop("private", {})
        if identity == "save-written":
            receipt = persistence.save_receipt(driver, filename)
        if receipt is not None and (set(persistence.file_ui.named_saves(driver)) != {filename} or
                                    persistence.save_receipt(driver, filename) != receipt):
            raise ProtocolError(f"Classic Stockpile Energy changed its fixed original save at {identity}")
        trace.append({"id": identity, "view": step["view"], **checkpoint})
        if index < OPENING_STEPS and trace[-1] != accepted["trace"][index]:
            raise ProtocolError(f"Classic Stockpile Energy differs from accepted opening at {identity}")
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    origin = raw["save-written"]
    for item in raw.values():
        if "anchor" in item and (item["tile"]["coordinates"] != origin["tile"]["coordinates"] or
                                 item["anchor"]["caption"] != origin["anchor"]["caption"]):
            raise ProtocolError("Classic Stockpile Energy moved the active map tile or base name")
    impact = observed_turns(raw)
    (folder / "private-readbacks.json").write_text(json.dumps({"save": receipt, "steps": raw}, indent=2) + "\n")
    return {"prefix": prefix, "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "trace": trace,
            "paired": {"same_original_save": True, "same_starting_treasury": True,
                       "same_selected_tile_and_base_caption": True, **impact}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic Stockpile Energy case")
    case, = request["cases"]
    config = case["input"]
    prior_cases = read_json(prior.CASES)
    setup, = (entry["input"]["steps"] for entry in prior_cases["cases"] if entry["id"] == config["setup_prefix"])
    accepted = validate_observations(read_json(shared.PREFIX), prior_cases)[config["setup_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-stockpile-energy-", dir=args.artifacts))
    print(f"Private Classic Stockpile Energy comparison: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("Classic Stockpile Energy recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
