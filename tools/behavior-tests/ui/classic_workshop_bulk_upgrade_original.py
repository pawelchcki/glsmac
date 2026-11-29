#!/usr/bin/env python3
"""Trace the original classic Workshop purchase of upgrades for two Scout Patrols."""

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
from ui import classic_workshop_individual_upgrade_original as individual
from ui import classic_workshop_laser_original as laser
from ui import classic_workshop_laser_obsolete_original as obsolete
from ui import classic_workshop_laser_production_original as production
from ui import classic_workshop_laser_retire_original as retire
from ui import classic_workshop_locations_original as workshop
from ui import classic_workshop_stock_apply_original as stock
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-workshop-bulk-upgrade.json"
BLUE = (92, 124, 188)
BLACK = (0, 0, 0)
EDGE = (49, 78, 44)
SCOUT = "SCOUT PATROL"
LASER = "LASER SQUAD"


def workshop_view(image, ocr, step):
    stage = step["screen"]
    if stage == "reopened":
        return laser.workshop_view(image, ocr, "reopened")
    p = workshop.Painter(image, ocr)
    scout = stage == "scout"
    title, stats = (SCOUT, "(1-1-1)") if scout else (LASER, "(2-1-1)")
    p.panel("body", "Design Workshop controls", laser.body_region(image))
    p.panel("preview", "Unit design preview", (348, 170, 674, 488), "body")
    p.glyph("draft-name", title, (422, 200, 598, 224), workshop.TEXT, "preview", verify=True)
    p.glyph("draft-quote", f"COST: {10 if scout else 20}", (473, 225, 550, 243),
            workshop.TEXT, "preview", verify=True)
    if not scout:
        p.glyph("prototype-complete", "PROTOTYPE COMPLETE", (433, 242, 594, 256),
                workshop.TEXT, "preview", verify=True)
    for identity, label, box in workshop.ACTIONS:
        p.button(identity, label, box, "body")
    appeared = laser.status_and_roster(p, step.get("roster", "reopened"),
        "EXAMINING BASIC UNIT" if scout else "EXAMINING PREVIOUS DESIGN",
        ["* SCOUT" if scout else "1. LASER"], False)
    uses = step["usage"]
    obsolete.context(p, title, stats, tuple(uses))
    return {"view": stage, "elements": p.elements, "roster_selection": appeared,
            "usage": {"active": uses[0], "in_production": uses[1]}}


def row(p, identity, label, top, region, selected, parent):
    sample = p.image.getpixel((region[2] - 30, top + 8)) in turn.SELECTED
    if sample != selected:
        raise vision.VisionError(f"Classic bulk purchase focus differs for {identity}")
    p.add(identity, "option", label, region, turn.SELECTED if sample else workshop.BUTTON,
          "painted-control", parent, selected=sample)
    glyph = (region[0] + 4, top + 4, region[0] + 329, top + 20)
    actual = paint.text(p.image, glyph, BLACK, p.ocr).replace("’", "'")
    if actual != label:
        raise vision.VisionError(f"Classic bulk purchase choice read {actual!r}")
    p.glyph(f"{identity}-label", label, glyph, BLACK, identity)


