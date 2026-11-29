#!/usr/bin/env python3
"""Measure original AAA Tracking defense during a paired Gun Needlejet attack."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_psi_presentation_original as battle, ai_production_original as units
from state_trace import ai_rival_attack_original as combat, ai_rival_pods_original as pods, original
from state_trace import workshop_amphibious_assault_original as amphib, workshop_clean_support_original as clean
from state_trace import workshop_empath_psi_original as empath, workshop_trance_psi_original as trance
from state_trace import world_locations_original as tiles
from ui import map_hud_locations_original as hud, multiplayer_setup_original as setup, spatial
from ui import unit_orders_original as keys, workshop_police_chassis_eligibility_original as eligibility
from ui import workshop_research_auto_design_original as research, workshop_tooltips_original as pointer
from ui import workshop_trace_original as stock
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-aaa-tracking.json"
DOCUMENT = DIRECTORY / "design-workshop-aaa-tracking.md"
DESIGN, AAA, JET, DEFENDER = 66, 256, 64, 1
NAME, AIR_NAME = "AAA Scout Infantry", "Gun Needlejet"
RECIPES = ["Gun Needlejet", "Gun Tactical"]
SPECIAL = eligibility.SPECIAL


def fingerprint():
    digest = hashlib.sha256(amphib.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, fixture):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    data = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if data.count(marker) != 1 or fixture["gaian_added_technologies"] != ["DocAir", "MilAlg"]:
        raise ProtocolError("Original AAA probe requires its declared Gaian technology source")
    changed = data.replace(marker, b"TECH, Ecology, TECH, DocAir, TECH, MilAlg, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(data).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def ability_layout(image, ocr, focus):
    rect = SPECIAL.dialog_outline(image, (192, 285, 832, 475))
    _, top, _, bottom = rect
    title = SPECIAL.glyph(image, ocr, "title", (404, top + 9, 612, top + 27), SPECIAL.BLUE, "title-panel")
    if title["label"] != "SELECT SPECIAL ABILITY":
        raise VisionError("Original AAA ability picker is not visible")
    rows = list(SPECIAL.NESTED.runs(range(top + 35, bottom - 38), lambda y: image.getpixel((213, y)) in
                                   spatial.CONTROL_FILL, (15, 17)))
    labels = ("NO SPECIAL ABILITY", "DEEP RADAR: SEES 2 SPACES",
              "AIR SUPERIORITY: ATTACKS AIR UNITS", "AAA TRACKING: X2 VS. AIR ATTACKS")
    if len(rows) != len(labels):
        raise VisionError("Original AAA picker does not have its four visible items")
    output = [
        element("dialog", "dialog", title["label"], rect, "painted-outline"),
        element("title-panel", "panel", "Dialog title panel",
                bounds(image, (204, top + 4, 820, top + 32), {SPECIAL.OUTLINE}), "painted-frame", "dialog"),
        title,
        element("choices", "list", "Ability choices",
                bounds(image, (207, rows[0][0] - 4, 815, rows[-1][1] + 3), {SPECIAL.OUTLINE}),
                "painted-frame", "dialog"),
    ]
    for index, ((upper, lower), label) in enumerate(zip(rows, labels, strict=True)):
        identity = f"option-{index}"
        label_box = (214, upper + 1, 705, lower)
        if index == 3:
            prefix = SPECIAL.glyph(image, ocr, "name", (214, upper + 1, 324, lower), SPECIAL.BLACK, identity)
            if not prefix["label"].startswith("AAA TRACKING"):
                raise VisionError("Original AAA Tracking choice does not match its paint")
            glyph = element(identity + "-label", "text", label, bounds(image, label_box, {SPECIAL.BLACK}),
                            "glyph-pixels", identity)
        else:
            glyph = SPECIAL.glyph(image, ocr, identity + "-label", label_box, SPECIAL.BLACK, identity)
            if glyph["label"] != label:
                raise VisionError(f"Original AAA picker expected {label}, read {glyph['label']}")
        selected = image.getpixel((610, upper + 4)) in eligibility.aircraft.abilities.SELECTED_FILL
        if selected != (index == focus):
            raise VisionError("Original AAA ability picker selection has not settled")
        output.extend((
            element(identity, "option", label, bounds(image, (208, upper, 813, lower), spatial.CONTROL_FILL),
                    "painted-control", "choices", row=index, selected=selected), glyph,
        ))
        if index:
            output.append(SPECIAL.glyph(image, ocr, identity + "-cost", (702, upper + 1, 809, lower),
                                        SPECIAL.BLACK, identity))
    buttons = (
        ("ok", (208, bottom - 34, 511, bottom - 6), (332, bottom - 27, 382, bottom - 10)),
        ("cancel", (511, bottom - 34, 815, bottom - 6), (617, bottom - 27, 710, bottom - 10)),
    )
    return output + list(SPECIAL.buttons(image, ocr, buttons))


def author(driver, vision, directory, controls):
    trace = []
    steps = ("open-workshop", "open-ability-picker", "focus-deep-radar", "focus-air-superiority", "focus-aaa",
             "choose-aaa", "apply-design", "done")
    focus = {"open-ability-picker": 0, "focus-deep-radar": 1, "focus-air-superiority": 2, "focus-aaa": 3}
    for phase, control in zip(steps, controls, strict=True):
        if isinstance(control, str):
            keys.raw_key(driver, control)
        else:
            driver.click(*control)
        pointer.move(driver, [20, 20])
        if phase == "done":
            continue
        frame = directory / f"{phase}.png"

        def observe(source):
            image = source.convert("RGB")
            designs, draft = trance.design_state(driver, True)
            if phase in focus:
                items = ability_layout(image, vision.vision, focus[phase])
                render = None
            else:
                items, render = research.workshop_layout(driver, frame, image, vision)
                items = [row for row in items if row["id"] not in ("draft-cost", "draft-stats")]
                items.extend((
                    element("draft-cost", "text", f"COST: {render['cost_minerals']}",
                            bounds(image, (455, 225, 569, 243), {stock.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
                    element("draft-stats", "text", None,
                            bounds(image, (414, 418, 613, 445), {stock.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
                ))
            expected = AAA if phase in ("choose-aaa", "apply-design") else 2
            names = [*RECIPES, NAME] if phase == "apply-design" else RECIPES
            if ((draft["slot"], draft["ability_flags"]) != (DESIGN, expected)
                    or tuple(draft[key] for key in trance.COMPONENTS) != (0, 0, 0, 1)
                    or [(row["slot"], row["name"]) for row in designs] != list(enumerate(names, 64))):
                raise VisionError("Original AAA draft or committed roster has not settled")
            return {"action": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": trance.layout(image, items)}
        trace.append(vision.wait(driver, observe, frame, 25))
    return trace, trace[-1]["designs"]


def air_picker(source, vision, focused):
    image = source.convert("RGB")
    ocr = vision.vision
    outline = bounds(image, (155, 230, 869, 544), {SPECIAL.OUTLINE})
    title = research.glyph(image, ocr, "create-title", (366, 237, 655, 258), SPECIAL.BLUE, "create-dialog")
    if title["label"] != "SELECT TYPE OF UNIT TO CREATE":
        raise VisionError("Original AAA scenario unit picker is not visible")
    result = [
        element("create-dialog", "dialog", title["label"], outline, "painted-outline"), title,
        element("create-list", "list", "Unit types", bounds(image, (164, 264, 854, 501), {SPECIAL.OUTLINE}),
                "painted-frame", "create-dialog"),
    ]
    for identity, label, role, scope in (
        ("scroll-up", "Scroll up", "button", (831, 270, 851, 291)),
        ("scroll-thumb", "Scroll thumb", "scrollbar", (831, 435, 851, 455)),
        ("scroll-down", "Scroll down", "button", (831, 475, 851, 495)),
    ):
        result.append(element(identity, role, label, bounds(image, scope, {(53, 61, 115), (17, 50, 79)}),
                              "painted-control", "create-list"))
    for index, expected in enumerate(("UNITY GUNSHIP", "GUN NEEDLEJET", "GUN TACTICAL", "AAA SCOUT INFANTRY")):
        y = 269 + index * 19
        identity = f"create-option-{index}"
        label = research.glyph(image, ocr, identity + "-label", (177, y + 1, 451, y + 17), clean.city.BLACK, identity)
        selected = image.getpixel((803, y + 7)) in eligibility.aircraft.abilities.SELECTED_FILL
        if label["label"] != expected or selected != (focused and index == 1):
            raise VisionError("Original AAA aircraft choice or focus has not settled")
        result.extend((
            element(identity, "option", expected, bounds(image, (169, y, 832, y + 18), spatial.CONTROL_FILL),
                    "painted-control", "create-list", selected=selected), label,
        ))
    for index, expected in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL")):
        x = 170 + index * 137
        identity = "create-" + expected.lower()
        label = research.glyph(image, ocr, identity + "-label", (x + 22, 513, x + 111, 530), clean.city.BLACK, identity)
        if label["label"] != expected:
            raise VisionError("Original AAA scenario creation footer has changed")
        result.extend((element(identity, "button", expected, bounds(image, (x, 508, x + 135, 533), spatial.CONTROL_FILL),
                               "painted-control", "create-dialog"), label))
    return trance.layout(image, result)


def editor_warning(source, vision, selected):
    image = source.convert("RGB")
    ink = (92, 124, 188)
    ocr = vision.vision
    title = research.glyph(image, ocr, "editor-title", (366, 260, 663, 281), ink, "editor-warning")
    if title["label"] != "SCENARIO EDITOR":
        raise VisionError("Original Scenario Editor warning is not visible")
    items = [
        element("editor-warning", "dialog", title["label"], bounds(image, (190, 250, 836, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        title,
    ]
    for index, box in enumerate(((210, 290, 809, 310), (210, 310, 795, 331))):
        items.append(research.glyph(image, ocr, f"warning-line-{index}", box, ink, "editor-warning"))
    for index, (label, upper, lower, text_box) in enumerate((
        ("NO", 337, 362, (213, 340, 261, 359)),
        ("YES", 360, 384, (213, 362, 262, 381)),
        ("OK", 388, 416, (491, 391, 529, 413)),
    )):
        identity = "editor-" + label.lower()
        actual = setup.contrasted(ocr, image, text_box, dark=True)
        if actual != label and (label, actual) != ("YES", "YOS"):
            raise VisionError(f"Original Scenario Editor expected {label}, read {actual}")
        control = bounds(image, (210, upper, 812, lower), spatial.CONTROL_FILL)
        extra = {}
        if index < 2:
            active = image.getpixel((720, (upper + lower) // 2)) in eligibility.aircraft.abilities.SELECTED_FILL
            if active != (index == selected):
                raise VisionError("Original Scenario Editor warning focus has not settled")
            extra["selected"] = active
        items.extend((
            element(identity, "option" if index < 2 else "button", label, control,
                    "painted-control", "editor-warning", **extra),
            element(identity + "-label", "text", label, bounds(image, text_box, {SPECIAL.BLACK}),
                    "glyph-pixels", identity),
        ))
    return trance.layout(image, items)


def place_jet(driver, vision, directory, opening):
    keys.raw_key(driver, "ctrl+k")
    warning = vision.wait(driver, lambda im: editor_warning(im, vision, 0), directory / "editor-warning.png", 20)
    driver.click(229, 373)
    pointer.move(driver, [20, 20])
    warning_yes = vision.wait(driver, lambda im: editor_warning(im, vision, 1),
                              directory / "editor-warning-yes.png", 20)
    driver.click(510, 402)
    original.stable(driver, vision, directory / "editor-on.png", 20, 1)
    if clean.native(driver)["editor"] != {"active": True, "used": True}:
        raise ProtocolError("Original AAA scenario editor did not activate")
    menu = clean.open_create(driver, vision, directory, "place-needlejet")
    start = vision.wait(driver, lambda im: clean.create_layout(im, vision, False), directory / "create-list.png", 20)
    driver.click(839, 465)
    driver.click(839, 465)
    scrolled = vision.wait(driver, lambda im: air_picker(im, vision, False), directory / "create-scrolled.png", 20)
    driver.click(300, 296)
    pointer.move(driver, [20, 20])
    choice = vision.wait(driver, lambda im: air_picker(im, vision, True), directory / "create-focused.png", 20)
    driver.click(654, 520)
    pointer.move(driver, [20, 20])
    original.stable(driver, vision, directory / "placed.png", 20, 1)
    world = clean.full_world(driver)
    placed, = world["units"][len(opening["units"]):]
    if ((placed["runtime_id"], placed["owner"], placed["prototype_id"], placed["home_base_id"],
         placed["x"], placed["y"], placed["movement_spent"]) != (7, 1, JET, 0, 19, 67, 0)
            or dict(world, units=world["units"][:-1]) != opening):
        raise ProtocolError("Original AAA fixture did not place exactly one homed Needlejet")
    driver.click(24, 538)
    keys.raw_key(driver, "ctrl+k")
    pointer.move(driver, [20, 20])
    original.stable(driver, vision, directory / "editor-off.png", 20, 1)
    if clean.native(driver)["editor"] != {"active": False, "used": True}:
        raise ProtocolError("Original AAA scenario editor did not deactivate after placement")
    return {"warning": warning, "warning_yes": warning_yes, "menu": menu, "opening": start,
            "scrolled": scrolled, "focused": choice, "unit": placed}, world


def preference_layout(source, vision):
    image = source.convert("RGB")
    ocr = vision.vision
    reading = research.preferences.preferences(image, ocr, "advanced")
    items = [element("preferences", "window", "Advanced Preferences", reading["frame"], "painted-frame")]
    for index, (label, control) in enumerate(reading["controls"].items()):
        identity = f"preferences-control-{index}"
        items.append(element(identity, "button", label, control["painted_bounds"], "painted-control",
                             "preferences", selected=control["highlighted"]))
    for index, row in enumerate(reading["rows"]):
        identity = f"preference-{index}"
        items.extend((
            element(identity, "checkbox", row["label"], row["checkbox_bounds"], "checkbox-pixels",
                    "preferences", selected=row["checked"]),
            element(identity + "-label", "text", row["label"], row["label_bounds"], "glyph-pixels", "preferences"),
        ))
    return trance.layout(image, items)


def defender_setup(driver, world, fixture, design, committed):
    prepared = amphib.prepare_defender(driver, world, fixture)
    if design == 2:
        return prepared
    if design != committed["slot"] or committed["ability_flags"] != AAA or prepared["units"][DEFENDER]["prototype_id"] != 2:
        raise ProtocolError("Original AAA defender fixture requires the declared Scout and Workshop recipe")
    m = original.NativeMemory(driver)
    try:
        address = m.address(units.UNIT_TABLE + DEFENDER * units.UNIT_STRIDE + 10)
        previous, wanted = struct.pack("<h", 2), struct.pack("<h", design)
        with Path(m.file.name).open("r+b", buffering=0) as writable:
            if (m.read(address, 2) != previous or os.pwrite(writable.fileno(), wanted, address) != 2
                    or m.read(address, 2) != wanted):
                raise ProtocolError("Original AAA defender design pointer failed its readback")
    finally:
        m.close()
    expected = deepcopy(prepared)
    expected["units"][DEFENDER].update(prototype_id=design, prototype_name=committed["name"])
    actual = clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original AAA defender design fixture changed another world field")
    return actual


def native(driver, fixture):
    result = clean.native(driver)
    world = result["world"]
    m = original.NativeMemory(driver)
    try:
        selection = [m.image_word(v, signed=True) for v in (hud.production.MAP_MODE, hud.production.MAP_SELECTION)]
        relations = combat.relations(m)
        morale = []
        for row in world["units"]:
            if (row["prototype_id"] == JET and row["owner"] == 1) or row["owner"] == 2:
                address = m.address(units.UNIT_TABLE + row["runtime_id"] * units.UNIT_STRIDE + 36)
                morale.append({"slot": row["runtime_id"], "value": m.read(address, 1)[0]})
    finally:
        m.close()
    cells = {tuple(fixture[k]) for k in ("home", "defender_tile")}
    anchors = [{"tile_xy": row[1:3], "contour": row[4], "region": row[5], "visibility_mask": row[6],
                 "occupant": row[8], "items": row[9]}
               for row in tiles.tiles_at_checkpoint(driver, world["map"])["tiles"] if (row[1], row[2]) in cells]
    presentation = battle.native_presentation(driver)
    rectangles = presentation["battle_rectangles"]
    if rectangles:
        rectangles["left-faction-panel"] = rectangles.pop("hive-faction-panel")
        rectangles["right-faction-panel"] = rectangles.pop("gaian-faction-panel")
    return dict(result, selection=selection, relations=[relations[1, 2], relations[2, 1]],
                morale=morale, tiles=anchors, battle_view=presentation)


def map_layout(source, vision, fuel=None):
    image = source.convert("RGB")
    ocr = vision.vision
    items = [
        element("tile-pane", "panel", "Tile pane", bounds(image, (138, 568, 242, 701), {hud.GREEN_OUTLINE}),
                "painted-frame"),
        element("turn-complete", "button", "TURN COMPLETE",
                bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT}), "painted-outline"),
    ]
    for name, region, compact in (
        ("tile-coordinates", (180, 673, 240, 698), True), ("current-unit", (8, 634, 136, 655), False),
        ("current-moves", (8, 695, 75, 709), True),
    ):
        label = text(image, region, hud.GREEN_TEXT, ocr, compact=compact)
        items.append(element(name, "text", label, bounds(image, region, {hud.GREEN_TEXT}), "glyph-pixels",
                             "tile-pane" if name == "tile-coordinates" else None))
    if fuel is not None:
        region = (42, 710, 103, 724)
        ink = (0, 255, 0)
        amount = text(image, region, ink, ocr, compact=True)
        if amount != fuel:
            raise VisionError(f"Original AAA Needlejet fuel differs: {amount}")
        items.append(element("fuel", "text", f"FUEL: {amount}",
                             bounds(image, (12, 709, 105, 724), {ink, hud.GREEN_TEXT}), "glyph-pixels"))
    return {"locations": trance.layout(image, items)}


def spotted(source, vision, name):
    image = source.convert("RGB")
    region = (380, 522, 647, 543)
    ink = (232, 212, 140)
    label = text(image, region, ink, vision.vision)
    if f"HIVE {name.upper()} UNIT SPOTTED" not in label:
        raise VisionError(f"Original AAA encounter spotted another design: {label}")
    return {"locations": trance.layout(image, [element("spotted", "text", label,
                         bounds(image, region, {ink}), "glyph-pixels")])}


def odds_dialog(vision, source):
    image = source.convert("RGB")
    ocr = vision.vision
    blue, highlight = (92, 124, 188), (132, 192, 200)
    header, opening, body = (396, 260, 625, 282), (387, 289, 840, 311), (387, 311, 842, 331)
    caption = text(image, header, blue, ocr)
    introduction = text(image, opening, blue, ocr)
    question = text(image, body, blue, ocr)
    ratio = re.fullmatch(r"(\d+)TO(\d+):?", text(image, body, highlight, ocr, compact=True))
    if (caption != "SECURITY CHIEF" or not introduction.startswith("OUR FORCES ARE READY")
            or not question.startswith("ODDS ARE") or not question.endswith("THEM TO PROCEED?") or ratio is None):
        raise VisionError("Original AAA attack odds are not fully visible")
    odds = [int(value) for value in ratio.groups()]
    entries, selected, controls = empath.live.read_choices(vision, image, (430, 452), 480)
    if entries[0] != "NO. CALL OFF THE ATTACK." or not entries[1].endswith("PROCEED AS ORDERED."):
        raise VisionError("Original AAA combat options are not fully visible")
    entries[1] = "YES. PROCEED AS ORDERED."
    items = [
        element("dialog", "dialog", caption, bounds(image, (168, 250, 856, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        element("caption", "text", caption, bounds(image, header, {blue}), "glyph-pixels", "dialog"),
        element("introduction", "text", introduction, bounds(image, opening, {blue}), "glyph-pixels", "dialog"),
        element("odds", "text", f"ODDS ARE {odds[0]} TO {odds[1]}: SHALL I ORDER THEM TO PROCEED?",
                bounds(image, body, {blue, highlight}), "glyph-pixels", "dialog"),
        element("odds-quote", "text", f"{odds[0]} TO {odds[1]}", bounds(image, body, {highlight}),
                "highlighted-glyph-pixels", "odds"),
        element("illustration", "image", "Attack illustration",
                bounds(image, (177, 286, 379, 409), {(30, 53, 30)}), "painted-frame", "dialog"),
    ]
    items.extend(dict(control, parent="dialog", label=entries[index] if index < 2 else "OK")
                 for index, control in enumerate(controls))
    for identity, label, box in (
        ("row-0", entries[0], (184, 422, 463, 437)),
        ("row-1", entries[1], (184, 444, 463, 459)),
        ("ok", "OK", (491, 473, 531, 491)),
    ):
        items.append(element(identity + "-label", "text", label, bounds(image, box, {SPECIAL.BLACK}),
                             "glyph-pixels", identity))
    return {"odds": odds, "entries": entries, "selected": selected, "locations": trance.layout(image, items)}


def odds(source, vision, selected, uses_aaa):
    output = odds_dialog(vision, source)
    if output["selected"] != selected:
        raise VisionError("Original AAA Proceed selection has not settled")
    image = source.convert("RGB")
    ocr = vision.vision
    items = output["locations"]["elements"]
    for identity, name, panel, portrait, ink, labels in (
        ("left-faction", "Gaia's Stepdaughters", (4, 569, 123, 763), (12, 578, 115, 697), battle.GAIAN,
         (("GAIA'S", (10, 694, 112, 712)), ("STEPDAUGHTERS", (10, 713, 112, 735)))),
        ("right-faction", "Human Hive", (125, 569, 244, 763), (133, 578, 237, 697), battle.BLUE,
         (("HUMAN HIVE", (130, 694, 241, 715)),)),
    ):
        items.append(element(identity, "panel", name, hud.frame(image, panel, hud.DARK_OUTLINE), "painted-frame"))
        items.append(element(identity + "-portrait", "image", name,
                             spatial.measure_bounds(image, portrait, lambda pixel: pixel not in battle.PANEL_INK),
                             "painted-pixels", identity))
        for i, (label, box) in enumerate(labels):
            if text(image, box, ink, ocr) != label:
                raise VisionError(f"Original AAA faction name differs: {label}")
            items.append(element(f"{identity}-label-{i}", "text", label, bounds(image, box, {ink}),
                                 "glyph-pixels", identity))
    entries = (
        ("attacker", "GUN NEEDLEJET", (263, 578, 512, 748), (276, 654, 498, 676), battle.GAIAN, 386),
        ("defender", "HIVE AAA SCOUT INFANTRY" if uses_aaa else "HIVE SCOUT PATROL", (512, 578, 762, 748),
         (515, 653, 625 if uses_aaa else 714, 696 if uses_aaa else 675), battle.BLUE, 633),
    )
    for role, label, panel, scope, hue, left in entries:
        items.append(element(role, "panel", label, hud.frame(image, panel, hud.DARK_OUTLINE), "painted-frame"))
        if role == "defender" and uses_aaa:
            first, second = (515, 653, 632, 675), (541, 675, 609, 695)
            if [text(image, box, hue, ocr) for box in (first, second)] != ["HIVE AAA SCOUT", "INFANTRY"]:
                raise VisionError("Original AAA defender's wrapped battle name differs")
            for i, (name, box) in enumerate(zip(("HIVE AAA SCOUT", "INFANTRY"), (first, second), strict=True)):
                items.append(element(f"defender-name-{i}", "text", name, bounds(image, box, {hue}), "glyph-pixels", role))
        else:
            if text(image, scope, hue, ocr) != label:
                raise VisionError(f"Original AAA battle name differs at {role}")
            items.append(element(role + "-name", "text", label, bounds(image, scope, {hue}), "glyph-pixels", role))
        sprite = (303, 586, 375, 655) if role == "attacker" else (552, 586, 613, 655)
        items.append(element(role + "-sprite", "image", label,
                             spatial.measure_bounds(image, sprite, lambda pixel: pixel not in battle.PANEL_INK),
                             "painted-pixels", role))
        base = 586
        for index, name in enumerate((None, "HAND WEAPONS: 1" if role == "attacker" else "NO ARMOR: 1",
                                     "GREEN: -12%")):
            y = base + 14 * index
            items.append(element(f"{role}-stat-{index}", "text", name,
                                 bounds(image, (left, y, left + 125, y + 14), {battle.TEAL}), "glyph-pixels", role))
        row = 3
        if role == "defender" and uses_aaa:
            box = (633, 628, 756, 643)
            modifier = text(image, box, battle.TEAL, ocr)
            if "TRACKING" not in modifier or "100%" not in modifier:
                raise VisionError(f"Original AAA tracking modifier differs: {modifier}")
            items.append(element("aaa-modifier", "text", modifier, bounds(image, box, {battle.TEAL}),
                                 "glyph-pixels", role))
            row += 1
        y = base + 14 * row
        scope = (left, y, left + 125, y + 14)
        gold = {battle.GOLD, (184, 192, 96)}
        shades = {color for _, color in image.crop(scope).getcolors() or ()} & gold
        if len(shades) != 1:
            raise VisionError("Original AAA strength does not have a recognized paint color")
        amber, = shades
        value = text(image, scope, amber, ocr, compact=True)
        if not value or not value.replace(".", "").isdigit():
            raise VisionError(f"Original AAA strength figure is missing: {value}")
        items.append(element(role + "-strength", "text", f"STRENGTH: {value}",
                             bounds(image, scope, gold | {battle.TEAL}), "glyph-pixels", role, value=value))
        power = (left, y + 14, left + 125, y + 28)
        items.append(element(role + "-power", "text", "POWER: 10",
                             bounds(image, power, gold | {battle.TEAL}), "glyph-pixels", role))
    return output


def promotion(source, vision):
    image = source.convert("RGB")
    ocr = vision.vision
    blue = (92, 124, 188)
    regions = ((399, 260, 621, 281), (383, 288, 843, 311), (383, 311, 843, 332))
    labels = [text(image, box, blue, ocr) for box in regions]
    if (labels[0] != "SECURITY CHIEF" or "OUR GUN NEEDLEJET" not in labels[1]
            or "ACHIEVED DISCIPLINED STATUS" not in labels[2]
            or setup.contrasted(ocr, image, (490, 422, 532, 442), dark=True) != "OK"):
        raise VisionError(f"Original AAA battle promotion differs: {labels}")
    items = [
        element("dialog", "dialog", labels[0], bounds(image, (168, 250, 856, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        element("illustration", "image", None, bounds(image, (175, 285, 381, 410), {(30, 53, 30)}),
                "painted-illustration-frame", "dialog"),
        element("ok", "button", "OK", bounds(image, (175, 417, 853, 451), spatial.CONTROL_FILL),
                "painted-control", "dialog"),
        element("ok-label", "text", "OK", bounds(image, (490, 422, 532, 442), {SPECIAL.BLACK}),
                "glyph-pixels", "ok"),
    ]
    for i, (label, scope) in enumerate(zip(labels, regions, strict=True)):
        items.append(element(f"line-{i}", "text", label, bounds(image, scope, {blue}), "glyph-pixels", "dialog"))
    return {"locations": trance.layout(image, items)}


def observe(driver, vision, directory, fixture, phase, reader, expected=None, expected_count=None):
    frame = directory / f"{phase}.png"
    last_error, previous = None, None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            raw = native(driver, fixture)
            if (expected is not None and raw["world"] != expected
                    or expected_count is not None and len(raw["world"]["units"]) != expected_count):
                raise VisionError("Original AAA world has not settled")
            with vision.Image.open(frame) as source:
                visible = reader(source)
            state = {"phase": phase, **raw, **visible}
            if previous == state:
                return state
            previous = state
        except (ProtocolError, VisionError) as error:
            last_error, previous = error, None
        time.sleep(.25)
    raise VisionError(f"Original AAA checkpoint {phase} did not settle: {last_error}")


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    variant = config["defender_prototype"] == DESIGN
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture)
        original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = clean.native(driver)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        original.stable(driver, vision, directory / "done.png", 20, 1)
        if clean.full_world(driver) != opening["world"] or trance.design_state(driver, False)[0] != designs:
            raise ProtocolError("Original AAA Workshop changed an undeclared world field or lost its design")
        placement, world = place_jet(driver, vision, directory, opening["world"])
        preferences = directory / "confirm-odds.png"
        empath.preferences(driver, vision, preferences)
        with vision.Image.open(preferences) as source:
            odds_preferences = preference_layout(source, vision)
        checked = [item for item in odds_preferences["elements"]
                   if item["role"] == "checkbox" and item["label"] == "CONFIRM ODDS BEFORE ATTACKING."]
        if len(checked) != 1 or not checked[0]["selected"]:
            raise ProtocolError("Original AAA attack odds confirmation checkbox is absent")
        world = defender_setup(driver, world, fixture, config["defender_prototype"], designs[-1])
        original.seed_control(driver, fixture["seed_before_encounter"])
        trace = []

        def point(phase, reader, expected=None, expected_count=None):
            row = observe(driver, vision, directory, fixture, phase, reader, expected, expected_count)
            if row["editor"] != {"active": False, "used": True} or row["energy"] != opening["energy"]:
                raise ProtocolError("Original AAA attack changed the editor or a faction treasury")
            trace.append(row)
            return row

        prepared = point("prepared", lambda im: map_layout(im, vision, "20/20"), world)
        if prepared["selection"] != [1, 7]:
            raise ProtocolError("Original AAA fixture did not leave the Needlejet active")
        enemy = prepared["world"]["units"][DEFENDER]["prototype_name"]
        keys.raw_key(driver, config["attack_key"])
        point("spotted", lambda im: spotted(im, vision, enemy), world)

        def clear(im):
            try:
                spotted(im, vision, enemy)
            except VisionError:
                return True
            raise VisionError("Original AAA spotting footer has not cleared")

        vision.wait(driver, clear, directory / "spotting-cleared.png", 20)
        keys.raw_key(driver, config["attack_key"])
        world = deepcopy(world)
        world["units"][7]["movement_spent"] = 3
        quote = point("odds", lambda im: odds(im, vision, 0, variant), world)
        keys.raw_key(driver, "Down")
        choice = point("proceed-selected", lambda im: odds(im, vision, 1, variant), world)
        if choice["odds"] != quote["odds"]:
            raise ProtocolError("Original AAA confirmation changed its displayed odds")
        keys.raw_key(driver, "Return")
        point("promotion", lambda im: promotion(im, vision))
        driver.click(510, 432)
        pointer.move(driver, [20, 20])
        for stage in ("milestone", "gallery"):
            point(stage, lambda im: {"locations": trance.milestone_layout(im.convert("RGB"), vision, stage)})
            driver.click(925, 759)
            pointer.move(driver, [20, 20])
        settled = point("resolved", lambda im: map_layout(im, vision), expected_count=len(world["units"]) - 1)
        jets = [row for row in settled["world"]["units"] if row["owner"] == 1 and row["prototype_id"] == JET]
        if (len(jets) != 1 or any(row["owner"] == 2 for row in settled["world"]["units"])
                or settled["battle_view"]["hud_mode"]):
            raise ProtocolError("Original AAA encounter did not resolve to the visible surviving Needlejet")
        world["units"].pop(DEFENDER)
        for row in world["units"]:
            if row["runtime_id"] > DEFENDER:
                row["runtime_id"] -= 1
            if row["prototype_id"] == JET:
                row.update(damage=jets[0]["damage"], movement_spent=30)
        if settled["world"] != world:
            raise ProtocolError("Original AAA attack changed another observed all-player field")
        result = {"opening": opening, "workshop": workshop, "designs": designs, "placement": placement,
                  "odds_preferences": odds_preferences, "trace": trace}
        (directory / "progress.json").write_text(json.dumps(result, indent=2) + "\n")
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], adapter_sha256=fingerprint(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original Workshop AAA Tracking request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, result = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original AAA runtime differs across independent cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": result})
    if initial != fingerprint():
        raise ProtocolError("Original AAA inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop AAA Tracking trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
