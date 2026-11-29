#!/usr/bin/env python3
"""Trace original High Morale at a real infantry production and engagement checkpoint."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import workshop_aaa_tracking_original as common
from state_trace import workshop_comm_jammer_original as combat
from ui import workshop_fusion_production_original as fusion
from ui import workshop_obsolete_original as picker
from ui import workshop_production_original as production
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-high-morale.json"
DOCUMENT = DIRECTORY / "design-workshop-high-morale.md"
PLAIN, TRAINED, FLAG, BORN, DEFENDER = 2, 64, 1 << 14, 7, 1
NAMES = {PLAIN: "Scout Patrol", TRAINED: "Trained Scout Infantry"}
RECIPE = (0, 0, 0, 1)


def fingerprint():
    digest = hashlib.sha256((combat.fingerprint() + fusion.fingerprint() + picker.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, fixture):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = common.original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    source = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if source.count(marker) != 1 or fixture["gaian_added_technologies"] != ["Integ"]:
        raise ProtocolError("Original High Morale fixture requires the declared Gaian technology source")
    changed = source.replace(marker, b"TECH, Ecology, TECH, Integ, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(), "gaian_original_sha256": hashlib.sha256(source).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def author(driver, vision, directory, controls):
    actions = ("open-workshop", "open-ability-picker", "focus-high-morale", "choose-high-morale", "apply-design")
    trace = []
    for phase, control in zip(actions, controls, strict=True):
        if isinstance(control, str):
            common.keys.raw_key(driver, control)
        else:
            driver.click(*control)
        common.pointer.move(driver, [20, 20])
        frame = directory / f"{phase}.png"

        def read(source):
            image = source.convert("RGB")
            designs, draft = common.trance.design_state(driver, True)
            applied = phase == "apply-design"
            chosen = phase in ("choose-high-morale", "apply-design")
            if ((draft["slot"], draft["ability_flags"]) != (TRAINED, FLAG if chosen else 0)
                    or tuple(draft[key] for key in common.trance.COMPONENTS) != RECIPE
                    or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] !=
                    ([(TRAINED, NAMES[TRAINED], FLAG)] if applied else [])):
                raise VisionError("Original High Morale draft or committed roster has not settled")
            if phase in ("open-ability-picker", "focus-high-morale"):
                items = common.eligibility.ability_picker(image, vision.vision)
                labels = [row for row in items if row["role"] == "option"]
                if ([row["label"] for row in labels] != ["NO SPECIAL ABILITY", "HIGH MORALE: GAINS MORALE UPGRADE",
                                                         "NON-LETHAL METHODS: X2 POLICE POWERS"]
                        or [row["row"] for row in labels if row["selected"]] != [int(phase == "focus-high-morale")]):
                    raise VisionError("Original High Morale picker or focus differs")
                render = None
            else:
                items, render = common.research.workshop_layout(driver, frame, image, vision)
            return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": common.trance.layout(image, items)}
        trace.append(vision.wait(driver, read, frame, 25))
    return trace, trace[-1]["designs"]


def production_cards(source, vision, native, selected):
    image = source.convert("RGB")
    ocr = vision.vision
    widget = picker.PICKER
    colors = widget.TITLE_COLORS | {(218, 134, 119)}
    if native["selected_index"] != selected:
        raise VisionError("Original High Morale production picker has a different native focus")
    items, painted = [], []
    offers = native["options"]
    for index in range(20):
        scope = picker.naval.native_cell_region(index)
        x, y, right, _ = scope
        choice = offers[index] if index < len(offers) else None
        identity = f"option-{index}"
        active = image.getpixel((x + 5, y + 2)) == widget.FOCUS_COLOR
        if active:
            painted.append(index)
        items.append(element(identity, "option", choice["label"].upper() if choice else None,
                             bounds(image, scope, widget.CARD_EDGE), "painted-frame", "production-picker",
                             selected=active, occupied=choice is not None,
                             native_id=choice["native_id"] if choice else None))
        if choice:
            caption = (x + 2, y + 5, right - 1, y + 29)
            title_ink = {color for _, color in image.crop(caption).getcolors() or ()} & colors
            if not title_ink:
                raise VisionError("Original High Morale production option lacks title ink")
            value = choice["label"].upper()
            if choice["native_id"] in NAMES:
                glyph = common.research.glyph(image, ocr, f"{identity}-label", caption, next(iter(title_ink)), identity)
                if glyph["label"] != value:
                    raise VisionError(f"Original production expected {value}, read {glyph['label']}")
            else:
                glyph = element(f"{identity}-label", "text", value, bounds(image, caption, title_ink),
                                "native-label-and-glyph-pixels", identity)
            items.append(glyph)
            for line, (upper, lower) in enumerate(((y + 80, y + 94), (y + 94, y + 105))):
                detail = (x + 2, upper, right - 1, lower)
                items.append(element(f"{identity}-detail-{line}", "text", choice["details"][line],
                                     bounds(image, detail, {widget.DETAIL_COLOR}),
                                     "native-label-and-glyph-pixels", identity))
            sprite = (x + 8, y + 29, right - 7, y + 78)
            items.append(element(f"{identity}-sprite", "image", value,
                                 common.spatial.measure_bounds(image, sprite,
                                                               lambda color: color not in widget.CARD_BACKGROUND),
                                 "painted-pixels", identity))
    if painted != [selected]:
        raise VisionError("Original High Morale production native and painted focus differ")
    items.append(element("selection-outline", "selection-highlight", offers[selected]["label"],
                         bounds(image, picker.naval.native_cell_region(selected), {widget.FOCUS_COLOR}),
                         "painted-highlight", "production-picker", selected=True))
    for identity, box in widget.FOOTER:
        painted_box = bounds(image, box, common.spatial.CONTROL_FILL)
        left, top, right, bottom = painted_box
        label = common.research.glyph(image, ocr, identity + "-label",
                                      (left + 4, top + 3, right - 4, bottom - 3), (0, 0, 0), identity)
        if label["label"] != identity.upper():
            raise VisionError("Original High Morale production picker footer differs")
        items.extend((element(identity, "button", label["label"], painted_box, "painted-control", "production-picker"),
                      label))
    return {"locations": common.trance.layout(image, fusion.grouped(items, "Measured production offers", "production-picker"))}


def city(source, vision, project):
    image = source.convert("RGB")
    ocr = vision.vision
    green = (16, 228, 0)
    blue = (53, 61, 115)
    title = common.research.glyph(image, ocr, "city-name", (396, 585, 633, 616), green, "city")
    if title["label"] != "GAIA'S LANDING":
        raise VisionError("Original High Morale production is outside Gaia's Landing")
    count = 2 if project == TRAINED else 1
    output = [title]
    parts = []
    for line in range(count):
        y = 638 + 14 * line
        label = common.research.glyph(image, ocr, f"active-project-{line}", (10, y, 135, y + 15), blue, "city")
        parts.append(label["label"])
        output.append(label)
    expected = (NAMES.get(project) or "Formers").upper()
    if " ".join(parts) != expected:
        raise VisionError(f"Original High Morale project expected {expected}, read {parts}")
    turns_box = (28, 724, 113, 744)
    turns_ink = (68, 100, 160)
    turns = text(image, turns_box, turns_ink, ocr, compact=True)
    expected_turns = "7" if project == 1 else "0"
    if turns != f"TURNS:{expected_turns}":
        raise VisionError(f"Original High Morale production turn estimate differs: {turns}")
    output.append(element("turn-estimate", "text", f"TURNS: {expected_turns}",
                          bounds(image, turns_box, {turns_ink}), "glyph-pixels", "city"))
    for identity, box in (("queue", (142, 573, 238, 597)), ("change", (138, 714, 240, 735)),
                          ("hurry", (138, 736, 240, 758)), ("base-ok", (530, 512, 770, 536))):
        area = bounds(image, box, common.spatial.CONTROL_FILL)
        left, top, right, bottom = area
        caption = common.research.glyph(image, ocr, f"{identity}-label",
                                        (left + 3, top + 2, right - 3, bottom - 2), (0, 0, 0), identity)
        output.extend((element(identity, "button", caption["label"], area, "painted-control", "city"), caption))
    return {"locations": common.trance.layout(image, fusion.grouped(output, "Measured Gaia's Landing production", "city"))}


def birth_hud(source, vision, design, include_notice):
    image = source.convert("RGB")
    ocr = vision.vision
    ink = common.hud.GREEN_TEXT
    trained = design == TRAINED
    lines = (("unit-name-0", (8, 637, 133, 654)), ("unit-name-1", (8, 653, 133, 668))) if trained else (
        ("unit-name-0", (8, 637, 133, 654)),)
    items = [common.research.glyph(image, ocr, field, scope, ink, "birth") for field, scope in lines]
    if " ".join(item["label"] for item in items) != NAMES[design].upper():
        raise VisionError("Original High Morale HUD selected a different typed unit")
    shift = 14 if trained else 0
    for identity, region in (
        ("unit-stats", (8, 653 + shift, 133, 668 + shift)),
        ("unit-morale", (8, 667 + shift, 133, 682 + shift)),
        ("home-base", (8, 681 + shift, 133, 696 + shift)),
        ("unit-moves", (8, 695 + shift, 133, 710 + shift)),
    ):
        items.append(common.research.glyph(image, ocr, identity, region, ink, "birth"))
    coordinates = (180, 673, 241, 697)
    items.append(element("tile-coordinates", "text", text(image, coordinates, ink, ocr, compact=True),
                         bounds(image, coordinates, {ink}), "glyph-pixels", "birth"))
    if include_notice:
        notice = common.research.glyph(image, ocr, "production-notice", (290, 585, 678, 603), fusion.TEAL, "birth")
        if f"BUILDS {NAMES[design].upper()}" not in notice["label"]:
            raise VisionError("Original High Morale production notice does not identify the built unit")
        items.append(notice)
    year = common.research.glyph(image, ocr, "mission-year", (784, 726, 901, 741), fusion.TEAL, "birth")
    items.append(year)
    return {"locations": common.trance.layout(image, fusion.grouped(items, "Measured produced unit HUD", "birth"))}


def prepare_enemy(driver, world, fixture):
    expected = deepcopy(world)
    enemy = expected["units"][DEFENDER]
    origin, target = fixture["defender_origin"], fixture["defender_tile"]
    if ((enemy["owner"], enemy["prototype_id"], [enemy["x"], enemy["y"]], enemy["movement_spent"])
            != (2, 2, origin, 3) or any([row["x"], row["y"]] == target for row in world["units"] + world["bases"])):
        raise ProtocolError("Original High Morale fixture requires the independently moved Hive Scout")
    memory = common.original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        table = memory.image_word(common.tiles.MAP_TILE_POINTER)
        record = common.tiles.MAP_RECORD_BYTES
        width = world["map"]["width"] // 2
        start, end = (table + record * (y * width + x // 2) for x, y in (origin, target))
        actor = memory.address(common.units.UNIT_TABLE + DEFENDER * common.units.UNIT_STRIDE)
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    status = next(row for row in (process / "status").read_text().splitlines() if row.startswith("State:"))
                    if status.split()[1] == "T":
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError("Original High Morale process did not pause for the declared encounter")

                def write(address, payload):
                    if os.pwrite(writable.fileno(), payload, address) != len(payload) or memory.read(address, len(payload)) != payload:
                        raise ProtocolError("Original High Morale declared fixture field failed its readback")

                data = memory.read(end, 12)
                terrain = struct.unpack_from("<I", data, 8)[0]
                occupied = common.tiles.VEHICLE_PRESENT
                if (data[0] >> 5 != 3 or data[1] < 60 or not data[4] & 2 or terrain & 3
                        or memory.read(actor + 48, 4) != b"\xff" * 4 or not memory.word(start + 8) & occupied):
                    raise ProtocolError("Original High Morale encounter needs visible clear land and one unstacked Scout")
                write(start + 8, struct.pack("<I", memory.word(start + 8) & ~occupied))
                write(end + 8, struct.pack("<I", terrain | occupied))
                write(end + 2, bytes([(data[2] & 0xf0) | 2]))
                write(actor, struct.pack("<hh", *target))
                relations = common.combat.relations(memory)
                for owner, peer in ((1, 2), (2, 1)):
                    relations[owner, peer] |= fixture["added_relationship_flags"]
                    write(common.combat.relation_address(memory, owner, peer), struct.pack("<I", relations[owner, peer]))
                if common.combat.relations(memory) != relations:
                    raise ProtocolError("Original High Morale encounter changed an undeclared relationship")
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    enemy.update(x=target[0], y=target[1])
    actual = common.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original High Morale encounter changed an undeclared world field")
    return actual


def battle_layout(source, vision, design, selected):
    result = common.odds_dialog(vision, source)
    if result["selected"] != selected:
        raise VisionError("Original High Morale battle focus has not settled")
    image = source.convert("RGB")
    ocr = vision.vision
    battle = common.battle
    items = result["locations"]["elements"]
    for role, label, panel, portrait, ink, lines in (
        ("left-faction", "Gaia's Stepdaughters", (4, 569, 123, 763), (12, 578, 115, 697), battle.GAIAN,
         (("GAIA'S", (10, 694, 112, 712)), ("STEPDAUGHTERS", (10, 713, 112, 735)))),
        ("right-faction", "Human Hive", (125, 569, 244, 763), (133, 578, 237, 697), battle.BLUE,
         (("HUMAN HIVE", (130, 694, 241, 715)),)),
        ("attacker", NAMES[design], (263, 578, 512, 748), (300, 586, 376, 654), battle.GAIAN,
         (("TRAINED SCOUT", (272, 653, 502, 675)), ("INFANTRY", (272, 675, 502, 696))) if design == TRAINED
         else (("SCOUT PATROL", (272, 653, 502, 675)),)),
        ("defender", "Hive Scout Patrol", (512, 578, 762, 748), (550, 586, 622, 653), battle.BLUE,
         (("HIVE SCOUT PATROL", (515, 653, 716, 675)),)),
    ):
        items.append(element(role, "panel", label, common.hud.frame(image, panel, common.hud.DARK_OUTLINE),
                             "painted-frame"))
        items.append(element(role + "-image", "image", label,
                             common.spatial.measure_bounds(image, portrait, lambda px: px not in battle.PANEL_INK),
                             "painted-pixels", role))
        for index, (wanted, scope) in enumerate(lines):
            label_record = common.research.glyph(image, ocr, f"{role}-name-{index}", scope, ink, role)
            if label_record["label"] != wanted:
                raise VisionError(f"Original High Morale expected {wanted}, read {label_record['label']}")
            items.append(label_record)
    gold = {battle.GOLD, (184, 192, 96)}
    for role, x in (("attacker", 386), ("defender", 633)):
        for index, caption in enumerate((None, "HAND WEAPONS: 1" if role == "attacker" else "NO ARMOR: 1")):
            y = 586 + 14 * index
            items.append(element(f"{role}-stat-{index}", "text", caption,
                                 bounds(image, (x, y, x + 125, y + 14), {battle.TEAL}), "glyph-pixels", role))
        items.append(common.research.glyph(image, ocr, f"{role}-morale", (x, 614, x + 125, 628), battle.TEAL, role))
        strength_top = 642 if role == "attacker" and design == PLAIN else 628
        for key, y in (("strength", strength_top), ("power", strength_top + 14)):
            scope = (x, y, x + 125, y + 14)
            shades = {color for _, color in image.crop(scope).getcolors() or ()} & gold
            if len(shades) != 1:
                raise VisionError(f"Original High Morale {key} does not have a verified paint color")
            amber, = shades
            value = text(image, scope, amber, ocr, compact=True)
            items.append(element(f"{role}-{key}", "text", f"{key.upper()}: {value}",
                                 bounds(image, scope, gold | {battle.TEAL}), "glyph-pixels", role, value=value))
    return result


def promotion(source, vision, name):
    image = source.convert("RGB")
    ocr = vision.vision
    ink = (92, 124, 188)
    regions = ((399, 260, 621, 281), (383, 288, 843, 311), (383, 311, 843, 332))
    caption, *body = [text(image, box, ink, ocr) for box in regions]
    wording = " ".join(body)
    if (caption != "SECURITY CHIEF" or f"OUR {name.upper()}" not in wording or "ACHIEVED" not in wording
            or "STATUS" not in wording or common.setup.contrasted(ocr, image, (490, 422, 532, 442), dark=True) != "OK"):
        raise VisionError(f"Original High Morale battle promotion differs: {wording}")
    items = [
        element("dialog", "dialog", caption, bounds(image, (168, 250, 856, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        element("illustration", "image", None, bounds(image, (175, 285, 381, 410), {(30, 53, 30)}),
                "painted-illustration-frame", "dialog"),
        element("ok", "button", "OK", bounds(image, (175, 417, 853, 451), common.spatial.CONTROL_FILL),
                "painted-control", "dialog"),
        element("ok-label", "text", "OK", bounds(image, (490, 422, 532, 442), {(0, 0, 0)}), "glyph-pixels", "ok"),
    ]
    for index, (label, box) in enumerate(zip((caption, *body), regions, strict=True)):
        items.append(element(f"line-{index}", "text", label, bounds(image, box, {ink}), "glyph-pixels", "dialog"))
    return {"locations": common.trance.layout(image, items)}


def final_map(source, vision):
    image = source.convert("RGB")
    color = common.hud.ORANGE_TEXT
    items = []
    for identity, text_box, paint_box, expected in (
        ("menu", (16, 526, 105, 551), (4, 524, 128, 552), "MENU"),
        ("turn-complete", (810, 573, 977, 594), (780, 569, 1019, 598), "TURN COMPLETE"),
    ):
        label = common.research.glyph(image, vision.vision, identity + "-label", text_box, color, identity)
        if label["label"] != expected:
            raise VisionError(f"Original High Morale map control differs: {label['label']}")
        items.extend((element(identity, "button", expected, bounds(image, paint_box, {color}), "painted-outline"), label))
    return {"locations": common.trance.layout(image, items)}


def observe(driver, vision, directory, fixture, phase, reader, turn, screen=None, expected=None):
    prior, diagnostic = None, None
    frame = directory / f"{phase}.png"
    deadline = time.monotonic() + 32
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = combat.native(driver, fixture)
            native_city, _ = picker.state(driver, screen)
            if (state["world"] != native_city["world"] or state["world"]["turn"] != turn
                    or expected is not None and state["world"] != expected):
                raise VisionError("Original High Morale all-player state has not settled")
            with vision.Image.open(frame) as source:
                paint = reader(source, native_city)
            value = {"phase": phase, **state, "city": native_city["human_base"], "queue": native_city["queue"],
                     "picker": native_city["picker"], **paint}
            if prior == value:
                return value
            prior = value
        except (ProtocolError, VisionError) as error:
            prior, diagnostic = None, error
        time.sleep(.25)
    raise VisionError(f"Original High Morale checkpoint {phase} did not settle: {diagnostic}")


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    design = config["production_prototype"]
    target = 0 if design == TRAINED else 1
    with ExitStack() as close:
        if design not in NAMES:
            raise ProtocolError("Original High Morale production design was not declared")
        observer = common.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = common.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = common.original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture)
        common.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = combat.native(driver, fixture)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        driver.click(295, 524)
        common.pointer.move(driver, [20, 20])
        common.original.stable(driver, vision, directory / "done.png", 20, 1)
        if (common.clean.full_world(driver) != opening["world"] or
                common.trance.design_state(driver, False)[0] != designs):
            raise ProtocolError("Original High Morale Workshop changed a world field or lost the committed recipe")
        trace = []

        def point(phase, reader, turn=1, screen=None, expected=None):
            result = observe(driver, vision, directory, fixture, phase, reader, turn, screen, expected)
            if result["editor"] != {"active": False, "used": False}:
                raise ProtocolError("Original High Morale live path opened the Scenario Editor")
            trace.append(result)
            return result

        common.keys.raw_key(driver, "Return")
        point("open-base", lambda image, native: city(image, vision, 1), expected=opening["world"])
        driver.click(187, 724)
        common.pointer.move(driver, [20, 20])
        available = point("open-production-picker", lambda image, native: production_cards(image, vision, native["picker"], 3),
                          screen="picker", expected=opening["world"])
        offers = available["picker"]["options"]
        if [(row["native_id"], row["label"]) for row in offers[:2]] != [(TRAINED, NAMES[TRAINED]), (PLAIN, NAMES[PLAIN])]:
            raise ProtocolError("Original High Morale city did not present both matched designs")
        driver.click(240 + 135 * target, 116)
        common.pointer.move(driver, [20, 20])
        point("highlight-production", lambda image, native: production_cards(image, vision, native["picker"], target),
              screen="picker", expected=opening["world"])
        driver.click(562, 516)
        common.pointer.move(driver, [20, 20])
        project = deepcopy(opening["world"])
        project["bases"][0]["project_id"] = design
        point("confirm-production", lambda image, native: city(image, vision, design), expected=project)
        common.keys.raw_key(driver, "Escape")
        common.original.timing.hold_units(driver)
        before = point("ready-for-build", lambda image, native: final_map(image, vision))
        if (before["city"]["raw_minerals"], before["city"]["project_id"], before["selection"],
                len(before["world"]["units"])) != (9, design, [0, -1], len(opening["world"]["units"])):
            raise ProtocolError("Original High Morale must use natural stock and the expected pre-turn unit roster")
        production.opening.next_turn(driver, vision, directory, "natural-build-turn", 2)
        birth = point("birth", lambda image, native: birth_hud(image, vision, design, True), 2)
        expected_unit = {"runtime_id": BORN, "owner": 1, "x": 19, "y": 67, "prototype_id": design,
                         "prototype_name": NAMES[design], "damage": 0, "order_code": 0,
                         "movement_spent": 0, "work": 0, "home_base_id": 0}
        if (birth["world"]["units"][BORN] != expected_unit or birth["selection"] != [1, BORN]
                or len(birth["world"]["units"]) != len(before["world"]["units"]) + 1
                or (birth["city"]["raw_minerals"], birth["city"]["project_id"]) != (1, design)):
            raise ProtocolError("Original High Morale unit birth or original mineral outcome differs")

        prefs = directory / "confirm-odds.png"
        common.empath.preferences(driver, vision, prefs)
        with vision.Image.open(prefs) as source:
            preferences = common.preference_layout(source, vision)
        if not any(row["role"] == "checkbox" and row["label"] == "CONFIRM ODDS BEFORE ATTACKING." and row["selected"]
                   for row in preferences["elements"]):
            raise ProtocolError("Original High Morale encounter confirmation control is absent")
        world = prepare_enemy(driver, birth["world"], fixture)
        common.original.seed_control(driver, fixture["seed_before_encounter"])

        def encounter(phase, reader, expected=None):
            checkpoint = point(phase, lambda image, native: reader(image), 2, expected=expected)
            if checkpoint["energy"] != birth["energy"] or checkpoint["queue"] != birth["queue"]:
                raise ProtocolError("Original High Morale engagement changed a treasury or the production queue")
            return checkpoint

        encounter("prepared", lambda image: birth_hud(image, vision, design, False), world)
        common.keys.raw_key(driver, config["attack_key"])
        encounter("spotted", lambda image: common.spotted(image, vision, "Scout Patrol"), world)

        def clear(image):
            try:
                common.spotted(image, vision, "Scout Patrol")
            except VisionError:
                return True
            raise VisionError("Original High Morale spotting footer has not cleared")

        vision.wait(driver, clear, directory / "spotting-cleared.png", 20)
        common.keys.raw_key(driver, config["attack_key"])
        expected = deepcopy(world)
        expected["units"][BORN]["movement_spent"] = 3
        quote = encounter("odds", lambda image: battle_layout(image, vision, design, 0), expected)
        common.keys.raw_key(driver, "Down")
        decision = encounter("proceed-selected", lambda image: battle_layout(image, vision, design, 1), expected)
        if quote["odds"] != decision["odds"]:
            raise ProtocolError("Original High Morale proceeds at a different quoted attack ratio")
        common.keys.raw_key(driver, "Return")
        encounter("promotion", lambda image: promotion(image, vision, NAMES[design]))
        driver.click(510, 432)
        common.pointer.move(driver, [20, 20])
        for stage in ("milestone", "gallery"):
            encounter(stage, lambda image: {"locations": common.trance.milestone_layout(image.convert("RGB"), vision, stage)})
            driver.click(925, 759)
            common.pointer.move(driver, [20, 20])
        final = encounter("resolved", lambda image: final_map(image, vision))
        world_after = deepcopy(expected)
        world_after["units"].pop(DEFENDER)
        for row in world_after["units"]:
            if row["runtime_id"] == BORN:
                row["damage"] = final["world"]["units"][BORN - 1]["damage"]
            if row["runtime_id"] > DEFENDER:
                row["runtime_id"] -= 1
        if final["world"] != world_after or final["battle_view"]["hud_mode"] or final["selection"] != [0, -1]:
            raise ProtocolError("Original High Morale encounter did not settle with one defeated Hive Scout")
        output = {"opening": opening, "workshop": workshop, "designs": designs, "odds_preferences": preferences, "trace": trace}
        (directory / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], adapter_sha256=fingerprint(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original High Morale request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original High Morale runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original High Morale inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop High Morale trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