def purchase_quote(p, step, wallet):
    hurry = step["screen"] == "hurry"
    count = step.get("count")
    cost = 44 if hurry else 30 * count
    p.add("dialog", "dialog", "Operations Director", (197, 284, 829, 486) if hurry else (160, 252, 862, 513),
          {EDGE}, "painted-frame")
    caption = (205, 293, 819, 321) if hurry else (174, 263, 848, 291)
    p.add("caption-panel", "panel", "Caption", caption, {EDGE}, "painted-frame", "dialog")
    p.glyph("caption", "OPERATIONS DIRECTOR",
            (388, 299, 636, 316) if hurry else (389, 269, 633, 286), BLUE, "caption-panel", verify=True)
    if not hurry:
        p.add("portrait", "image", "Operations Director illustration frame", (175, 291, 381, 416),
              {(30, 53, 30)}, "painted-frame", "dialog")
    msg = (207, 322, 818, 373) if hurry else (381, 291, 849, 365)
    p.add("quote-message", "panel", "Purchase message", msg, {EDGE}, "painted-frame", "dialog")
    lines = ((210, 326, 817, 348), (210, 347, 817, 368)) if hurry else (
        (385, 296, 848, 318), (385, 318, 849, 338), (385, 339, 847, 358))
    actual = [paint.text(p.image, box, BLUE, p.ocr).replace("’", "'").replace("}", ")") for box in lines]
    full = " ".join(actual)
    price = re.search(r"COST OF (\d+)", full)
    reserve = re.search(r"WE HAVE (\d+) ENERGY CREDITS" if hurry else r"\((\d+) AVAILABLE\)", full)
    if not price or int(price[1]) != cost or not reserve or int(reserve[1]) != wallet:
        raise vision.VisionError(f"Classic bulk purchase price or reserve differs in {full!r}")
    if SCOUT not in full or (not hurry and (LASER not in full or ("SINGLE" if count == 1 else "ALL OF OUR") not in full)):
        raise vision.VisionError(f"Classic bulk purchase scope differs in {full!r}")
    p.glyph("quote-summary", f"Scout Patrol at {cost} credits",
            (210, 326, 750, 348) if hurry else lines[0], BLUE, "quote-message")
    p.glyph("quote-details", "Energy credits in reserve" if hurry else "Laser Squad upgrade price",
            lines[1], BLUE, "quote-message")
    glyph_rows = paint.bounds(p.image, (756, 326, 817, 348) if hurry else lines[2], {BLUE})[1::2]
    if hurry:
        options = (("decline", "NEVER MIND.", 375), ("confirm", "SPEND 44 ENERGY CREDITS.", 397),
                   ("partial", "MAKE PARTIAL PAYMENT.", 419))
        left, right, ok = 208, 812, (208, 447, 812, 473)
    else:
        options = (("decline", "NO, WE CAN'T AFFORD THAT.", 426),
                   ("confirm", "YES, WE NEED TO MODERNIZE OUR WEAPONRY.", 448))
        left, right, ok = 180, 841, (180, 477, 841, 502)
    for index, (identity, label, top) in enumerate(options):
        row(p, identity, label, top, (left, top, right, top + 22), index == step["focus"], "dialog")
    p.add("ok", "button", "OK", ok, workshop.BUTTON, "painted-control", "dialog")
    p.glyph("ok-label", "OK", (495, 452, 528, 467) if hurry else (496, 481, 526, 497),
            BLACK, "ok", verify=True)
    return {"view": step["screen"], "elements": p.elements,
            "quote": {"cost": cost, "source_units": count, "matches_displayed_reserve": True,
                      "reserve_glyph_rows": glyph_rows}}


def city_wallet(image, ocr):
    label = paint.text(image, (216, 472, 254, 486), workshop.TEXT, ocr, compact=True)
    if not label.isdigit():
        raise vision.VisionError(f"Classic city treasury read {label!r}")
    return int(label)


def city_view(image, ocr, step, wallet):
    result = stock.city_view(image, ocr, step["project"])
    label, = [item for item in result["elements"] if item["id"] == "project-turns"]
    expected = f"TURNS: {step['estimate']}"
    if label["label"] != expected or city_wallet(image, ocr) != wallet:
        raise vision.VisionError("Classic city estimate or treasury differs during bulk upgrade")
    return {**result, "estimate": step["estimate"], "mineral_income": production.mineral_rate(image, ocr)}


def scout_picker(image, ocr):
    picker = stock.city.picker
    p = workshop.Painter(image, ocr)
    p.add("scout-card", "option", SCOUT, (310, 68, 444, 175), picker.CARD_EDGE,
          "painted-frame", selected=True)
    p.glyph("scout-card-name", SCOUT, (325, 73, 428, 91), (88, 140, 44), "scout-card", verify=True)
    p.add("scout-card-outline", "indicator", "Selected Scout Patrol", (311, 69, 443, 174),
          {picker.FOCUS_COLOR}, "painted-indicator", "scout-card")
    if image.getpixel((180, 70)) == picker.FOCUS_COLOR:
        raise vision.VisionError("Original production picker still highlights Laser Squad")
    for identity, box in picker.FOOTER:
        stock.city_button(p, identity, identity.upper(), box)
    return {"view": "scout-picker", "elements": p.elements, "selected_index": 1}


