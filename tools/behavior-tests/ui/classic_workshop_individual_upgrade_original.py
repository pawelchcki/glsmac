#!/usr/bin/env python3
"""Trace the classic individual Upgrade Unit quote and its two treasury branches."""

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
from ui import classic_workshop_laser_obsolete_original as obsolete
from ui import classic_workshop_laser_production_original as production
from ui import classic_workshop_laser_retire_original as retire
from ui import classic_workshop_locations_original as workshop
from ui import ingame_menu_locations_original as menu
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-workshop-individual-upgrade.json"
PRICE = 30
BLUE = (92, 124, 188)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
DARK_EDGE = (49, 78, 44)
ACTION_INK = (176, 212, 235)


class UpgradeDriver(classic.ClassicDriver):
    """Apply the declared bonus to the private Gaian source before classic startup."""

    def __init__(self, assets, wine, artifacts, bonus):
        self.bonus = bonus
        super().__init__(assets, wine, artifacts)

    def start(self):
        path, = [entry for entry in (self.work / "game").iterdir() if entry.name.lower() == "gaians.txt"]
        source = path.read_bytes()
        marker = b"TECH, Physic, SOCIAL,"
        if source.count(marker) != 1:
            raise ProtocolError("Classic upgrade requires the exact private Applied Physics starting marker")
        if self.bonus:
            replacement = f"TECH, Physic, ENERGY, {self.bonus}, SOCIAL,".encode("ascii")
            changed = source.replace(marker, replacement)
            if changed.count(replacement) != 1 or changed.replace(replacement, marker) != source:
                raise ProtocolError("The private classic energy fixture changed additional source")
            path.write_bytes(changed)
        else:
            changed = source
        self.funding_source = {"added_energy_credits": self.bonus,
                               "applied_physics_sha256": hashlib.sha256(source).hexdigest(),
                               "funded_sha256": hashlib.sha256(changed).hexdigest()}
        super().start()


def menu_view(p, menus, stage, guide_visible):
    if guide_visible:
        headers = menus.headers(p.image)
        data = {"headers": menu.header_locations(p.image, headers) if headers else [],
                "menu_bounds": paint.bounds(p.image, (4, 345, 134, 512), menu.HEADER_BACKGROUND) if headers else None,
                "child": None}
    else:
        data = menu.observe(p.image, menus)
    if stage == "closed":
        if data["headers"]:
            raise vision.VisionError("The classic Action menu has not closed")
    elif len(data["headers"]) != 9 or bool(data["child"]) != (stage == "action"):
        raise vision.VisionError("The classic Action menu has not reached the declared stage")
    if stage == "action":
        child = data["child"]
        if child["parent_index"] != 4:
            raise vision.VisionError("The classic menu selection is outside Action")
        command, = [row for row in child["rows"] if row.get("label") == "UPGRADE UNIT"]
        if command["tone"] != "light" or command["right_glyph_bounds"] is None:
            raise vision.VisionError("The classic Upgrade Unit command is unavailable")
        key_box = tuple(command["right_glyph_bounds"])
        if paint.text(p.image, key_box, ACTION_INK, p.ocr, compact=True) != "CTRL+U":
            raise vision.VisionError("The classic Upgrade Unit shortcut did not read Ctrl+U")
        command["shortcut"] = "CTRL+U"
        left, top, right, bottom = command["bounds"]
        command["command_glyph_bounds"] = paint.bounds(p.image, (left, top, key_box[0] - 4, bottom), {ACTION_INK})
    return data


def modal_outline(image):
    pixels = image.load()
    upper = []
    for y in range(251, 263):
        hits = [x for x in range(152, 870) if pixels[x, y] == spatial.FRAME_GREEN]
        if len(hits) > 650 and len(hits) == hits[-1] - hits[0] + 1:
            upper.append((hits[0] - 1, y, hits[-1] + 1))
    if len(upper) != 1:
        raise vision.VisionError("Classic Upgrade Unit has no single painted upper frame stroke")
    left, top, right = upper[0]
    side_ends = []
    for x in (left, right):
        y = top + 1
        while y < 560 and pixels[x, y] == spatial.FRAME_GREEN:
            y += 1
        side_ends.append(y)
    if side_ends[0] != side_ends[1] or side_ends[0] - top < 250:
        raise vision.VisionError("Classic Upgrade Unit lacks both original side strokes")
    return [left, top, right + 1, side_ends[0]]


