#!/usr/bin/env python3
"""Trace actual classic Laser Squad production, its milestone and selectable unit."""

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
from ui import classic_first_turn_warning_original as turn
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_workshop_laser_original as laser
from ui import classic_workshop_locations_original as workshop
from ui import classic_workshop_stock_apply_original as stock
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-workshop-laser-production.json"
CREATION = DIRECTORY / "observations/smac-gog-classic-workshop-laser.json"
MILESTONE_GREEN = (16, 228, 0)
MILESTONE_FILL = {(32, 8, 6), (136, 12, 12)}
REPORT_TEXT = (60, 148, 124)
GUIDE_INK = (92, 124, 188)
CARD_FRAME = (28, 80, 99)


def mineral_rate(image, ocr):
    box = (712, 350, 762, 366)
    label = paint.text(image, box, (176, 212, 235), ocr, compact=True)
    match = re.search(r"\+0*(\d+)$", label)
    if not match:
        raise vision.VisionError(f"Classic city net mineral rate was unreadable in {label!r}")
    return {"net_per_turn": int(match[1]), "bounds": paint.bounds(image, box, {(176, 212, 235)})}


def city_view(image, ocr, estimate):
    data = stock.city_view(image, ocr, "LASER SQUAD")
    turns, = [row for row in data["elements"] if row["id"] == "project-turns"]
    if turns["label"] != f"TURNS: {estimate}":
        raise vision.VisionError(f"Original Laser production estimate is {turns['label']!r}")
    data["turn_estimate"] = estimate
    data["mineral_income"] = mineral_rate(image, ocr)
    return data


def click_bounds(before, target):
    if target == "turn-complete":
        return before["turn_complete"]["bounds"]
    if before["view"] == "turn-warning":
        return before["ok"]["bounds"] if target == "ok" else before["choices"][target]["bounds"]
    return stock.target_box(before, target)


def milestone(image, ocr, gallery):
    p = workshop.Painter(image, ocr)
    title = "CLOSE" if gallery else "BACK"
    p.add("action", "button", title, (821, 744, 1024, 768), MILESTONE_FILL, "painted-control")
    p.glyph("action-label", title, (888, 751, 958, 767), (0, 0, 0), "action", verify=True)
    if gallery:
        p.add("milestone-thumbnail", "image", "First vehicle prototype", (426, 282, 598, 384),
              {(4, 4, 4), (48, 41, 15)}, "painted-image-ink")
        p.add("gallery-insignia", "image", "Gallery insignia", (480, 193, 543, 252),
              {(42, 49, 48), (56, 64, 64), (72, 88, 88)}, "painted-image-ink")
    else:
        p.add("caption-panel", "panel", "Milestone caption", (248, 121, 778, 175),
              {workshop.DARK_TEXT}, "painted-frame")
        box = (250, 128, 770, 144)
        caption = paint.text(image, box, MILESTONE_GREEN, ocr)
        if "2103" not in caption or not caption.endswith("FIRST VEHICLE PROTOTYPE ON PLANET!"):
            raise vision.VisionError(f"Original classic prototype milestone read {caption!r}")
        p.glyph("caption", "FIRST VEHICLE PROTOTYPE ON PLANET", box, MILESTONE_GREEN, "caption-panel")
        p.add("milestone-image", "image", "First vehicle prototype", (210, 199, 815, 565),
              {(4, 4, 4), (48, 41, 15)}, "painted-image-ink")
    return {"view": "gallery" if gallery else "prototype-milestone", "elements": p.elements}