def map_view(image, ocr, screen):
    if screen == "first-laser":
        return production.produced_map(image, ocr, "laser-unit")
    p = workshop.Painter(image, ocr)
    upgraded = screen == "three-lasers"
    year = 2103 if screen == "map-hurried" else 2104
    title, stats = (LASER, "(2-1-1)") if upgraded or year == 2103 else (SCOUT, "(1-1-1)")
    p.panel("unit-pane", "Selected unit", (4, 568, 138, 763))
    for identity, label, box in (
        ("unit-name", title, (31, 637, 118, 655)),
        ("unit-stats", stats, (32, 652, 118, 668)),
        ("home", "GAIA'S LANDING" if year == 2103 else "INDEPENDENT", (12, 682, 122, 696)),
        ("moves", "MOVES:1", (12, 696, 100, 709)),
    ):
        p.glyph(identity, label, box, hud.GREEN_TEXT, "unit-pane", verify=True)
    p.panel("occupants", "Tile occupants", (138, 701, 765, 763))
    built = [("Laser Squad", "2-1-1"), ("Scout Patrol", "1-1-1")]
    if year == 2104:
        built.append(("Scout Patrol", "1-1-1"))
    if upgraded:
        built = [("Laser Squad", "2-1-1")] * 3
    for index, (name, stat) in enumerate(built):
        production.occupant(p, f"stack-{index}", name, 209 + 66 * index, stat,
                            selected=index == (0 if year == 2103 else 2))
    p.glyph("year", f"MISSION YEAR {year}", (784, 726, 900, 741), hud.TEAL_TEXT, None, verify=True)
    p.add("turn-complete", "button", "TURN COMPLETE", (780, 569, 1019, 598), {hud.ORANGE_TEXT}, "painted-control")
    if screen == "scout-born":
        p.panel("messages", "Map messages", (267, 582, 496, 678))
        p.glyph("scout-build-notice", "GAIA'S LANDING BUILDS SCOUT PATROL.", (290, 584, 493, 604),
                production.REPORT_TEXT, "messages", verify=True)
    return {"view": screen, "year": year, "elements": p.elements, "stack_labels": [label for label, _ in built]}


def project(image, ocr, step, wallet):
    state = step["screen"]
    if state in ("first-laser", "map-hurried", "scout-born", "three-lasers"):
        if retire.credits(image, ocr) != wallet:
            raise vision.VisionError("Classic map treasury differs during bulk upgrade")
        return map_view(image, ocr, state)
    if state == "city":
        return city_view(image, ocr, step, wallet)
    if state in ("picker", "scout-picker"):
        return obsolete.production_picker(image, ocr, False) if state == "picker" else scout_picker(image, ocr)
    if state in ("hurry", "upgrade"):
        return purchase_quote(workshop.Painter(image, ocr), step, wallet)
    if state == "turn":
        if retire.credits(image, ocr) != wallet:
            raise vision.VisionError("Classic turn confirmation changed funds before advancing")
        return turn.warned(image, ocr, step.get("affirmative", False))
    return workshop_view(image, ocr, step)


def bounds_for(state, target):
    if state["view"] == "turn-warning":
        return state["ok"]["bounds"] if target == "ok" else state["choices"][target]["bounds"]
    if target == "scout-recipe":
        match, = [card for card in state["cards"] if card["option"] and card["option"]["label"] == SCOUT]
        return match["bounds"]
    return stock.target_box(state, target)


def stable_layout(view):
    fixed = obsolete.stable_layout(view)
    if "elements" not in fixed:
        return fixed
    # Stack sprites may have a one-pixel pose difference. Their stat and
    # flag paint remain present in the recorded cards.
    elements, moved = [], list(fixed["visible_miniatures"])
    for item in fixed["elements"]:
        if re.fullmatch(r"stack-\d+-icon", item["id"]):
            moved.append({key: item[key] for key in ("id", "label", "parent")})
        else:
            elements.append(item)
    return {**fixed, "elements": elements, "visible_miniatures": moved}


