#!/usr/bin/env python3
"""Capture the classic retirement warning and effects on a built Laser Squad."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_production_locations_original as city
from ui import classic_first_turn_warning_original as turn
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_workshop_laser_original as laser
from ui import classic_workshop_laser_production_original as production
from ui import classic_workshop_locations_original as workshop
from ui import classic_workshop_stock_apply_original as stock
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-workshop-laser-retire.json"
PRODUCTION = DIRECTORY / "observations/smac-gog-classic-workshop-laser-production.json"
DARK_EDGE = (49, 78, 44)
BLUE = (92, 124, 188)
WHITE = (235, 235, 235)
BLACK = (0, 0, 0)
BASIC_OPTIONS = ("SCOUT PATROL", "COLONY POD", "STOCKPILE ENERGY")


def completed(image, ocr):
    state = production.completed_design(image, ocr)
    p = workshop.Painter(image, ocr)
    for identity, title, box in workshop.ACTIONS:
        p.button(identity, title, box, "body")
    state["elements"].extend(p.elements)
    return state


def retirement(image, ocr, confirm):
    p = workshop.Painter(image, ocr)
    p.add("dialog", "dialog", "Chief Engineer retirement warning", (160, 252, 862, 513),
          {DARK_EDGE}, "painted-frame")
    p.add("caption-panel", "panel", "Caption", (174, 263, 848, 291), {DARK_EDGE},
          "painted-frame", "dialog")
    p.glyph("caption", "CHIEF ENGINEER", (355, 269, 670, 286), BLUE, "caption-panel", verify=True)
    p.add("portrait", "image", "Chief Engineer illustration frame", (175, 291, 381, 416),
          {(30, 53, 30)}, "painted-frame", "dialog")
    p.add("warning-panel", "panel", "Retirement warning", (381, 291, 849, 347),
          {DARK_EDGE}, "painted-frame", "dialog")
    first, second = (386, 296, 845, 317), (386, 318, 845, 338)
    first_line = paint.text(image, first, BLUE, ocr).replace("“", '"').replace("”", '"')
    second_line = paint.text(image, second, BLUE, ocr)
    if '"LASER SQUAD"' not in first_line or "1 UNIT" not in first_line or "WILL BE DISBANDED" not in second_line:
        raise vision.VisionError(f"Original classic retirement warning read {first_line!r}, {second_line!r}")
    p.glyph("warning-design", "Laser Squad retirement", first, BLUE, "warning-panel")
    p.glyph("warning-disband", "One unit will be disbanded", second, BLUE, "warning-panel")
    for identity, label, top, expect_focus in (
        ("decline", "NEVER MIND.", 426, not confirm),
        ("confirm", 'RETIRE "LASER SQUAD" DESIGN.', 448, confirm),
    ):
        selected = image.getpixel((800, top + 7)) in turn.SELECTED
        if selected != expect_focus:
            raise vision.VisionError("Original classic retirement focus has not settled")
        p.add(identity, "option", label, (181, top, 841, top + 21),
              turn.SELECTED if selected else workshop.BUTTON, "painted-control", "dialog", selected=selected)
        glyph_box = (184, top + 3, 433, top + 18)
        observed = paint.text(image, glyph_box, BLACK, ocr).replace("“", '"').replace("”", '"')
        if observed != label:
            raise vision.VisionError(f"Original classic retirement option read {observed!r}")
        p.glyph(f"{identity}-label", label, glyph_box, BLACK, identity)
    p.button("ok", "OK", (180, 477, 841, 502), "dialog", verify=True)
    for identity, label, area in workshop.ACTIONS[2:]:
        p.button(identity, label, area, None)
    laser.status_and_roster(p, "reopened", "EXAMINING PREVIOUS DESIGN", ["1. LASER"], False)
    p.glyph("background-draft", "LASER SQUAD", (422, 200, 598, 224), workshop.TEXT, None, verify=True)
    p.glyph("background-cost", "COST: 20", (473, 225, 550, 243), workshop.TEXT, None, verify=True)
    p.glyph("background-prototype", "PROTOTYPE COMPLETE", (433, 242, 594, 254), workshop.TEXT, None, verify=True)
    p.glyph("usage-active", "1 ACTIVE", (134, 609, 224, 624), hud.GREEN_TEXT, "context")
    p.glyph("usage-production", "1 IN PRODUCTION", (134, 624, 224, 639), hud.GREEN_TEXT, "context")
    return {"view": "retirement-dialog", "elements": p.elements,
            "warning": {"design": "LASER SQUAD", "units_to_disband": 1}}


def reclaimed_slot(image, ocr):
    p = workshop.Painter(image, ocr)
    draft = workshop.draw_draft(p, False)
    p.elements[0]["bounds"] = paint.bounds(image, laser.body_region(image), workshop.FRAME)
    picked = laser.status_and_roster(p, "new", "DESIGNING NEW UNIT (SLOT #1)", ["EMPTY SLOT #1"], False)
    p.glyph("reclaimed-slot-label", "EMPTY SLOT #1", (390, 708, 455, 720), workshop.ROSTER_TEXT,
            "roster-5", verify=True)
    p.glyph("context-name", "SCOUT INFANTRY", (124, 576, 230, 593), workshop.DARK_TEXT,
            "context", verify=True)
    p.glyph("context-stats", "(1-1-1)", (134, 593, 224, 608), hud.GREEN_TEXT, "context")
    return {"view": "reclaimed-slot", "draft": draft, "elements": p.elements, "roster_selection": picked}


def credits(image, ocr):
    label = paint.text(image, (828, 740, 880, 755), hud.TEAL_TEXT, ocr, compact=True)
    if not re.fullmatch(r"\d+", label):
        raise vision.VisionError(f"Original classic treasury unreadable in {label!r}")
    return int(label)


def retired_map(image, ocr):
    state = turn.map_year(image, ocr, 2103)
    p = workshop.Painter(image, ocr)
    p.panel("occupants", "Tile occupants", (138, 701, 765, 763))
    production.occupant(p, "scout-card", "Scout Patrol", 209, "1-1-1", selected=True)
    if any(color == WHITE for color in image.crop((275, 709, 340, 754)).getdata()):
        raise vision.VisionError("Original map still shows a second occupied unit card after retirement")
    p.glyph("treasury-caption", "ENERGY:", (784, 740, 832, 755), hud.TEAL_TEXT, None)
    return {**state, "elements": p.elements, "unit_cards": ["SCOUT PATROL"],
            "treasury": credits(image, ocr)}


def stockpile_labels(p):
    p.glyph("project-first", "STOCKPILE", (12, 638, 131, 655), WHITE, "project-pane", verify=True)
    p.glyph("project-second", "ENERGY", (12, 654, 131, 670), WHITE, "project-pane", verify=True)
    p.add("project-icon", "image", "Stockpile Energy", (34, 588, 110, 638), {(232, 212, 140)},
          "painted-icon", "project-pane")


def stockpile_city(image, ocr):
    p = workshop.Painter(image, ocr)
    title = city.glyph(image, ocr, (396, 585, 633, 618), city.city.TITLE, city.BASE_NAME)
    p.panel("project-pane", "Current project", (4, 567, 136, 762))
    stockpile_labels(p)
    p.panel("queue-pane", "Production queue", (139, 570, 242, 713))
    for index, y in enumerate(range(600, 699, 14), 1):
        p.glyph(f"queue-row-{index}", f"{index}. EMPTY SLOT", (147, y, 234, y + 14),
                (36, 91, 110), "queue-pane", verify=True)
    stock.city_button(p, "queue", "QUEUE", (140, 572, 240, 599), "queue-pane")
    stock.city_button(p, "change-production", "CHANGE", (138, 712, 239, 735))
    stock.city_button(p, "hurry-production", "HURRY", (138, 734, 239, 760))
    stock.city_button(p, "ok", "OK", (528, 511, 772, 537))
    return {"view": "city", "elements": p.elements, "title": title, "project": "STOCKPILE ENERGY"}


def stockpile_picker(image, ocr):
    options = []
    for index, label in enumerate(BASIC_OPTIONS):
        left = 175 + index * 135
        region = (left + 2, 73, left + 133, 91)
        colors = {pixel for pixel in image.crop(region).getdata() if pixel in city.picker.TITLE_COLORS}
        if len(colors) != 1:
            raise vision.VisionError("Original retirement production label has ambiguous paint")
        color, = colors
        crop = image.crop(region)
        mask = ocr.Image.new("L", crop.size, 255)
        mask.putdata([0 if pixel == color else 255 for pixel in crop.getdata()])
        mask = ocr.ImageOps.expand(mask.crop(mask.point(lambda value: 255 - value).getbbox()), 7, 255)
        actual, alternate = [ocr.text(mask.resize((mask.width * 2, mask.height * 2), method))
                             for method in (ocr.Image.Resampling.NEAREST, ocr.Image.Resampling.LANCZOS)]
        if actual != label or alternate != actual:
            raise vision.VisionError(f"Original retirement production read {actual!r} and {alternate!r}")
        options.append({"id": actual.lower().replace(" ", "-"), "label": actual})
    cards, focus = city.picker.painted_cards(image, options)
    if focus != [2]:
        raise vision.VisionError("Original retirement picker does not focus Stockpile Energy")
    buttons = {}
    for identity, box in city.picker.FOOTER:
        plate = paint.bounds(image, box, spatial.CONTROL_FILL)
        left, top, right, bottom = plate
        label = city.glyph(image, ocr, (left + 4, top + 3, right - 4, bottom - 3), BLACK, identity.upper())
        buttons[identity] = {"bounds": plate, "label": label}
    return {"view": "production-picker", "frame_bounds": paint.bounds(image, (175, 68, 850, 500), city.picker.CARD_EDGE),
            "project": "STOCKPILE ENERGY", "selected_index": 2, "cards": cards, "buttons": buttons}


def read_view(image, ocr, screen):
    if screen in ("warning", "confirm"):
        return retirement(image, ocr, confirm=screen == "confirm")
    return {"workshop": completed, "reclaimed": reclaimed_slot, "map": retired_map,
            "city": stockpile_city, "picker": stockpile_picker}[screen](image, ocr)


def capture(driver, ocr, directory, case, setup, preceding, creation, creation_evidence):
    prefix = production.capture(driver, ocr, directory, setup["input"], creation, creation_evidence)
    if prefix is None:
        return None
    if canonical(prefix) != canonical(preceding["output"]):
        raise ProtocolError("The live classic production prefix differs from its independent recording")
    with ocr.Image.open(directory / "close-unit-guide.png") as screenshot:
        before = credits(screenshot.convert("RGB"), ocr)
    initial = landing.settled(driver, ocr, directory / "retire-ready.png", lambda image: completed(image, ocr))
    trace = [{"id": "ready", "locations": initial}]
    for step in case["input"]["steps"]:
        if "target" in step:
            left, top, right, bottom = stock.target_box(trace[-1]["locations"], step["target"])
            x, y = step["input"]
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError(f"Original classic retirement action missed measured target at {step['id']}")
        workshop.action(driver, step["input"])
        state = landing.settled(driver, ocr, directory / f"{step['id']}.png",
                                lambda image: read_view(image, ocr, step["screen"]))
        if state["view"] == "map" and state.pop("treasury") != before:
            raise ProtocolError("The classic retirement changed displayed treasury without advancing a turn")
        trace.append({"id": step["id"], "locations": state})
    points = {point["id"]: point["locations"] for point in trace}
    for first, second in (("ready", "cancel-retirement"), ("retire-warning", "reopen-retirement"),
                          ("close-workshop", "leave-city"), ("city-after-retire", "cancel-city-picker")):
        if points[first] != points[second]:
            raise ProtocolError(f"Original classic retirement did not restore {first} at {second}")
    return {"production_prefix_case": preceding["id"], "source_fixture": prefix["source_fixture"],
            "treasury_unchanged": True, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Laser retirement case")
    case, = request["cases"]
    setup, = read_json(production.CASES)["cases"]
    preceding, = read_json(PRODUCTION)["observations"]
    creation, = read_json(laser.CASES)["cases"]
    creation_evidence, = read_json(production.CREATION)["observations"]
    if case["input"]["production_prefix"] != preceding["id"]:
        raise ProtocolError("Unexpected classic Laser production prefix")
    args.artifacts.mkdir(parents=True, exist_ok=True)
    modules = (production, laser, workshop, stock, turn, classic, city, city.picker, hud, landing, paint, spatial, vision)
    files = (Path(__file__), CASES, PRODUCTION, production.CREATION, *(Path(module.__file__) for module in modules))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in files)).hexdigest()
    for _ in range(setup["input"]["start_attempts"]):
        directory = Path(tempfile.mkdtemp(prefix="classic-laser-retire-", dir=args.artifacts))
        print(f"Private classic Laser retirement captures: {directory}", file=sys.stderr, flush=True)
        with ExitStack() as close:
            ocr = vision.MenuVision()
            close.callback(ocr.close)
            driver = classic.ClassicDriver(args.assets, args.wine, directory)
            close.callback(driver.close)
            result = capture(driver, ocr, directory, case, setup, preceding, creation, creation_evidence)
            metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=fingerprint,
                            observation="painted-only", ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
        if result is not None:
            write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])
            return
    raise ProtocolError("No original classic retirement start met the inherited two-mineral precondition")


if __name__ == "__main__":
    main()