def upgrade_dialog(p, funded, focus, wallet):
    p.elements.append(paint.element("dialog", "dialog", "Operations Director upgrade",
                                   modal_outline(p.image), "painted-outline"))
    p.add("caption-panel", "panel", "Operations Director header", (175, 257, 848, 285),
          {DARK_EDGE}, "painted-frame", "dialog")
    p.glyph("caption", "OPERATIONS DIRECTOR", (402, 261, 619, 281), BLUE, "caption-panel", verify=True)
    p.add("portrait", "image", "Operations Director illustration frame", (173, 284, 381, 409),
          {(30, 53, 30)}, "painted-frame", "dialog")
    p.add("message-panel", "panel", "Upgrade message", (382, 285, 848, 357),
          {DARK_EDGE}, "painted-frame", "dialog")
    areas = ((385, 291, 846, 309), (385, 310, 846, 330), (385, 331, 846, 352))
    lines = [paint.text(p.image, box, BLUE, p.ocr).replace("}", ")") for box in areas]
    full = " ".join(lines)
    source = r"THIS SCOUT PATROL \(1-1-1\) UNIT (CAN|COULD) BE UPGRADED TO THE LASER SQUAD \(2-1-1\) MODEL"
    cost = re.search(r"COST OF (\d+) ENERGY CREDITS", full)
    available = re.search(r"\((\d+) CREDITS AVAILABLE\)" if funded else r"ONLY (\d+) CREDITS IN RESERVE", full)
    if not re.search(source, full) or not cost or int(cost[1]) != PRICE or not available or int(available[1]) != wallet:
        raise vision.VisionError(f"Classic original upgrade message disagrees with the unit or treasury: {full!r}")
    if funded != (wallet >= PRICE):
        raise ProtocolError("The classic upgrade fixture did not reach its declared treasury branch")
    p.glyph("source-line", "Scout Patrol to Laser Squad", areas[0], BLUE, "message-panel")
    if funded:
        p.glyph("price-line", "30 energy credits", (385, 310, 696, 330), BLUE, "message-panel")
        p.glyph("available-line", "AVAILABLE).", areas[2], BLUE, "message-panel")
        reserve_area = (699, 310, 844, 330)
    else:
        p.glyph("price-line", "30 energy credits", areas[1], BLUE, "message-panel")
        reserve_area = areas[2]
    reserve_rows = paint.bounds(p.image, reserve_area, {BLUE})[1::2]
    if funded:
        for identity, label, top, expected in (
            ("decline", "NEVER MIND—TOO EXPENSIVE.", 419, focus == 0),
            ("confirm", "VERY WELL, MAKE THE UPGRADE.", 442, focus == 1),
        ):
            selected = p.image.getpixel((800, top + 7)) in turn.SELECTED
            if selected != expected:
                raise vision.VisionError("Classic Upgrade Unit quote choice has not settled")
            p.add(identity, "option", label, (180, top, 842, top + 22),
                  turn.SELECTED if selected else workshop.BUTTON, "painted-control", "dialog", selected=selected)
            p.glyph(f"{identity}-label", label, (185, top + 3, 425, top + 19),
                    BLACK, identity, verify=True)
    p.add("ok", "button", "OK", (177, 470, 844, 495) if funded else (177, 419, 844, 445),
          workshop.BUTTON, "painted-control", "dialog")
    p.glyph("ok-label", "OK", (495, 475, 528, 491) if funded else (495, 424, 528, 440),
            BLACK, "ok", verify=True)
    return {"from": "SCOUT PATROL", "to": "LASER SQUAD", "cost": PRICE, "sufficient": funded,
            "reserve_matches_hud": True, "reserve_glyph_rows": reserve_rows}