def produced_map(image, ocr, screen):
    p = workshop.Painter(image, ocr)
    selection = screen != "production-notice"
    guide = screen == "unit-guide"
    campaign = turn.label(image, ocr, (784, 726, 900, 741), "MISSION YEAR 2103", hud.TEAL_TEXT, compact=True)
    p.panel("unit-pane", "Selected unit pane", (4, 568, 138, 650 if guide else 763), clipped=guide)
    p.add("unit-flag", "image", "Gaian unit flag", (16, 579, 49, 609), hud.FLAG,
          "painted-icon", "unit-pane")
    p.art("unit-icon", "Laser Squad" if selection else "Scout Patrol", (51, 578, 109, 628), "unit-pane")
    p.glyph("unit-name", "LASER SQUAD" if selection else "SCOUT PATROL",
            (32, 637, 118, 650 if guide else 655), hud.GREEN_TEXT, "unit-pane", verify=not guide,
            clipped=guide)
    if guide:
        unit_guide(p)
    else:
        p.panel("occupants", "Tile occupants", (138, 701, 765, 763))
        for identity, label, x, stats in (
            ("laser-card", "Laser Squad", 209, "2-1-1"),
            ("scout-card", "Scout Patrol", 275, "1-1-1"),
        ):
            occupant(p, identity, label, x, stats, selected=(identity == "laser-card") == selection)
        if selection:
            for identity, label, box in (
                ("unit-stats", "(2-1-1)", (32, 652, 118, 668)),
                ("morale", "GREEN", (10, 668, 131, 682)),
                ("home", "GAIA'S LANDING", (12, 682, 122, 696)),
                ("moves", "MOVES:1", (12, 696, 100, 709)),
                ("orders", "NO ORDERS", (10, 708, 131, 724)),
            ):
                p.glyph(identity, label, box, hud.GREEN_TEXT, "unit-pane", verify=True)
        else:
            p.panel("messages", "Map message pane", (267, 582, 496, 678))
            p.glyph("build-notice", "GAIA'S LANDING BUILDS LASER SQUAD.", (290, 584, 493, 604),
                    REPORT_TEXT, "messages", verify=True)
            p.add("notice-marker", "indicator", "Production message marker", (270, 585, 290, 603),
                  {(40, 66, 61), hud.GREEN_TEXT}, "painted-icon", "messages")
    return {"view": screen, "year": 2103, "campaign_year": campaign, "elements": p.elements}


def occupant(p, identity, label, x, stats, selected):
    outline = p.image.getpixel((x + 3, 707)) == CARD_FRAME
    if outline != selected:
        raise vision.VisionError(f"Original classic {label} occupant highlight has not settled")
    first = len(p.elements)
    p.add(f"{identity}-flag", "image", "Gaian unit flag", (x + 4, 709, x + 26, 738),
          hud.FLAG, "painted-icon", identity)
    p.art(f"{identity}-icon", label, (x + 27, 709, x + 62, 744), identity)
    p.glyph(f"{identity}-stats", stats, (x + 12, 742, x + 58, 754), (235, 235, 235), identity)
    if outline:
        bounds = paint.bounds(p.image, (x, 706, x + 65, 757), {CARD_FRAME})
        measurement = "painted-frame"
    else:
        bounds = paint.union([item["bounds"] for item in p.elements[first:]])
        measurement = "visible-content-union"
    p.elements.insert(first, paint.element(identity, "option", label, bounds, measurement, "occupants",
                                           selected=outline))


def unit_guide(p):
    p.add("unit-guide", "dialog", "First produced unit guidance", (4, 650, 644, 764),
          workshop.FRAME, "painted-frame")
    p.panel("guide-message", "Produced unit message", (17, 667, 633, 721), "unit-guide")
    lines = ((22, 672, 631, 692), (22, 693, 631, 712))
    first = paint.text(p.image, lines[0], GUIDE_INK, p.ocr)
    if "PRODUCED A NEW LASER SQUAD UNIT" not in first:
        raise vision.VisionError(f"Original classic first-unit message read {first!r}")
    for index, bounds in enumerate(lines, 1):
        p.add(f"guide-line-{index}", "text", None, bounds, {GUIDE_INK}, "glyph-pixels", "guide-message")
    p.button("guide-close", "CLOSE", (22, 724, 626, 748), "unit-guide", verify=True)
    # The last visible row belongs to the fixed attachment point of the
    # leader. Its angle above that point follows the generated map location.
    p.add("guide-leader-origin", "indicator", "Visible origin of the guide pointer", (318, 649, 335, 650),
          workshop.TOUR_POINTER, "painted-indicator")


