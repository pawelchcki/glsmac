#!/usr/bin/env python3
"""Observe an original Classic waiting facility, its completion and successor."""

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
from ui import classic_queue_turn_original as unit_turn
from ui import classic_scenario_base_facilities_original as facilities
from ui import classic_scenario_technology_original as technology


prior, base, queue = unit_turn.prior, unit_turn.base, unit_turn.queue
hq, layout, operations, minerals = unit_turn.hq, unit_turn.layout, unit_turn.operations, unit_turn.minerals
editor, governor = base.edit.editor, prior.governor
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-queued-facility.json"
PREFIX = unit_turn.PREFIX
SETUP_LENGTH = 22
TANKS = "RECYCLING TANKS"
FORMERS = "FORMERS"
BIO = "BIOGENETICS"


def fingerprint():
    digest = hashlib.sha256((unit_turn.fingerprint() + facilities.fingerprint() + technology.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def biogenetics_row(image, ocr, step):
    top = 421
    selected = image.getpixel((740, top + 7)) in editor.SELECTED
    if selected != step["selected"]:
        raise base.vision.VisionError("Classic Biogenetics focus differs")
    status = "DISCOVERED" if step.get("discovered") else "AVAILABLE"
    return {
        "title": editor.label(image, ocr, (388, 235, 641, 259), "EDIT TECHNOLOGIES (GAIANS)"),
        "list_frame_bounds": hq.bounds(image, (121, 265, 899, 500), {editor.OUTLINE}),
        "row": {
            "name": hq.text(image, ocr, (130, 423, 760, 437), {queue.BLACK}, BIO),
            "status": hq.text(image, ocr, (765, 422, 874, 438), {queue.BLACK}, status),
            "selected": selected,
            "bounds": hq.bounds(image, (124, 421, 876, 439), editor.SELECTED if selected else editor.NORMAL),
        },
        "buttons": {
            "player": editor.button(image, ocr, (126, 508, 381, 532), (225, 513, 284, 530), "PLAYER"),
            "toggle": editor.button(image, ocr, (385, 508, 639, 532), (477, 513, 542, 530), "TOGGLE"),
            "done": editor.button(image, ocr, (643, 508, 898, 532), (742, 513, 806, 530), "DONE"),
        },
    }


def breakthrough(image, ocr):
    blue = {technology.REPORT_BLUE}
    return {
        "frame_bounds": hq.bounds(image, (243, 89, 782, 679), {editor.OUTLINE}),
        "heading": hq.text(image, ocr, (280, 96, 744, 122), blue, "OUR RESEARCHERS HAVE MADE A BREAKTHROUGH!"),
        "technology": hq.text(image, ocr, (397, 127, 650, 176), {(173, 196, 192)}, BIO),
        "illustration_bounds": hq.bounds(image, (425, 185, 593, 334), {(173, 196, 192)}),
        "facilities": {
            "frame_bounds": hq.bounds(image, (251, 345, 511, 445), {(35, 59, 34)}),
            "title": hq.text(image, ocr, (299, 346, 485, 367), blue, "BASE FACILITIES"),
            "rows": [hq.text(image, ocr, (253, top, 509, top + 20), blue, name)
                     for top, name in ((368, TANKS), (387, "THE HUMAN GENOME PROJECT"))],
        },
        "followup_technologies": [
            hq.text(image, ocr, (514, top, 760, top + 18), blue, name)
            for top, name in ((368, "SECRETS OF THE HUMAN BRAIN"), (386, "GENE SPLICING"))
        ],
        "ok": editor.button(image, ocr, (250, 646, 774, 672), (493, 652, 531, 667), "OK"),
    }


def waiting_queue(image, ocr, waiting, focus):
    if TANKS not in waiting:
        return queue.read_queue(image, ocr, waiting, focus)
    if waiting[0] != TANKS or focus == 1:
        raise ProtocolError("Classic facility fixture has an unexpected Recycling Tanks queue position")
    view = {
        "pane_bounds": hq.bounds(image, (139, 570, 242, 711), {queue.city.OUTLINE, queue.city.INSET}),
        "button": {
            "bounds": hq.bounds(image, (140, 571, 240, 597), editor.NORMAL | editor.SELECTED),
            "glyph": hq.text(image, ocr, (151, 578, 226, 593), {queue.BLACK}, "QUEUE"),
        },
        "waiting": waiting, "focused_slot": focus, "rows": [],
    }
    for index, top in enumerate(range(598, 710, 14)):
        focused = image.getpixel((150, top)) in editor.SELECTED
        if focused != (focus == index + 1):
            raise base.vision.VisionError("Classic Recycling Tanks waiting focus differs")
        item = waiting[index] if index < len(waiting) else None
        ink = {queue.BLACK if focused else queue.FILLED_INK if item else queue.EMPTY_INK}
        if index == 0:
            # The right end of the long facility name is clipped by the original row.
            label = hq.text(image, ocr, (148, top + 2, 208, top + 14), ink, "1. RECYCLING")
            label["bounds"] = hq.bounds(image, (148, top + 2, 239, top + 14), ink)
            label["truncated"] = True
        else:
            label = hq.text(image, ocr, (148, top + 2, 232, top + 14), ink, f"{index + 1}. {item or 'EMPTY SLOT'}")
        row = {"slot": index + 1, "item": item, "label": label}
        if focused:
            row["focus_bounds"] = hq.bounds(image, (143, top, 239, top + 14), editor.SELECTED)
        view["rows"].append(row)
    return view


def picker(image, ocr, step):
    names = ("SCOUT PATROL", "COLONY POD", FORMERS, TANKS, "STOCKPILE ENERGY",
             "THE HUMAN GENOME PROJECT", "THE WEATHER PARADIGM")
    options = []
    for index, name in enumerate(names):
        x, y = 175 + index % 5 * 135, 68 + index // 5 * 108
        region = (x + 2, y + 5, x + 133, y + 20)
        options.append({"label": name})
        if index == 5:
            options[-1]["headline"] = [
                hq.text(image, ocr, region, queue.picker.TITLE_COLORS, "THE HUMAN GENOME"),
                hq.text(image, ocr, (x + 2, y + 20, x + 133, y + 33), queue.picker.TITLE_COLORS, "PROJECT"),
            ]
        else:
            common_ocr = "COLONY POX" if index == 1 else None
            hq.text(image, ocr, region, queue.picker.TITLE_COLORS, name, alternate=common_ocr)
    cards, focus = queue.picker.painted_cards(image, options)
    if focus != [step["card"]]:
        raise base.vision.VisionError("Classic facility picker focused an unexpected card")
    for card in cards:
        if card["option"]:
            card["option"].pop("detail_bounds")
    cards[5]["option"]["icon_bounds"] = base.spatial.measure_bounds(
        image, (183, 209, 301, 257), lambda color: color not in queue.picker.CARD_BACKGROUND,
    )
    controls = {}
    for index, name in enumerate(queue.PICKER_BUTTONS):
        left = 201 + index * 103
        plate = hq.bounds(image, (left, 503, left + 103, 527), base.spatial.CONTROL_FILL)
        x1, y1, x2, y2 = plate
        controls[name] = {"bounds": plate,
                          "glyph": hq.text(image, ocr, (x1 + 4, y1 + 3, x2 - 4, y2 - 3), {queue.BLACK}, name.upper())}
    return {
        "base": hq.text(image, ocr, (392, 585, 634, 619), {queue.city.TITLE}, base.create.COLONY),
        "project": hq.text(image, ocr, (20, 640, 128, 657), {(53, 61, 115)}, unit_turn.SCOUT),
        "cards": cards, "buttons": controls, "card_focus": focus[0],
        "queue": waiting_queue(image, ocr, step["waiting"], step["focus"]),
    }


def city(image, ocr, step):
    year = step.get("year", 2102)
    installed = year == 2103
    project = step["project"]
    tech_ink = {(235, 235, 235)} if project == TANKS else {(53, 61, 115)}
    labels, intakes = facilities.city_intakes(image, ocr)
    roster, supported = prior.city_roster(image, ocr, year >= 2102)
    paint = {
        "base": hq.text(image, ocr, (392, 585, 634, 619), {queue.city.TITLE}, base.create.COLONY),
        "year": hq.text(image, ocr, (180, 453, 251, 471), base.home.CITY_STATUS, f"M.Y. {year}", f"M.¥. {year}"),
        "project": hq.text(image, ocr, (13, 640, 132, 657), tech_ink, project),
        "facilities": facilities.facility_list(image, ocr, installed),
        "intakes": labels,
        "tabs": prior.city_tabs(image, ocr, step.get("tab", "resource")),
        "roster": roster, "governor": governor.strip(image, ocr, False, None),
        "queue": waiting_queue(image, ocr, step["waiting"], None),
        "ok": editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
    }
    if step.get("tab", "resource") == "resource":
        paint["population"] = base.population_badge(image, ocr, (460, 145, 482, 169), 1)
        paint["inhabitants"] = base.citizen_portraits(image, 1)
    if installed:
        paint["stock_grid"] = minerals.stock_grid(image, 2)
    else:
        paint["production_grid_bounds"] = hq.bounds(image, (15, 657, 129, 724), governor.GRID_COLORS)
    if step.get("editor"):
        paint["edit_base"] = editor.button(image, ocr, (716, 294, 845, 319), (734, 299, 826, 316), "EDIT BASE")
    elif editor.NORMAL & set(image.crop((718, 295, 842, 318)).getdata()):
        raise base.vision.VisionError("Classic facility city still has the active Editor button")
    return {"paint": paint, "private": {
        "reserves": base.home.city_guards(image, ocr)["city_reserves"], "intakes": intakes, "supported": supported,
        **base.city_production_readback(image, ocr),
    }}


def production_report(image, ocr, step):
    active = image.getpixel((206, 38)) in layout.ACTIVE_FILL
    if not active:
        raise base.vision.VisionError("Classic queued facility report is not on Production")
    project, expected = step["project"], step["stock"]
    text, bounds = hq.lab.text_from_palette(image, ocr, (709, 69, 772, 89), {layout.TEXT_GREEN}, (3, 4, 5))
    stock = re.fullmatch(r"\((\d+)/(\d+)\)", text)
    price = 40 if project == TANKS else 20
    if not stock or (int(stock[1]), int(stock[2])) != (expected, price):
        raise base.vision.VisionError(f"Classic queued facility mineral ratio differs: {text!r}")
    text, turns_bounds = hq.lab.text_from_palette(image, ocr, (775, 69, 831, 89), {layout.TEXT_GREEN}, (3, 4, 5))
    turns = re.fullmatch(r"TURNS:\s*(\d+)", text)
    if not turns or (int(turns[1]) == 0) != (expected >= price):
        raise base.vision.VisionError(f"Classic queued facility forecast differs: {text!r}")
    paint = {
        "title": hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS"),
        "controls": [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS],
        "panes": {label: hq.bounds(image, region, {color}) for label, (region, color) in layout.PANES.items()},
        "governor": operations.lower_tabs(image, ocr, "governor"),
        "row": {
            "bounds": hq.bounds(image, layout.ROW_REGION, {layout.ROW_EDGE}),
            "city": hq.text(image, ocr, (236, 61, 402, 76), {operations.BLUE}, base.create.COLONY),
            "status": hq.text(image, ocr, (235, 82, 385, 98), {operations.BLUE}, "GOVERNOR OFF"),
            "project": hq.text(image, ocr, (487, 69, 612, 89), {operations.GREEN, layout.TEXT_GOLD}, project),
            "stock": {"amount": int(stock[1]), "cost": int(stock[2]), "bounds": bounds},
        },
        "year": prior.turn.label(image, ocr, (784, 726, 900, 741), f"MISSION YEAR {step['year']}",
                                 base.hud.TEAL_TEXT, compact=True),
    }
    return {"paint": paint, "private": {"reserves": hq.map_reserves(image, ocr)[1],
                                       "forecast": int(turns[1]), "forecast_bounds": turns_bounds}}


def campaign(image, ocr, year):
    return prior.turn.label(image, ocr, (784, 726, 900, 741), f"MISSION YEAR {year}",
                            base.hud.TEAL_TEXT, compact=True)


def active_editor(image, ocr):
    steady = editor.EDITOR_GREEN
    cycling = {*editor.EDITOR_GOLD, (88, 140, 44)}
    return {
        "panel": hq.bounds(image, (259, 574, 764, 687), {editor.OUTLINE}),
        "editing": editor.label(image, ocr, (554, 605, 718, 615), "EDITING: ELEVATIONS", steady),
        "world": editor.label(image, ocr, (554, 626, 718, 637), "MAP SIZE: 40X80 ROUND", steady),
        "file_bounds": hq.bounds(image, (577, 592, 718, 605), cycling),
        "play_mode_bounds": hq.bounds(image, (554, 648, 718, 661), cycling),
    }


def map_later(image, ocr, step):
    year = step["year"]
    if year == 2102:
        observed = prior.completed_map(image, ocr, False, False)
    else:
        anchor = governor.map_anchor(image, ocr)
        paint = {
            "year": campaign(image, ocr, year),
            "population": base.caption_relative_badge(base.population_badge(image, ocr, anchor["base_marker"], 1),
                                                       anchor["caption"]),
            "stack_frame": hq.bounds(image, (137, 702, 766, 761), {base.hud.GREEN_OUTLINE}),
            "base_flag": hq.bounds(image, (142, 705, 205, 755), base.hud.FLAG),
            "units": [{
                "flag": hq.bounds(image, (left, 707, left + 64, 740), base.hud.FLAG),
                "stats": hq.text(image, ocr, (left + 14, 741, left + 59, 756), prior.STATS, "1-1-1"),
            } for left in (210, 276)],
        }
        if base.hud.FLAG & set(image.crop((342, 707, 752, 740)).getdata()):
            raise base.vision.VisionError("Classic facility finish added a third map unit")
        observed = {"paint": paint, "private": {"anchor": anchor, "tile": base.create.tile_view(image, ocr),
                                                  "reserves": hq.map_reserves(image, ocr)[1]}}
    if step.get("notice"):
        observed["paint"]["completion"] = hq.text(
            image, ocr, (290, 584, 744, 603), {base.hud.TEAL_TEXT},
            "GAIA'S LANDING BUILDS SCOUT PATROL. 2 ITEMS LEFT IN PRODUCTION QUEUE.",
            "GAIA’S LANDING BUILDS SCOUT PATROL. 2 ITEMS LEFT IN PRODUCTION QUEUE.",
        )
    if step.get("editor"):
        observed["paint"]["editor"] = active_editor(image, ocr)
    if step.get("editor_off"):
        observed["paint"]["editor_off"] = hq.text(image, ocr, (407, 521, 617, 543), {(232, 212, 140)},
                                                "SCENARIO EDITOR DEACTIVATED.")
    return observed


def completion_popup(image, ocr):
    words = ("ZOOM TO BASE CONTROL", "PROCEED")
    choices = []
    for index, word in enumerate(words):
        top = 418 + 22 * index
        selected = image.getpixel((715, top + 7)) in editor.SELECTED
        if selected != (index == 0):
            raise base.vision.VisionError("Classic first-facility completion lost its default Zoom focus")
        choices.append({
            "label": hq.text(image, ocr, (184, top + 3, 379, top + 21), {queue.BLACK}, word),
            "selected": selected,
            "bounds": hq.bounds(image, (180, top, 841, top + 22), editor.SELECTED if selected else editor.NORMAL),
        })
    first = "GAIA'S LANDING BUILDS RECYCLING TANKS. 1 ITEM LEFT IN PRODUCTION"
    return {
        "frame_bounds": base.pixels.outer_frame(image, (150, 253, 873, 550)),
        "title": editor.label(image, ocr, (390, 260, 638, 281), "OPERATIONS DIRECTOR"),
        "notice": [
            hq.text(image, ocr, (383, 286, 844, 310), {editor.BLUE}, first, first.replace("'", "’")),
            hq.text(image, ocr, (383, 308, 840, 331), {editor.BLUE}, "QUEUE."),
        ],
        "choices": choices,
        "buttons": {
            "hide_popup": editor.button(image, ocr, (180, 468, 510, 495), (252, 474, 452, 491), "DON'T SHOW AS POPUP"),
            "ok": editor.button(image, ocr, (512, 468, 841, 495), (656, 474, 694, 491), "OK"),
        },
        "year": campaign(image, ocr, 2103),
    }


def mineral_field(image, ocr, step):
    if step["amount"] != "2":
        return minerals.mineral_field(image, ocr, step["amount"], step.get("draft", False))
    selection = hq.bounds(image, (251, 366, 276, 396), {base.edit.DATA_SELECTION})
    region = (selection[0], 374, selection[2], 386)
    value = base.pixels.text(image, region, queue.BLACK, ocr, compact=True)
    if value != step["amount"]:
        raise base.vision.VisionError(f"Classic queued facility opening minerals read {value!r}")
    return {
        "title": editor.label(image, ocr, (389, 337, 629, 359), "SET MINERALS ACCUMULATED"),
        "title_frame": hq.bounds(image, (175, 333, 849, 359), minerals.FRAME),
        "field_frame": hq.bounds(image, (178, 365, 843, 399), minerals.FRAME),
        "label": hq.text(image, ocr, (183, 372, 251, 389), {base.edit.LIGHT, base.MENU_TEXT}, "MINERALS:"),
        "value": int(value), "value_bounds": hq.bounds(image, region, {queue.BLACK}), "selection": selection,
        "buttons": {
            "ok": editor.button(image, ocr, (177, 407, 510, 434), (315, 411, 375, 429), "OK"),
            "cancel": editor.button(image, ocr, (512, 407, 844, 434), (628, 411, 724, 429), "CANCEL"),
        },
    }


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    if view == "technology":
        return {"paint": biogenetics_row(image, ocr, step)}
    if view == "breakthrough":
        return {"paint": breakthrough(image, ocr)}
    if view == "facility-picker":
        return {"paint": picker(image, ocr, step)}
    if view == "facility-city":
        return city(image, ocr, step)
    if view == "facility-map":
        return map_later(image, ocr, step)
    if view == "facility-mineral-field":
        return {"paint": {"field": mineral_field(image, ocr, step),
                           "year": hq.text(image, ocr, (180, 453, 251, 471), base.home.CITY_STATUS,
                                           "M.Y. 2102", "M.¥. 2102")},
                "private": {"reserves": base.home.city_guards(image, ocr)["city_reserves"]}}
    if view == "facility-report":
        return production_report(image, ocr, step)
    if view == "facility-turn-warning":
        return {"paint": {"dialog": prior.turn.warned(image, ocr, step.get("yes", False)),
                           "year": campaign(image, ocr, 2102)},
                "private": {"reserves": hq.map_reserves(image, ocr)[1]}}
    if view == "facility-complete":
        return {"paint": completion_popup(image, ocr)}
    if view == "facility-archive":
        paint = queue.scope.archive(image, ocr, step["button"])
        if step["button"] == "BACK":
            paint["caption_bounds"] = hq.bounds(image, (251, 127, 772, 160), {layout.TEXT_GREEN})
        return {"paint": paint}
    return prior.observe(image, ocr, menu_ocr, step, False)


def capture(driver, ocr, menu_ocr, folder, config, setup, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic queued facility differs from the accepted original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        opening = file.convert("RGB")
        tile = base.create.tile_view(opening, ocr)["coordinates"]
        anchor = governor.map_anchor(opening, ocr)
        reserves = hq.map_reserves(opening, ocr)[1]["amount"]
    trace, private = [], {}
    for step in (*setup[:SETUP_LENGTH], *config["steps"]):
        identity = step["id"]
        queue.execute(driver, step["actions"])
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                    lambda image: observe(image, ocr, menu_ocr, step))
        raw = point.pop("private", {})
        if "reserves" in raw and not step.get("after_turn") and unit_turn.amount(raw["reserves"]) != reserves:
            raise ProtocolError(f"Classic queued facility changed pre-turn treasury at {identity}")
        if "tile" in raw:
            current_anchor = raw.get("anchor", raw.get("map_anchor"))
            if raw["tile"]["coordinates"] != tile or any(current_anchor[key] != anchor[key] for key in ("base_marker", "caption")):
                raise ProtocolError(f"Classic queued facility lost the measured tile or base position at {identity}")
        private[identity] = raw
        if identity in ("installed-city", "installed-support"):
            earlier = private["facility-ready-city"]["intakes"]
            deltas = {name: value["amount"] - earlier[name]["amount"] for name, value in raw["intakes"].items()}
            if set(deltas.values()) != {1}:
                raise ProtocolError(f"Classic queued Recycling Tanks intake changes differ: {deltas!r}")
            point["paint"]["intake_changes"] = deltas
        trace.append({"id": identity, "view": step["view"], **point})
        if len(trace) <= SETUP_LENGTH and trace[-1] != accepted["trace"][len(trace) - 1]:
            raise ProtocolError(f"Classic facility differs from the frozen Scout fixture at {identity}")
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    if any(private[city]["turn_estimate"]["amount"] != private[report]["forecast"]
           for city, report in (("promoted-tanks-city", "promoted-tanks-report"),
                                ("facility-ready-city", "facility-ready-report"),
                                ("installed-city", "formers-report"))):
        raise ProtocolError("Classic queued facility city and report forecasts differ")
    (folder / "private-readbacks.json").write_text(json.dumps(private, indent=2) + "\n")
    return {"prefix": prefix, "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "trace": trace,
            "preserved": {"selected_tile": True, "map_base_anchor": True, "pre_turn_treasury": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Classic facility queue case")
    case, = request["cases"]
    config = case["input"]
    previous = read_json(prior.CASES)
    setup, = (entry["input"]["steps"] for entry in previous["cases"] if entry["id"] == config["setup_prefix"])
    accepted = validate_observations(read_json(PREFIX), previous)[config["setup_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-queued-facility-", dir=args.artifacts))
    print(f"Private original Classic facility completion frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        menu_ocr = base.edit.menus.glyphs.IngameMenuVision()
        close.callback(menu_ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, menu_ocr, folder, config, setup, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic queued facility recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