def scout_map(p):
    p.panel("unit-pane", "Selected unit", (4, 568, 138, 763))
    p.panel("occupants", "Tile occupants", (138, 701, 765, 763))
    production.occupant(p, "laser-card", "Laser Squad", 209, "2-1-1", selected=False)
    production.occupant(p, "scout-card", "Scout Patrol", 275, "1-1-1", selected=True)
    for identity, text, area in (
        ("unit-name", "SCOUT PATROL", (31, 637, 118, 655)),
        ("stats", "(1-1-1)", (32, 652, 118, 668)),
        ("morale", "VERY GREEN (+)", (10, 668, 131, 682)),
        ("home", "INDEPENDENT", (12, 682, 90, 696)),
        ("movement", "MOVES:1", (12, 696, 78, 709)),
        ("orders", "NO ORDERS", (10, 708, 131, 724)),
    ):
        p.glyph(identity, text, area, hud.GREEN_TEXT, "unit-pane", verify=True)
    p.add("unit-flag", "image", "Gaian unit flag", (16, 579, 49, 609), hud.FLAG,
          "painted-icon", "unit-pane")
    p.art("unit-icon", "Scout Patrol", (51, 578, 109, 635), "unit-pane")


def upgraded_map(p):
    p.panel("unit-pane", "Selected unit", (4, 568, 138, 763))
    p.panel("occupants", "Tile occupants", (138, 701, 765, 763))
    production.occupant(p, "first-laser-card", "Laser Squad", 209, "2-1-1", selected=True)
    production.occupant(p, "second-laser-card", "Laser Squad", 275, "2-1-1", selected=False)
    for identity, label, bounds in (
        ("unit-name", "LASER SQUAD", (32, 637, 118, 655)),
        ("stats", "(2-1-1)", (32, 652, 118, 668)),
        ("home", "GAIA'S LANDING", (12, 682, 122, 696)),
        ("movement", "MOVES:1", (12, 696, 78, 709)),
        ("orders", "NO ORDERS", (10, 708, 131, 724)),
    ):
        p.glyph(identity, label, bounds, hud.GREEN_TEXT, "unit-pane", verify=True)
    p.add("unit-flag", "image", "Gaian unit flag", (16, 579, 49, 609), hud.FLAG,
          "painted-icon", "unit-pane")
    p.art("unit-icon", "Laser Squad", (51, 578, 113, 635), "unit-pane")


def guide(p, defending):
    top = 650 if defending else 610
    caption = "Base defense guide" if defending else "First upgrade guide"
    p.add("guide", "dialog", caption, (4, top, 644, 764), workshop.FRAME, "painted-frame")
    p.panel("guide-message", "Guide message", (17, top + 18, 633, 722), "guide")
    line_count = 2 if defending else 4
    first_line = (22, top + 22, 631, top + 42)
    text = paint.text(p.image, first_line, BLUE, p.ocr)
    if "LASER SQUAD" not in text or ("SHOULD" if defending else "HEAVILY-ARMED") not in text:
        raise vision.VisionError(f"The classic upgrade guide read {text!r}")
    for index in range(line_count):
        y = top + 22 + 20 * index
        p.glyph(f"guide-line-{index + 1}", None, (22, y, 632, y + 20), BLUE, "guide-message")
    p.add("guide-origin", "indicator", "Guide pointer attachment", (318, top - 1, 335, top),
          workshop.TOUR_POINTER, "painted-indicator")
    if defending:
        p.button("guide-suppress", "DON'T SHOW AGAIN", (22, 724, 322, 748), "guide")
        p.button("guide-close", "CLOSE", (325, 724, 626, 748), "guide", verify=True)
    else:
        p.button("guide-close", "CLOSE", (22, 724, 626, 748), "guide", verify=True)