def completed_design(image, ocr):
    p = workshop.Painter(image, ocr)
    p.panel("body", "Design Workshop controls", laser.body_region(image))
    p.panel("preview", "Completed draft preview", (348, 170, 674, 488), "body")
    p.glyph("draft-name", "LASER SQUAD", (422, 200, 598, 224), workshop.TEXT, "preview", verify=True)
    p.glyph("draft-quote", "COST: 20", (473, 225, 550, 243), workshop.TEXT, "preview", verify=True)
    p.glyph("prototype-complete", "PROTOTYPE COMPLETE", (433, 242, 594, 256), workshop.TEXT,
            "preview", verify=True)
    p.glyph("preview-stats", "2-1-1", (479, 420, 538, 443), workshop.TEXT, "preview")
    selected = laser.status_and_roster(p, "reopened", "EXAMINING PREVIOUS DESIGN", ["1. LASER"], False)
    p.glyph("usage-name", "LASER SQUAD", (131, 576, 224, 592), workshop.DARK_TEXT, "context", verify=True)
    for identity, label, top in (("active", "1 ACTIVE", 609), ("production", "1 IN PRODUCTION", 624)):
        p.glyph(f"usage-{identity}", label, (134, top, 224, top + 15), hud.GREEN_TEXT, "context")
    active = paint.text(image, (158, 609, 169, 624), hud.GREEN_TEXT, ocr)
    production = paint.text(image, (138, 625, 148, 638), hud.GREEN_TEXT, ocr)
    if (active, production) != ("1", "1"):
        raise vision.VisionError(f"Original Laser usage counts read {active!r} and {production!r}")
    p.art("usage-icon", "Laser Squad", (41, 602, 119, 676), "context")
    return {"view": "completed-design", "roster_selection": selected, "elements": p.elements,
            "rendered_usage": {"active": int(active), "in_production": int(production)}}


def read_view(image, ocr, step):
    screen = step["screen"]
    if screen == "highlighted":
        return laser.production_view(image, ocr, step)
    if screen == "city":
        return city_view(image, ocr, step["estimate"])
    if screen == "map":
        return turn.map_year(image, ocr, step["year"])
    if screen == "warning":
        return turn.warned(image, ocr, step.get("affirmative", False))
    if screen in ("milestone", "gallery"):
        return milestone(image, ocr, screen == "gallery")
    if screen in ("production-notice", "unit-guide", "laser-unit"):
        return produced_map(image, ocr, screen)
    if screen == "completed-design":
        return completed_design(image, ocr)
    return laser.workshop_view(image, ocr, "reopened")


def capture(driver, ocr, artifacts, settings, creation_case, creation_record):
    prefix_input = {**creation_case["input"], "steps": creation_case["input"]["steps"][:-2]}
    prefix = laser.capture(driver, ocr, artifacts, prefix_input)
    expected = {**creation_record["output"], "trace": creation_record["output"]["trace"][:-2]}
    if canonical(prefix) != canonical(expected):
        raise ProtocolError("Original classic Laser creation prefix differs from prior evidence")
    with ocr.Image.open(artifacts / "city-before.png") as screenshot:
        rate = mineral_rate(screenshot.convert("RGB"), ocr)
    if rate["net_per_turn"] != settings["initial_minerals_per_turn"]:
        (artifacts / "outside-declared-mineral-rate.txt").write_text(str(rate["net_per_turn"]) + "\n")
        return None
    previous = prefix["trace"][-1]["locations"]
    trace = []
    for step in settings["steps"]:
        if "target" in step:
            left, top, right, bottom = click_bounds(previous, step["target"])
            x, y = step["input"]
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError(f"Original classic Laser action missed its measured target at {step['id']}")
        workshop.action(driver, step["input"])
        previous = landing.settled(driver, ocr, artifacts / f"{step['id']}.png",
                                   lambda image: read_view(image, ocr, step))
        trace.append({"id": step["id"], "locations": previous})
    return {"initial_mineral_income": rate, "creation_prefix_case": creation_record["id"],
            "source_fixture": prefix["source_fixture"], "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original classic Laser production case")
    case, = request["cases"]
    setup, = read_json(laser.CASES)["cases"]
    prior, = read_json(CREATION)["observations"]
    if prior["id"] != case["input"]["creation_prefix"]:
        raise ProtocolError("Unexpected original classic Laser creation evidence")
    args.artifacts.mkdir(parents=True, exist_ok=True)
    dependencies = (classic, landing, laser, workshop, stock, turn, hud, paint, spatial, vision)
    files = (Path(__file__), CASES, CREATION, laser.CASES, *(Path(mod.__file__) for mod in dependencies))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in files)).hexdigest()
    for _ in range(case["input"]["start_attempts"]):
        directory = Path(tempfile.mkdtemp(prefix="classic-laser-production-", dir=args.artifacts))
        print(f"Private classic Laser production captures: {directory}", file=sys.stderr, flush=True)
        with ExitStack() as close:
            ocr = vision.MenuVision()
            close.callback(ocr.close)
            driver = classic.ClassicDriver(args.assets, args.wine, directory)
            close.callback(driver.close)
            output = capture(driver, ocr, directory, case["input"], setup, prior)
            metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=fingerprint,
                            observation="painted-only", ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
        if output is not None:
            write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])
            return
    raise ProtocolError("No private original start met the declared two-mineral city precondition")


if __name__ == "__main__":
    main()
