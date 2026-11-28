#!/usr/bin/env python3
"""Observe classic Workshop Obsolete and both returns to the production list."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_production_locations_original as city
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_workshop_laser_original as laser
from ui import classic_workshop_laser_production_original as production
from ui import classic_workshop_laser_retire_original as retire
from ui import classic_workshop_locations_original as workshop
from ui import classic_workshop_stock_apply_original as stock
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-workshop-laser-obsolete.json"
RED = (255, 0, 0)
WHITE = (255, 255, 255)
BUILT_LASER_TITLE = (218, 134, 119)
MARKED = "OBSOLETE (1)"
ROSTERS = {
    "marked": ("EMPTY SLOT #63", "EMPTY SLOT #64", MARKED, "* COLONY", "* SCOUT",
               "EMPTY SLOT #2", "EMPTY SLOT #3", "EMPTY SLOT #4", "EMPTY SLOT #5", "EMPTY SLOT #6"),
    "applied": ("EMPTY SLOT #60", "EMPTY SLOT #61", "EMPTY SLOT #62", "EMPTY SLOT #63", "EMPTY SLOT #64",
                MARKED, "* COLONY", "* SCOUT", "EMPTY SLOT #2", "EMPTY SLOT #3"),
    "reactivated": ("EMPTY SLOT #60", "EMPTY SLOT #61", "EMPTY SLOT #62", "EMPTY SLOT #63", "EMPTY SLOT #64",
                    "* COLONY", "* SCOUT", "1. LASER", "EMPTY SLOT #2", "EMPTY SLOT #3"),
}
STATS = {**laser.STATS, MARKED: "2-1-1"}


def footer(p, stage, status, expected_selected):
    p.panel("presets", "Vehicle presets", (776, 564, 1023, 768))
    p.glyph("presets-title", "VEHICLE PRESETS", (811, 577, 989, 595), workshop.DARK_TEXT, "presets")
    for row, names in enumerate(workshop.PRESETS):
        for column, label in enumerate(names):
            x, y = 784 + 115 * column, 597 + 23 * row
            p.button(f"preset-{row}-{column}", label, (x, y, x + 114, y + 23), "presets")
    p.panel("context", "Workshop information pane", (2, 564, 246, 701))
    p.panel("footer", "Workshop status", (257, 572, 766, 687))
    p.glyph("title", "DESIGN WORKSHOP", (390, 583, 632, 613), workshop.TEXT, "footer", verify=True)
    p.glyph("status", status, (360, 645, 671, 675), workshop.TEXT, "footer", verify=True)
    p.panel("roster", "Design roster", (3, 701, 766, 763))
    for identity, label, bounds in (
        ("roster-left", "Show earlier roster slots", (9, 709, 27, 755)),
        ("roster-right", "Show later roster slots", (746, 709, 762, 755)),
    ):
        p.add(identity, "button", label, bounds, {workshop.DARK_TEXT, workshop.BLUE_ART},
              "painted-icon", "roster")
    selections = []
    for index, label in enumerate(ROSTERS[stage]):
        x = 26 + 72 * index
        identity = f"roster-{index}"
        selected = p.image.getpixel((x + 5, 737)) in workshop.HIGHLIGHT
        if selected:
            selections.append(label)
        p.add(identity, "option", label, (x, 705, x + 72, 757), workshop.FRAME,
              "painted-frame", "roster", selected=selected)
        ink = WHITE if label == MARKED else workshop.ROSTER_TEXT
        area = (x + 1, 708, x + 71, 729)
        if label == MARKED:
            observed = paint.text(p.image, (x + 1, 708, x + 71, 720), ink, p.ocr, compact=True)
            if observed.replace("{", "(") != "OBSOLETE(1)":
                raise vision.VisionError(f"Original classic obsolete roster entry read {observed!r}")
        p.glyph(f"{identity}-name", label, area, ink, identity, verify=label == "1. LASER")
        if label in STATS:
            p.art(f"{identity}-icon", label, (x + 7, 719, x + 70, 744), identity)
            p.glyph(f"{identity}-value", STATS[label], (x + 3, 742, x + 70, 754), ink, identity)
    if selections != [expected_selected]:
        raise vision.VisionError(f"Original classic obsolete Workshop highlighted {selections!r}")
    return selections


def context(p, label, stats, counts=None, obsolete=False):
    p.glyph("usage-name", label, (124, 576, 230, 593), workshop.DARK_TEXT, "context", verify=True)
    p.glyph("usage-stats", stats, (134, 593, 224, 608), hud.GREEN_TEXT, "context")
    if counts is not None:
        active = paint.text(p.image, (158, 609, 169, 624), hud.GREEN_TEXT, p.ocr)
        building = paint.text(p.image, (138, 625, 148, 638), hud.GREEN_TEXT, p.ocr)
        if (active, building) != tuple(map(str, counts)):
            raise vision.VisionError(f"Original classic Workshop use counts read {active!r} and {building!r}")
        p.glyph("usage-active", f"{active} ACTIVE", (134, 609, 224, 624), hud.GREEN_TEXT, "context")
        p.glyph("usage-production", f"{building} IN PRODUCTION", (134, 624, 224, 639), hud.GREEN_TEXT, "context")
    if obsolete:
        p.glyph("context-obsolete", "OBSOLETE", (140, 638, 222, 654), hud.GREEN_TEXT, "context", verify=True)
    p.art("usage-icon", label, (35, 600, 120, 676), "context")


def adjust_body(p):
    p.elements[0]["bounds"] = paint.bounds(p.image, laser.body_region(p.image), workshop.FRAME)


def selected_laser(p):
    p.panel("body", "Design Workshop controls", laser.body_region(p.image))
    p.panel("preview", "Laser Squad preview", (348, 170, 674, 488), "body")
    p.glyph("draft-name", "LASER SQUAD", (422, 200, 598, 224), workshop.TEXT, "preview", verify=True)
    p.glyph("draft-quote", "COST: 20", (473, 225, 550, 243), workshop.TEXT, "preview", verify=True)
    p.glyph("preview-stats", "2-1-1", (479, 420, 538, 443), workshop.TEXT, "preview")
    p.glyph("preview-bonus", "+25% INFANTRY VS. BASE", (436, 449, 586, 464), workshop.TEXT, "preview")
    p.add("preview-orbit", "image", "Preview orbit", (350, 174, 670, 488), workshop.PREVIEW_ORBIT,
          "painted-indicator", "preview")
    for identity, label, bounds in workshop.ACTIONS:
        p.button(identity, label, bounds, "body")


def workshop_view(image, ocr, screen):
    if screen == "completed":
        return retire.completed(image, ocr)
    if screen == "reopened":
        return laser.workshop_view(image, ocr, "reopened")
    p = workshop.Painter(image, ocr)
    if screen == "marked":
        workshop.draw_draft(p, False)
        adjust_body(p)
        selected = footer(p, "marked", "DESIGNING NEW UNIT (SLOT #2)", "EMPTY SLOT #2")
        context(p, "SCOUT INFANTRY", "(1-1-1)")
    elif screen == "reactivated":
        stock.draft_view(p, stock.RECIPES["colony"])
        adjust_body(p)
        selected = footer(p, "reactivated", "EXAMINING BASIC UNIT", "* COLONY")
        context(p, "COLONY POD", "(0-1-1)", (0, 0))
    else:
        selected_laser(p)
        selected = footer(p, "marked" if screen == "selected" else "applied", "DESIGNING NEW UNIT (SLOT #1)", MARKED)
        context(p, "LASER SQUAD", "(2-1-1)", (1, 1), obsolete=True)
    return {"view": screen, "elements": p.elements, "roster_selection": selected}


def option_name(image, ocr, region, color, expected):
    crop = image.crop(region)
    mask = ocr.Image.new("L", crop.size, 255)
    mask.putdata([0 if pixel == color else 255 for pixel in crop.getdata()])
    mask = ocr.ImageOps.expand(mask.crop(mask.point(lambda value: 255 - value).getbbox()), 7, 255)
    labels = [ocr.text(mask.resize((mask.width * 2, mask.height * 2), method))
              for method in (ocr.Image.Resampling.NEAREST, ocr.Image.Resampling.LANCZOS)]
    if labels != [expected, expected]:
        raise vision.VisionError(f"Original classic Obsolete picker read {labels!r}, expected {expected!r}")
    return paint.bounds(image, region, {color})


def production_picker(image, ocr, marked):
    picker = city.picker
    expected = retire.BASIC_OPTIONS if marked else ("LASER SQUAD", *retire.BASIC_OPTIONS)
    title_colors = picker.TITLE_COLORS | {BUILT_LASER_TITLE}
    cards, focus = [], []
    for index in range(20):
        row, column = divmod(index, 5)
        x, y = 175 + column * 135, 68 + row * 108
        box = (x, y, x + 134, y + 107)
        title = (x + 2, y + 5, x + 133, y + 23)
        colors = set(image.crop(title).getdata()) & title_colors
        if len(colors) != int(index < len(expected)):
            raise vision.VisionError(f"Unexpected classic Obsolete production occupancy for card {index}")
        card = {"index": index, "bounds": paint.bounds(image, box, picker.CARD_EDGE),
                "option": None, "focus_outline": None}
        if colors:
            label = expected[index]
            color, = colors
            card["option"] = {
                "label": label,
                "label_bounds": option_name(image, ocr, title, color, label),
                "label_rgb": list(color),
                "icon_bounds": spatial.measure_bounds(image, (x + 8, y + 23, x + 126, y + 81),
                                                      lambda rgb: rgb not in picker.CARD_BACKGROUND),
                "detail_bounds": [paint.bounds(image, (x + 2, top, x + 132, bottom), {picker.DETAIL_COLOR})
                                  for top, bottom in ((y + 81, y + 94), (y + 94, y + 105))],
            }
        if image.getpixel((x + 5, y + 2)) == picker.FOCUS_COLOR:
            focus.append(index)
            card["focus_outline"] = paint.bounds(image, box, {picker.FOCUS_COLOR})
        cards.append(card)
    if focus != ([] if marked else [0]):
        raise vision.VisionError(f"Original classic Obsolete production focus is {focus!r}")
    buttons = {}
    for identity, box in picker.FOOTER:
        plate = paint.bounds(image, box, spatial.CONTROL_FILL)
        left, top, right, bottom = plate
        label = city.glyph(image, ocr, (left + 4, top + 3, right - 4, bottom - 3), (0, 0, 0), identity.upper())
        buttons[identity] = {"bounds": plate, "label": label}
    project = city.glyph(image, ocr, (20, 640, 128, 657), workshop.DARK_TEXT, "LASER SQUAD")
    return {"view": "production-picker", "frame_bounds": paint.bounds(image, (175, 68, 850, 500), picker.CARD_EDGE),
            "project": project, "selected_index": focus[0] if focus else None, "cards": cards, "buttons": buttons}


def read_view(image, ocr, screen):
    if screen == "map":
        return production.produced_map(image, ocr, "laser-unit")
    if screen == "city":
        return production.city_view(image, ocr, 10)
    if screen in ("picker-marked", "picker-restored"):
        return production_picker(image, ocr, screen == "picker-marked")
    return workshop_view(image, ocr, screen)


def stable_layout(view):
    if "elements" not in view:
        return view
    fixed, miniatures = [], []
    for item in view["elements"]:
        identity = item["id"]
        if identity in {"unit-icon", "usage-icon"} or identity.endswith("-card-icon") or (
            identity.startswith("roster-") and identity.endswith("-icon")
        ):
            miniatures.append({key: item[key] for key in ("id", "label", "parent")})
        else:
            fixed.append(item)
    return {**view, "elements": fixed, "visible_miniatures": miniatures}


def stable_prefix(output):
    return {**output, "trace": [
        {**point, "locations": stable_layout(point["locations"])} for point in output["trace"]
    ]}


def capture(driver, ocr, directory, case, setup, preceding, creation, creation_evidence):
    prefix = production.capture(driver, ocr, directory, setup["input"], creation, creation_evidence)
    if prefix is None:
        return None
    if canonical(stable_prefix(prefix)) != canonical(stable_prefix(preceding["output"])):
        raise ProtocolError("The live classic production prefix differs in stable state from its independent recording")
    with ocr.Image.open(directory / "close-unit-guide.png") as screenshot:
        before = retire.credits(screenshot.convert("RGB"), ocr)

    def checked_map(image):
        if retire.credits(image, ocr) != before:
            raise ProtocolError("Classic Obsolete changed the displayed treasury")
        return read_view(image, ocr, "map")

    banner_bounds = None

    def selected_with_banner(image):
        nonlocal banner_bounds
        state = workshop_view(image, ocr, "selected")
        if banner_bounds is None:
            region = (469, 241, 549, 256)
            if RED not in image.crop(region).getdata():
                raise vision.VisionError("Waiting for the painted red Obsolete label")
            banner_bounds = option_name(image, ocr, region, RED, "OBSOLETE")
            image.save(directory / "banner-visible.png")
        return state

    start = landing.settled(driver, ocr, directory / "obsolete-ready.png",
                            lambda image: stable_layout(retire.completed(image, ocr)))
    trace = [{"id": "ready", "locations": start}]
    for step in case["input"]["steps"]:
        if "target" in step:
            left, top, right, bottom = stock.target_box(trace[-1]["locations"], step["target"])
            x, y = step["input"]
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError(f"Classic original Obsolete target missed measured bounds at {step['id']}")
        workshop.action(driver, step["input"])
        if step["screen"] == "map":
            read = checked_map
        elif step["id"] == "select-obsolete":
            read = selected_with_banner
        else:
            read = lambda image: read_view(image, ocr, step["screen"])
        state = landing.settled(driver, ocr, directory / f"obsolete-checkpoint-{step['id']}.png",
                                lambda image: stable_layout(read(image)))
        trace.append({"id": step["id"], "locations": state})
    points = {entry["id"]: entry["locations"] for entry in trace}
    for group in (
        ("ready", "select-restored"), ("mark-obsolete", "mark-again"), ("select-obsolete", "select-again"),
        ("leave-marked", "leave-marked-city", "close-reactivated", "end-map"),
        ("marked-city", "cancel-marked-picker", "restored-city", "cancel-restored"),
    ):
        if any(points[step] != points[group[0]] for step in group[1:]):
            raise ProtocolError(f"The repeated classic Obsolete projection differs from {group[0]}")
    return {"production_prefix_case": preceding["id"], "source_fixture": prefix["source_fixture"],
            "treasury_unchanged": True,
            "obsolete_banner": {"label": "OBSOLETE", "visible_bounds": banner_bounds},
            "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic original Obsolete case")
    case, = request["cases"]
    setup, = read_json(production.CASES)["cases"]
    preceding, = read_json(retire.PRODUCTION)["observations"]
    creation, = read_json(laser.CASES)["cases"]
    creation_evidence, = read_json(production.CREATION)["observations"]
    if case["input"]["production_prefix"] != preceding["id"]:
        raise ProtocolError("Unexpected classic Laser production prefix")
    args.artifacts.mkdir(parents=True, exist_ok=True)
    modules = (classic, city, city.picker, hud, landing, laser, paint, production, retire, spatial, stock, vision, workshop)
    files = (Path(__file__), CASES, production.CASES, retire.PRODUCTION, production.CREATION,
             *(Path(module.__file__) for module in modules))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in files)).hexdigest()
    for _ in range(setup["input"]["start_attempts"]):
        directory = Path(tempfile.mkdtemp(prefix="classic-laser-obsolete-", dir=args.artifacts))
        print(f"Private classic Laser Obsolete captures: {directory}", file=sys.stderr, flush=True)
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
    raise ProtocolError("No classic Obsolete start met the inherited two-mineral precondition")


if __name__ == "__main__":
    main()