def confirmed_design(image, ocr):
    p = workshop.Painter(image, ocr)
    p.panel("body", "Design Workshop controls", laser.body_region(image))
    p.panel("preview", "Laser Squad preview", (348, 170, 674, 488), "body")
    p.glyph("draft-name", "LASER SQUAD", (422, 200, 598, 224), workshop.TEXT, "preview", verify=True)
    p.glyph("prototype-complete", "PROTOTYPE COMPLETE", (433, 242, 594, 256),
            workshop.TEXT, "preview", verify=True)
    p.glyph("draft-quote", "COST: 20", (473, 225, 550, 243), workshop.TEXT, "preview", verify=True)
    for identity, label, area in workshop.ACTIONS:
        p.button(identity, label, area, "body")
    selected = laser.status_and_roster(p, "reopened", "EXAMINING PREVIOUS DESIGN", ["1. LASER"], False)
    obsolete.context(p, "LASER SQUAD", "(2-1-1)", (2, 1))
    return {"view": "workshop", "elements": p.elements, "roster_selection": selected,
            "rendered_usage": {"active": 2, "in_production": 1}}


def read_view(image, ocr, menus, step, opening_wallet):
    screen = step["screen"]
    if screen == "workshop-reopen":
        return obsolete.stable_layout(laser.workshop_view(image, ocr, "reopened"))
    if screen == "workshop-usage":
        return obsolete.stable_layout(confirmed_design(image, ocr))
    if screen == "city":
        return obsolete.stable_layout(production.city_view(image, ocr, 10))

    wallet = retire.credits(image, ocr)
    expected_delta = -PRICE if screen in {"upgrade-guide", "defend-guide", "upgraded"} else 0
    if wallet - opening_wallet != expected_delta:
        raise vision.VisionError(f"Classic upgrade treasury change was {wallet - opening_wallet}")
    p = workshop.Painter(image, ocr)
    p.add("menu-button", "button", "MENU", (8, 526, 120, 548), hud.HUD_BUTTON,
          "painted-control")
    p.glyph("menu-button-label", "MENU", (20, 529, 108, 549), hud.ORANGE_TEXT, "menu-button", verify=True)
    p.panel("campaign", "Campaign footer", (783, 723, 903, 760))
    p.glyph("year", "MISSION YEAR 2103", (784, 726, 900, 741), hud.TEAL_TEXT, "campaign", verify=True)
    p.glyph("treasury", "ENERGY:", (784, 740, 829, 755), hud.TEAL_TEXT, "campaign")
    is_guide = screen in ("upgrade-guide", "defend-guide")
    if screen != "dialog" and sum(image.getpixel((x, 255)) == spatial.FRAME_GREEN for x in range(152, 870)) > 650:
        raise vision.VisionError("A classic modal still covers the observed map")
    shown_menu = menu_view(p, menus, step.get("menu", "closed"), is_guide)
    reserve_rows = paint.bounds(image, (828, 740, 880, 755), {hud.TEAL_TEXT})[1::2]
    quote = None
    if is_guide:
        guide(p, defending=screen == "defend-guide")
    elif screen == "upgraded":
        upgraded_map(p)
    elif screen == "laser":
        unit = production.produced_map(image, ocr, "laser-unit")
        p.elements.extend(unit["elements"])
    else:
        scout_map(p)
        if screen == "dialog":
            quote = upgrade_dialog(p, step.get("funded", False), step.get("focus"), wallet)
    return obsolete.stable_layout({
        "view": screen, "elements": p.elements, "menu": shown_menu, "credits_delta": expected_delta,
        "credit_digit_glyph_rows": reserve_rows, "quote": quote,
    })


def target(before, name):
    if name in ("action-header", "upgrade-command"):
        menus = before["menu"]
        if name == "action-header":
            action, = [row for row in menus["headers"] if row["label"] == "ACTION"]
        else:
            action, = [row for row in menus["child"]["rows"] if row.get("label") == "UPGRADE UNIT"]
        return action["bounds"]
    return next(element["bounds"] for element in before["elements"] if element["id"] == name)


