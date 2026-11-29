#!/usr/bin/env python3
"""Trace original Carrier Deck aircraft recovery at a paired shallow-water tile."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import workshop_aaa_tracking_original as shared
from state_trace import workshop_comm_jammer_original as chooser
from ui import workshop_needlejet_refuel_original as refuel, workshop_production_original as production
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-carrier-deck.json"
DOCUMENT = DIRECTORY / "design-workshop-carrier-deck.md"
PLAIN, CARRIER, AIRCRAFT, SHIP, JET = 3, 127, 67, 7, 8
HOME, WATER = (19, 67), (20, 66)
CARRIER_DECK = 1 << 7
TECHS = ["DocFlex", "DocAir", "Metal"]


def fingerprint():
    digest = hashlib.sha256((chooser.fingerprint() + refuel.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT, Path(shared.amphib.cargo.__file__), Path(shared.amphib.cargo.menus.__file__),
                 Path(shared.amphib.cargo.menus.glyphs.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, fixture):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = shared.amphib.coast.coastal_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    original = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if original.count(marker) != 1 or fixture["gaian_added_technologies"] != TECHS:
        raise ProtocolError("Original Carrier Deck probe requires the declared Gaian technology source")
    changed = original.replace(marker, b"TECH, Ecology, TECH, DocFlex, TECH, DocAir, TECH, Metal, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(original).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def native(driver):
    state = shared.clean.native(driver)
    memory = shared.original.NativeMemory(driver)
    try:
        selection = [memory.image_word(field, signed=True) for field in (production.MAP_MODE, production.MAP_SELECTION)]
        actors = {}
        for unit in state["world"]["units"]:
            index = unit["runtime_id"]
            if unit["owner"] == 1 and index in (SHIP, JET):
                address = memory.address(shared.units.UNIT_TABLE + index * shared.units.UNIT_STRIDE
                                         + shared.amphib.cargo.BOARDING_WORD_OFFSET)
                actors[str(index)], = struct.unpack("<h", memory.read(address, 2))
    finally:
        memory.close()
    results = shared.tiles.tiles_at_checkpoint(driver, state["world"]["map"])
    tiles = [dict(zip(results["tile_columns"], row, strict=True))
             for row in results["tiles"] if tuple(row[1:3]) in (HOME, WATER)]
    return dict(state, selection=selection, boarding_words=actors, tiles=tiles)


def observe(driver, vision, directory, phase, turn, painter, expected=None):
    deadline = time.monotonic() + 32
    frame = directory / f"{phase}.png"
    previous, diagnostic = None, None
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver)
            if state["world"]["turn"] != turn or expected is not None and state["world"] != expected:
                raise VisionError("Original Carrier Deck all-player state has not settled")
            with vision.Image.open(frame) as source:
                result = painter(source.convert("RGB"), state)
            value = {"phase": phase, **state, **result}
            if value == previous:
                return value
            previous = value
        except (ProtocolError, VisionError) as error:
            previous, diagnostic = None, error
        time.sleep(.25)
    raise VisionError(f"Original Carrier Deck checkpoint {phase} did not settle: {diagnostic}")


def workshop_layout(driver, frame, image, vision):
    research = shared.research
    stock, nested = shared.stock, research.NESTED
    ocr = vision.vision
    render = stock.read_render(image, 1, ocr)
    window, controls = research.geometry.measure_open(driver, frame, vision)
    items = [element("workshop", "window", "Design Workshop", window["client_bounds"], "native-rect")]
    for identity, control in controls.items():
        left, top, right, bottom = control["painted_bounds"]
        if identity in research.geometry.geometry.BUTTONS:
            label = research.glyph(image, ocr, identity + "-label", (left + 3, top + 2, right - 3, bottom - 2),
                                   research.BLACK, identity)
            items.append(label)
            role, caption = "button", label["label"]
        else:
            role, caption = "option", identity.replace("-", " ").upper()
        items.append(element(identity, role, caption, control["painted_bounds"], "native-rect-and-paint", "workshop"))
    blue = stock.WORKSHOP_TEXT
    for identity, label, scope in (
        ("draft-name", render["preview_name"], (375, 202, 651, 224)),
        ("draft-cost", f"COST: {render['cost_minerals']}", (455, 225, 569, 244)),
        ("draft-stats", text(image, (420, 417, 597, 444), blue, ocr), (420, 417, 597, 444)),
        ("workshop-caption", "DESIGN WORKSHOP", (386, 582, 645, 608)),
        ("draft-status", render["status"], (297, 647, 729, 674)),
    ):
        items.append(element(identity, "text", label, bounds(image, scope, {blue}), "glyph-pixels", "workshop"))
    for name, scope in (("roster-scroll-left", (9, 709, 27, 755)), ("roster-scroll-right", (746, 709, 762, 755))):
        items.append(element(name, "button", None, bounds(image, scope, {(53, 61, 115), (17, 50, 79)}),
                             "painted-control"))
    for cell in nested.roster_cells(image, image.load()):
        identity = f"roster-{cell['column']}"
        left, top, right, _ = cell["bounds"]
        scope = (left + 3, top + 1, right - 2, top + 14)
        label = text(image, scope, nested.ROSTER_GLYPH, ocr)
        stats = nested.measure_glyph(image, (left + 3, top + 34, right - 3, top + 49), nested.ROSTER_GLYPH)
        selected = image.getpixel((left + 25, top + 34)) in {(27, 33, 31), (14, 34, 67)}
        items.extend((element(identity, "option", label, cell["bounds"], "painted-frame", selected=selected,
                              occupied=stats is not None),
                      element(identity + "-label", "text", label, bounds(image, scope, {nested.ROSTER_GLYPH}),
                              "glyph-pixels", identity)))
        if stats is not None:
            items.append(element(identity + "-stats", "text", None, stats, "glyph-pixels", identity))
    for button in nested.preset_buttons(image, image.load(), ocr):
        identity = f"preset-{button['row']}-{button['column']}"
        items.extend((element(identity, "button", button["label"], button["bounds"], "painted-control"),
                      element(identity + "-label", "text", button["label"], button["glyph_bounds"],
                              "glyph-pixels", identity)))
    return items, render


def author(driver, vision, directory, controls):
    phases = ("open-workshop", "select-transport", "open-ability-picker", "focus-pressure-hull", "focus-carrier-deck",
              "choose-carrier-deck", "apply-carrier")
    base_roster = [(64, "Gun Foil", 0), (65, "Sea Formers", 0), (66, "Sea Colony Pod", 0), (67, "Gun Needlejet", 0)]
    drafts = ((68, 32), (3, 0), (3, 0), (3, 0), (3, 0), (3, CARRIER_DECK), (CARRIER, CARRIER_DECK))
    trace = []
    for phase, control, expected in zip(phases, controls, drafts, strict=True):
        if isinstance(control, str):
            shared.keys.raw_key(driver, control)
        else:
            driver.click(*control)
        shared.pointer.move(driver, [20, 20])
        frame = directory / f"{phase}.png"

        def read(source):
            image = source.convert("RGB")
            designs, draft = shared.trance.design_state(driver, True)
            recipe = (5, 0, 0, 1) if phase == "open-workshop" else (3, 19, 0, 1)
            roster = base_roster + [(CARRIER, "Carrier Transport", CARRIER_DECK)] if phase == "apply-carrier" else base_roster
            if ((draft["slot"], draft["ability_flags"]) != expected
                    or tuple(draft[key] for key in shared.trance.COMPONENTS) != recipe
                    or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != roster):
                raise VisionError("Original Carrier Deck draft or retained designs differ")
            focus = {"open-ability-picker": 0, "focus-pressure-hull": 1, "focus-carrier-deck": 2}
            if phase in focus:
                items = shared.eligibility.ability_picker(image, vision.vision)
                options = [row for row in items if row["role"] == "option"]
                if ([row["label"] for row in options] != ["NO SPECIAL ABILITY",
                        "DEEP PRESSURE HULL: OPERATES UNDERWATER", "CARRIER DECK: MOBILE AIRBASE",
                         "REPAIR BAY: REPAIRS GROUND UNITS ON BOARD"]
                        or [row["row"] for row in options if row["selected"]] != [focus[phase]]):
                    raise VisionError("Original Carrier Deck picker options or focus differ")
                render = None
            else:
                items, render = workshop_layout(driver, frame, image, vision)
            return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": shared.trance.layout(image, items)}
        diagnostic = None

        def read_frame(source):
            nonlocal diagnostic
            try:
                return read(source)
            except VisionError as error:
                diagnostic = error
                raise

        try:
            trace.append(vision.wait(driver, read_frame, frame, 25))
        except (ProtocolError, VisionError) as error:
            raise VisionError(f"Original Carrier Deck Workshop {phase} failed: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


def unit_chooser(source, vision, selected=None):
    image = source.convert("RGB")
    ocr = vision.vision
    skin = shared.SPECIAL
    title = shared.research.glyph(image, ocr, "create-title", (366, 237, 655, 258), skin.BLUE, "create-dialog")
    if title["label"] != "SELECT TYPE OF UNIT TO CREATE":
        raise VisionError("Original Carrier Deck unit creation selector is unavailable")
    items = [
        element("create-dialog", "dialog", title["label"], bounds(image, (155, 230, 869, 544), {skin.OUTLINE}),
                "painted-outline"), title,
        element("create-list", "list", "Unit types", bounds(image, (164, 264, 854, 501), {skin.OUTLINE}),
                "painted-frame", "create-dialog"),
    ]
    names, active_names = [], []
    for index in range(12):
        y = 269 + index * 19
        if image.getpixel((797, y + 7)) not in shared.spatial.CONTROL_FILL:
            break
        identity = f"create-option-{index}"
        paint = shared.research.glyph(image, ocr, identity + "-label", (176, y + 1, 451, y + 17), skin.BLACK, identity)
        label = paint["label"]
        active = image.getpixel((803, y + 7)) in shared.eligibility.aircraft.abilities.SELECTED_FILL
        names.append(label)
        if active:
            active_names.append(label)
        items.extend((element(identity, "option", label, bounds(image, (169, y, 832, y + 18), shared.spatial.CONTROL_FILL),
                              "painted-control", "create-list", selected=active), paint))
    if not names or selected is not None and active_names != [selected]:
        raise VisionError("Original Carrier Deck chooser selection has not settled")
    scroll = {(53, 61, 115), (17, 50, 79)}
    for name, caption, role, scope in (
        ("scroll-up", "Scroll up", "button", (831, 270, 851, 291)),
        ("scroll-thumb", "Scroll thumb", "scrollbar", (831, 293, 851, 472)),
        ("scroll-down", "Scroll down", "button", (831, 475, 851, 495)),
    ):
        items.append(element(name, role, caption, bounds(image, scope, scroll), "painted-control", "create-list"))
    for index, label in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL")):
        x = 170 + index * 137
        identity = "create-" + label.lower()
        ink = shared.research.glyph(image, ocr, identity + "-label", (x + 22, 513, x + 111, 530), skin.BLACK, identity)
        if ink["label"] != label:
            raise VisionError("Original Carrier Deck unit creator button content differs")
        items.extend((element(identity, "button", label, bounds(image, (x, 508, x + 135, 533), shared.spatial.CONTROL_FILL),
                              "painted-control", "create-dialog"), ink))
    return shared.trance.layout(image, items)


def place_actor(driver, vision, directory, prefix, before, prototype, slot):
    menu = shared.clean.open_create(driver, vision, directory, prefix)
    initial = None
    if slot == SHIP:
        initial = vision.wait(driver, lambda im: unit_chooser(im, vision),
                              directory / f"{prefix}-opening.png", 20)
    pages = []
    if prototype == PLAIN:
        name, control = "TRANSPORT FOIL", (300, 336)
        reader = lambda im: unit_chooser(im, vision, name)
    else:
        name = "CARRIER TRANSPORT" if prototype == CARRIER else "GUN NEEDLEJET"
        driver.click(839, 465)
        driver.click(839, 465)
        view = vision.wait(driver, lambda im: unit_chooser(im, vision), directory / f"{prefix}-scrolled.png", 20)
        pages.append(view)
        offers = [row for row in view["elements"] if row["role"] == "option"]
        if name not in [row["label"] for row in offers] and name == "GUN NEEDLEJET":
            if [row["label"] for row in offers] != ["CARRIER TRANSPORT"]:
                raise ProtocolError("Original Aircraft picker did not reach the verified bottom position")
            driver.click(839, 281)
            view = vision.wait(driver, lambda im: unit_chooser(im, vision), directory / f"{prefix}-scroll-up.png", 20)
            pages.append(view)
            offers = [row for row in view["elements"] if row["role"] == "option"]
        targets = [row for row in offers if row["label"] == name]
        if len(targets) != 1:
            raise ProtocolError(f"Original Carrier Deck picker does not offer {name}")
        left, top, right, bottom = targets[0]["bounds"]
        control = ((left + right) // 2, (top + bottom) // 2)
        reader = lambda im: unit_chooser(im, vision, name)
    driver.click(*control)
    shared.pointer.move(driver, [20, 20])
    focused = vision.wait(driver, reader, directory / f"{prefix}-focused.png", 20)
    driver.click(654, 520)
    shared.pointer.move(driver, [20, 20])
    shared.original.stable(driver, vision, directory / f"{prefix}-placed.png", 20, 1)
    world = shared.clean.full_world(driver)
    placed, = world["units"][len(before["units"]):]
    if ((placed["runtime_id"], placed["owner"], placed["prototype_id"], placed["home_base_id"],
         (placed["x"], placed["y"]), placed["movement_spent"]) != (slot, 1, prototype, 0, HOME, 0)
            or dict(world, units=world["units"][:-1]) != before):
        raise ProtocolError("Original Carrier Deck actor placement changed an additional world field")
    return {"menu": menu, "initial": initial, "pages": pages, "focused": focused, "unit": placed.copy()}, world


def surface(image, state, vision):
    color = shared.hud.ORANGE_TEXT
    paint = [
        element("map-unit-pane", "panel", "Unit pane", bounds(image, (2, 568, 137, 760), {shared.hud.GREEN_OUTLINE}),
                "painted-frame"),
        element("map-tile-pane", "panel", "Tile pane", bounds(image, (138, 568, 242, 701), {shared.hud.GREEN_OUTLINE}),
                "painted-frame"),
        element("turn-complete", "button", "TURN COMPLETE", bounds(image, (780, 569, 1019, 598), {color}),
                "painted-outline"),
        shared.research.glyph(image, vision.vision, "turn-label", (810, 573, 977, 594), color, "turn-complete"),
        shared.research.glyph(image, vision.vision, "mission-year", (784, 726, 901, 741), shared.battle.TEAL),
    ]
    return paint


def air_hud(image, state, vision, fuel):
    paint = surface(image, state, vision)
    green = shared.hud.GREEN_TEXT
    ocr = vision.vision
    for identity, scope in (
        ("unit-name", (8, 634, 136, 653)), ("unit-stats", (8, 653, 136, 668)),
        ("unit-morale", (8, 667, 112, 682)), ("home-base", (8, 681, 113, 696)),
        ("unit-moves", (8, 695, 118, 709)), ("fuel-caption", (8, 709, 41, 725)),
    ):
        paint.append(shared.research.glyph(image, ocr, identity, scope, green, "map-unit-pane"))
    if next(row for row in paint if row["id"] == "unit-name")["label"] != "GUN NEEDLEJET":
        raise VisionError("Original Carrier Deck did not paint the controlled aircraft")
    scope = (42, 709, 112, 725)
    palette = {(0, 255, 0), (255, 255, 0)}
    colors = {color for _, color in image.crop(scope).getcolors() or ()} & palette
    if len(colors) != 1:
        raise VisionError("Original Carrier Deck aircraft fuel number has no unique paint color")
    hue, = colors
    actual = text(image, scope, hue, ocr, compact=True)
    if actual != fuel:
        raise VisionError(f"Original Carrier Deck aircraft expected {fuel} fuel, read {actual}")
    paint.append(element("fuel", "text", actual, bounds(image, scope, {hue}), "glyph-pixels", "map-unit-pane",
                         rgb=list(hue)))
    coords = (180, 673, 241, 698)
    position = text(image, coords, green, ocr, compact=True)
    actor = state["world"]["units"][JET]
    if position != f"({actor['x']},{actor['y']})":
        raise VisionError("Original Carrier Deck aircraft tile pane differs from native location")
    paint.append(element("tile-coordinates", "text", position, bounds(image, coords, {green}), "glyph-pixels",
                         "map-tile-pane"))
    return paint


def ship_hud(image, state, vision, prototype, launched):
    items = surface(image, state, vision)
    green = shared.hud.GREEN_TEXT
    ocr = vision.vision
    for identity, scope, expected in (
        ("unit-name", (8, 634, 136, 653), "CARRIER TRANSPORT" if prototype == CARRIER else "TRANSPORT FOIL"),
        ("unit-stats", (8, 653, 136, 668), None),
        ("home-base", (8, 681, 113, 696), "GAIA'S LANDING"),
        ("unit-moves", (8, 695, 118, 709), "MOVES: 2" if launched else "MOVES: 3"),
    ):
        paint = shared.research.glyph(image, ocr, identity, scope, green, "map-unit-pane")
        if expected is not None and paint["label"] != expected:
            raise VisionError(f"Original Carrier Deck ship expected {expected}, read {paint['label']}")
        items.append(paint)
    cargo_box = (8, 709, 113, 724)
    cargo = text(image, cargo_box, green, ocr)
    if cargo != "CARGO: 0/2":
        raise VisionError(f"Original Carrier Deck transport cargo differs: {cargo}")
    items.append(element("cargo", "text", cargo, bounds(image, cargo_box, {green}), "glyph-pixels", "map-unit-pane"))
    box = (180, 673, 241, 698)
    where = text(image, box, green, ocr, compact=True)
    if where != ("(20,66)" if launched else "(19,67)"):
        raise VisionError("Original Carrier Deck did not paint the expected ship tile")
    items.append(element("tile-coordinates", "text", where, bounds(image, box, {green}), "glyph-pixels", "map-tile-pane"))
    return {"locations": shared.trance.layout(image, items)}


def unit_activation(image, state, vision, prototype, fuel):
    paint = air_hud(image, state, vision, fuel)
    ocr = vision.vision
    skin = shared.SPECIAL
    dialog = skin.dialog_outline(image, (190, 286, 834, 477))
    title = shared.research.glyph(image, ocr, "activate-title", (398, 304, 632, 333), skin.BLUE, "activate-dialog")
    if title["label"] != "SELECT UNIT TO ACTIVATE":
        raise VisionError("Original Carrier Deck unit activation window is absent")
    paint.extend((
        element("activate-dialog", "dialog", title["label"], dialog, "painted-outline"),
        title,
        element("activate-list", "list", "Units at sea", bounds(image, (205, 334, 817, 431), {skin.OUTLINE}),
                "painted-frame", "activate-dialog"),
    ))
    for index, expected in enumerate(("GREEN GUN NEEDLEJET", "GREEN CARRIER TRANSPORT" if prototype == CARRIER
                                                                   else "GREEN TRANSPORT FOIL")):
        y = 343 + index * 40
        identity = f"activate-{index}"
        label = shared.research.glyph(image, ocr, identity + "-name", (264, y + 7, 599, y + 32),
                                      (120, 164, 212), identity)
        frame = (208, y, 264, y + 40)
        active = sum(image.getpixel((x, y + 1)) == (116, 192, 160) for x in range(208, 264)) >= 45
        icon = shared.spatial.measure_bounds(image, (211, y + 1, 260, y + 38),
                                             lambda px: px not in {(0, 0, 0), (13, 18, 15), (116, 192, 160)})
        if label["label"] != expected or active != (index == 0):
            raise VisionError(f"Original Carrier Deck unit-preview row differs: {label['label']}")
        l, t, r, b = label["bounds"]
        paint.extend((element(identity, "option", label["label"],
                              [min(icon[0], l), min(icon[1], t), max(icon[2], r), max(icon[3], b)],
                              "visible-element-union", "activate-list", selected=active),
                      element(identity + "-icon", "image", label["label"], icon, "painted-pixels", identity),
                      label))
        if active:
            paint.append(element("activate-focus", "selection-highlight", label["label"],
                                 bounds(image, frame, {(116, 192, 160)}), "painted-highlight", identity))
    for record in skin.buttons(image, ocr, (
        ("ok", (208, 437, 511, 465), (332, 440, 382, 458)),
        ("cancel", (511, 437, 815, 465), (617, 440, 710, 458)),
    )):
        paint.append(dict(record, parent="activate-dialog") if record["role"] == "button" else record)
    return {"locations": shared.trance.layout(image, paint)}


def action_layout(image, state, vision, menu_reader):
    items = shared.amphib.cargo.observe_menu(image, menu_reader)
    command = [item for item in items if item["id"] == "command-board"]
    if len(command) != 1:
        raise VisionError("Original aircraft Action menu lacks Sentry/Board Transport")
    return {"locations": shared.trance.layout(image, air_hud(image, state, vision, "19/20") + items)}


def end_warning(image, state, vision, choice):
    skin = shared.SPECIAL
    title = shared.research.glyph(image, vision.vision, "end-title", (366, 257, 658, 283), skin.BLUE, "end-dialog")
    if title["label"] != "OPERATIONS DIRECTOR":
        raise VisionError("Original aircraft end-turn warning did not open")
    fields = [
        element("end-dialog", "dialog", title["label"], bounds(image, (237, 248, 788, 549), {(73, 108, 61)}),
                "painted-outline"), title,
    ]
    for index, scope in enumerate(((268, 289, 755, 311), (268, 310, 755, 331))):
        fields.append(shared.research.glyph(image, vision.vision, f"end-message-{index}", scope, skin.BLUE, "end-dialog"))
    if not fields[2]["label"].startswith("SOME OF OUR UNITS HAVE NOT YET MOVED THIS TURN"):
        raise VisionError("Original Operations Director end-turn question differs")
    for index, label in enumerate(("CANCEL.", "YES, END THE TURN.")):
        y = 340 + 22 * index
        identity = f"end-choice-{index}"
        ink = (272, y + 2, 439, y + 17)
        actual = shared.setup.contrasted(vision.vision, image, ink, dark=True)
        if actual != label or (image.getpixel((719, y + 7)) in
                shared.eligibility.aircraft.abilities.SELECTED_FILL) != (choice == index):
            raise VisionError("Original Operations Director end-turn choice differs")
        fields.extend((element(identity, "option", label, bounds(image, (268, y, 755, y + 21),
                      shared.spatial.CONTROL_FILL), "painted-control", "end-dialog", selected=choice == index),
                       element(identity + "-label", "text", label, bounds(image, ink, {skin.BLACK}),
                               "glyph-pixels", identity)))
    for record in skin.buttons(image, vision.vision, (("ok", (268, 391, 755, 416), (482, 392, 543, 413)),)):
        fields.append(dict(record, parent="end-dialog") if record["role"] == "button" else record)
    return {"locations": shared.trance.layout(image, surface(image, state, vision) + fields)}


def capture(args, case, directory):
    config = case["input"]
    fixture = config["fixture"]
    prototype = config["ship_prototype"]
    carrier = prototype == CARRIER
    with ExitStack() as close:
        observer = shared.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = shared.pods.ColonyVision()
        close.callback(vision.vision.close)
        menu_reader = shared.amphib.cargo.menus.glyphs.IngameMenuVision()
        close.callback(menu_reader.vision.close)
        driver = shared.original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture)
        shared.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver)
        coast = shared.amphib.coast.coast_state(driver, opening["world"])
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        driver.click(295, 524)
        shared.pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / "done.png", 20, 1)
        if shared.clean.full_world(driver) != opening["world"] or shared.trance.design_state(driver, False)[0] != designs:
            raise ProtocolError("Original Carrier Deck Workshop changed the map state or lost its design")
        shared.original.timing.hold_units(driver)
        world = deepcopy(opening["world"])
        world["units"][0]["order_code"] = 2
        shared.original.stable(driver, vision, directory / "held.png", 20, 1)
        if shared.clean.full_world(driver) != world:
            raise ProtocolError("Original Carrier Deck could not isolate the held opening Scout")
        shared.keys.raw_key(driver, "ctrl+k")
        warnings = [vision.wait(driver, lambda im: shared.editor_warning(im, vision, 0),
                                directory / "editor-warning.png", 20)]
        driver.click(229, 373)
        shared.pointer.move(driver, [20, 20])
        warnings.append(vision.wait(driver, lambda im: shared.editor_warning(im, vision, 1),
                                    directory / "editor-warning-yes.png", 20))
        driver.click(510, 402)
        ship, world = place_actor(driver, vision, directory, "place-ship", world, prototype, SHIP)
        jet, world = place_actor(driver, vision, directory, "place-jet", world, AIRCRAFT, JET)
        driver.click(24, 538)
        shared.keys.raw_key(driver, "ctrl+k")
        shared.pointer.move(driver, [20, 20])
        trace = []

        def hud(im, st):
            items = surface(im, st, vision)
            year = next(item["label"] for item in items if item["id"] == "mission-year")
            if str(2100 + st["world"]["turn"]) not in year:
                raise VisionError("Original Carrier Deck Mission Year has not settled")
            return {"locations": shared.trance.layout(im, items)}

        def aircraft(im, st, fuel):
            return {"locations": shared.trance.layout(im, air_hud(im, st, vision, fuel))}

        def point(phase, paint, *, turn=1, expected=None, selection=None, opening_energy=True):
            row = observe(driver, vision, directory, phase, turn, paint, expected)
            if (row["editor"] != {"active": False, "used": True}
                    or row["boarding_words"] != {str(SHIP): -1, str(JET): -1}
                    or opening_energy and row["energy"] != opening["energy"]
                    or selection is not None and row["selection"] != selection):
                raise ProtocolError(f"Original Carrier Deck guard differs at {phase}: {row['selection']}")
            trace.append(row)
            (directory / "flight-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
            return row

        point("both-at-home", hud, expected=world, selection=[0, JET])
        driver.click(*config["ship_selection"])
        shared.pointer.move(driver, [20, 20])
        point("select-ship", lambda im, st: ship_hud(im, st, vision, prototype, False),
              expected=world, selection=[1, SHIP])
        shared.keys.raw_key(driver, config["sea_move"])
        world["units"][SHIP].update(x=WATER[0], y=WATER[1], movement_spent=3)
        point("ship-at-sea", lambda im, st: ship_hud(im, st, vision, prototype, True),
              expected=world, selection=[1, SHIP])
        shared.keys.raw_key(driver, "h")
        world["units"][SHIP]["order_code"] = 2
        point("select-aircraft", lambda im, st: aircraft(im, st, "20/20"), expected=world, selection=[1, JET])
        shared.keys.raw_key(driver, config["sea_move"])
        world["units"][JET].update(x=WATER[0], y=WATER[1], movement_spent=3)
        point("aircraft-over-ship", lambda im, st: aircraft(im, st, "19/20"), expected=world, selection=[1, JET])
        driver.click(60, 539)
        driver.click(27, 427)
        action = point("action-menu", lambda im, st: action_layout(im, st, vision, menu_reader), expected=world, selection=[1, JET])
        board, = [item for item in action["locations"]["elements"] if item["id"] == "command-board"]
        left, top, right, bottom = board["bounds"]
        driver.click((left + right) // 2, (top + bottom) // 2)
        shared.pointer.move(driver, [20, 20])
        world["units"][JET]["order_code"] = int(carrier)
        point("sentry-attempt", hud, expected=world, selection=[0, -1] if carrier else [1, JET])
        driver.click(890, 584)
        shared.pointer.move(driver, [20, 20])
        if not carrier:
            point("end-warning", lambda im, st: end_warning(im, st, vision, 0), expected=world, selection=[1, JET])
            driver.click(351, 372)
            shared.pointer.move(driver, [20, 20])
            point("end-confirm-selected", lambda im, st: end_warning(im, st, vision, 1),
                  expected=world, selection=[1, JET])
            driver.click(510, 402)
            shared.pointer.move(driver, [20, 20])
        settled_turn = 2 if carrier else 1
        advanced = point("end-turn-resolved", hud if carrier else lambda im, st: aircraft(im, st, "10/20"),
                         turn=settled_turn, selection=[0, -1] if carrier else [1, JET], opening_energy=False)
        after = advanced["world"]["units"]
        if (after[SHIP]["prototype_id"] != prototype or after[JET]["prototype_id"] != AIRCRAFT
                or any((row["x"], row["y"], row["owner"], row["home_base_id"], row["movement_spent"], row["damage"])
                       != (*WATER, 1, 0, 0, 0) for row in (after[SHIP], after[JET]))
                or after[JET]["work"] != int(not carrier)):
            raise ProtocolError("Original Carrier Deck next-turn actors or fuel-related work differ")
        driver.click(*config["water_preview"])
        shared.pointer.move(driver, [20, 20])
        fuel = "20/20" if carrier else "10/20"
        point("aircraft-preview", lambda im, st: unit_activation(im, st, vision, prototype, fuel),
              turn=settled_turn, expected=advanced["world"], opening_energy=False)
        result = {"opening": opening, "coast": coast, "workshop": workshop, "designs": designs,
                  "editor_warnings": warnings, "placement": {"ship": ship, "aircraft": jet}, "trace": trace}
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], adapter_sha256=fingerprint(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        receipt = {"case": case, "reference": metadata, "output": result}
        (directory / "completed-case.json").write_text(json.dumps(receipt, indent=2) + "\n")
        return metadata, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original Carrier Deck reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Carrier Deck runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Carrier Deck inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Carrier Deck trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