def capture(driver, ocr, directory, case, setup, prior, creation, creation_record):
    prefix = production.capture(driver, ocr, directory, setup["input"], creation, creation_record)
    if prefix is None:
        return None
    if canonical(obsolete.stable_prefix(prefix)) != canonical(obsolete.stable_prefix(prior["output"])):
        raise ProtocolError("The initial classic bulk upgrade differs from the proven production prefix")
    with ocr.Image.open(directory / "map-after-close.png") as image:
        initial_funds = retire.credits(image.convert("RGB"), ocr)
    with ocr.Image.open(directory / "close-unit-guide.png") as image:
        wallet = retire.credits(image.convert("RGB"), ocr)
    if initial_funds < case["input"]["energy_bonus"]:
        raise ProtocolError("Original classic bulk upgrade treasury did not include the declared bonus")
    initial = landing.settled(driver, ocr, directory / "bulk-ready.png",
                              lambda image: stable_layout(retire.completed(image, ocr)))
    trace = [{"id": "ready", "locations": initial}]
    for step in case["input"]["steps"]:
        if "target" in step:
            x, y = step["input"]
            left, top, right, bottom = bounds_for(trace[-1]["locations"], step["target"])
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError(f"Original classic bulk upgrade click missed the measured {step['target']}")
        workshop.action(driver, step["input"])
        wallet -= step.get("spend", 0)
        if step["screen"] == "scout-born":
            wallet = refresh_next_turn_wallet(driver, ocr, directory, step, wallet)
        state = landing.settled(driver, ocr, directory / f"bulk-{step['id']}.png",
                                lambda image: stable_layout(project(image, ocr, step, wallet)))
        trace.append({"id": step["id"], "locations": state, "charged_credits": step.get("spend", 0)})
    points = {entry["id"]: entry["locations"] for entry in trace}
    for first, last in (("select-basic-scout", "cancel-single"), ("select-two-scouts", "cancel-two"),
                        ("quote-two", "requote-two"), ("city-after-bulk", "cancel-picker")):
        if points[first] != points[last]:
            raise ProtocolError(f"Classic bulk upgrade cancel changed the measured {first} state")
    return {"production_prefix_case": prior["id"], "initial_funding_confirmed": True,
            "funding_source": driver.funding_source, "trace": trace}


def refresh_next_turn_wallet(driver, ocr, directory, step, old_wallet):
    def observed_wallet(image):
        layout = map_view(image, ocr, step["screen"])
        credits = retire.credits(image, ocr)
        if credits < old_wallet:
            raise vision.VisionError("Unexpected classic treasury dip after producing the second Scout")
        return {**stable_layout(layout), "credits": credits}
    result = landing.settled(driver, ocr, directory / "bulk-next-turn-wallet.png", observed_wallet)
    return result["credits"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic bulk Upgrade case")
    case, = request["cases"]
    setup, = read_json(production.CASES)["cases"]
    prior, = read_json(retire.PRODUCTION)["observations"]
    creation, = read_json(laser.CASES)["cases"]
    creation_record, = read_json(production.CREATION)["observations"]
    if case["input"]["production_prefix"] != prior["id"]:
        raise ProtocolError("Unexpected classic Laser production prefix")
    args.artifacts.mkdir(parents=True, exist_ok=True)
    modules = (classic, hud, individual, landing, laser, obsolete, paint, production,
               retire, spatial, stock, turn, vision, workshop)
    files = (Path(__file__), CASES, production.CASES, retire.PRODUCTION, production.CREATION,
             *(Path(module.__file__) for module in modules))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in files)).hexdigest()
    for _ in range(setup["input"]["start_attempts"]):
        directory = Path(tempfile.mkdtemp(prefix="classic-bulk-upgrade-", dir=args.artifacts))
        print(f"Private original classic bulk captures: {directory}", file=sys.stderr, flush=True)
        with ExitStack() as close:
            ocr = vision.MenuVision()
            close.callback(ocr.close)
            driver = individual.UpgradeDriver(args.assets, args.wine, directory, case["input"]["energy_bonus"])
            close.callback(driver.close)
            outcome = capture(driver, ocr, directory, case, setup, prior, creation, creation_record)
            metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=fingerprint,
                            observation="painted-only", ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
        if outcome is not None:
            write_response(metadata, [{"id": case["id"], "status": "ok", "output": outcome}])
            return
    raise ProtocolError("No classic bulk Upgrade start met the inherited two-mineral precondition")


if __name__ == "__main__":
    main()