def landed_capture(driver, ocr, menus, directory, case, setup, preceding, creation, creation_evidence):
    prefix = production.capture(driver, ocr, directory, setup["input"], creation, creation_evidence)
    if prefix is None:
        return None
    if canonical(obsolete.stable_prefix(prefix)) != canonical(obsolete.stable_prefix(preceding["output"])):
        raise ProtocolError("The live classic upgrade production prefix differs from its stable source evidence")
    with ocr.Image.open(directory / "map-after-close.png") as landing_frame:
        starting_credits = retire.credits(landing_frame.convert("RGB"), ocr)
    with ocr.Image.open(directory / "close-unit-guide.png") as earned_frame:
        wallet = retire.credits(earned_frame.convert("RGB"), ocr)
    if starting_credits != 11 + case["input"]["energy_bonus"]:
        raise ProtocolError(f"The original classic starting treasury was {starting_credits}")
    start = landing.settled(driver, ocr, directory / "upgrade-ready.png",
                            lambda image: obsolete.stable_layout(retire.completed(image, ocr)))
    trace = [{"id": "ready", "locations": start}]
    for step in case["input"]["steps"]:
        if "target" in step:
            left, top, right, bottom = target(trace[-1]["locations"], step["target"])
            x, y = step["input"]
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError(f"Classic original upgrade click missed its measured target at {step['id']}")
        workshop.action(driver, step["input"])
        state = landing.settled(driver, ocr, directory / f"upgrade-checkpoint-{step['id']}.png",
                                lambda image: read_view(image, ocr, menus, step, wallet))
        trace.append({"id": step["id"], "locations": state})
    points = {entry["id"]: entry["locations"] for entry in trace}
    if not case["input"]["energy_bonus"] and points["select-scout"] != points["finished"]:
        raise ProtocolError("The underfunded classic upgrade did not preserve the selected Scout and treasury")
    if case["input"]["energy_bonus"]:
        if points["request-upgrade"] != points["reopen-quote"] or points["open-menu"] != points["decline"]:
            raise ProtocolError("Declining the classic quote changed the selected Scout, menu or treasury")
        if points["close-action-menu"] != points["close-defend-guide"]:
            raise ProtocolError("Dismissing the defense guide changed the visible two-Laser stack")
    return {"production_prefix_case": preceding["id"], "source_fixture": prefix["source_fixture"],
            "funding_source": driver.funding_source, "starting_credits": starting_credits, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    allowed = probe_request(read_json(CASES))["cases"]
    if not request["cases"] or any(case not in allowed for case in request["cases"]):
        raise ProtocolError("Expected one or both declared classic Upgrade Unit cases")
    setup, = read_json(production.CASES)["cases"]
    preceding, = read_json(retire.PRODUCTION)["observations"]
    creation, = read_json(laser.CASES)["cases"]
    creation_evidence, = read_json(production.CREATION)["observations"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    modules = (classic, hud, landing, laser, menu, menu.glyphs, obsolete, paint, production, retire,
               spatial, turn, vision, workshop)
    files = (Path(__file__), CASES, production.CASES, retire.PRODUCTION, production.CREATION,
             *(Path(module.__file__) for module in modules))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in files)).hexdigest()
    metadata, results = None, []
    for case in request["cases"]:
        if case["input"]["production_prefix"] != preceding["id"]:
            raise ProtocolError("Unexpected classic Laser production prefix")
        for _ in range(setup["input"]["start_attempts"]):
            directory = Path(tempfile.mkdtemp(prefix="classic-upgrade-", dir=args.artifacts))
            print(f"Private classic individual upgrade captures: {directory}", file=sys.stderr, flush=True)
            with ExitStack() as close:
                ocr = vision.MenuVision()
                close.callback(ocr.close)
                menus = menu.glyphs.IngameMenuVision()
                close.callback(menus.close)
                driver = UpgradeDriver(args.assets, args.wine, directory, case["input"]["energy_bonus"])
                close.callback(driver.close)
                result = landed_capture(driver, ocr, menus, directory, case, setup, preceding, creation, creation_evidence)
                receipt = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=fingerprint,
                               observation="painted-only", ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
            if result is not None:
                if metadata is not None and metadata != receipt:
                    raise ProtocolError("The two classic Upgrade Unit cases used different original runtimes")
                metadata = receipt
                results.append({"id": case["id"], "status": "ok", "output": result})
                break
        else:
            raise ProtocolError("No original classic upgrade start met the inherited two-mineral precondition")
    write_response(metadata, results)


if __name__ == "__main__":
    main()
