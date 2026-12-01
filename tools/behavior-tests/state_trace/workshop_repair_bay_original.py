#!/usr/bin/env python3
"""Observe original transport authoring, boarding, and Repair Bay at sea."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_opening_original as turns
from state_trace import workshop_deep_pressure_hull_original as coast
from state_trace import workshop_marine_detachment_original as shared
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


ORIGINAL, MEASURED = shared.SHARED, shared.MEASURED
AMPHIB = ORIGINAL.amphib
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-repair-bay.json"
DOCUMENT = DIRECTORY / "design-workshop-repair-bay.md"
HOME = (19, 67)
SEA = ((20, 66), (22, 66), (24, 66))
ROUTE = (HOME, *SEA)
TERRAIN = {HOME: "FLAT & ARID", SEA[0]: "DEPTH: 468M", SEA[1]: "DEPTH: 492M", SEA[2]: "DEPTH: 466M"}
UNIT_STATS = {"SCOUT PATROL": "(1-1-1)", "TRANSPORT FOIL": "(0-1-3)", "REPAIR TRANSPORT": "(0-1-3, REPAIR)"}
SHIP, PASSENGER = 7, 8
STOCK, REPAIR = 3, 127
NAME = "Repair Transport"
ABILITY = 1 << 21


def fingerprint():
    digest = hashlib.sha256((coast.fingerprint() + turns.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def author(driver, vision, directory, controls):
    stages = (
        ("open-workshop", 67, 17, 0, None), ("select-stock", STOCK, 19, 0, None),
        ("open-picker", STOCK, 19, 0, 0), ("focus-hull", STOCK, 19, 0, 1),
        ("focus-carrier", STOCK, 19, 0, 2), ("focus-repair", STOCK, 19, 0, 3),
        ("choose-repair", STOCK, 19, ABILITY, None), ("apply-repair", REPAIR, 19, ABILITY, None),
    )
    trace = []
    for (phase, slot, weapon, flags, focus), control in zip(stages, controls, strict=True):
        shared.send(driver, control)
        frame = directory / f"{phase}.png"
        diagnostic = None

        def read(source):
            nonlocal diagnostic
            try:
                image = source.convert("RGB")
                designs, draft = ORIGINAL.trance.design_state(driver, True)
                roster = coast.STARTING_ROSTER + [(REPAIR, NAME, ABILITY)] if phase == "apply-repair" else coast.STARTING_ROSTER
                if ((draft["slot"], draft["ability_flags"]) != (slot, flags)
                        or tuple(draft[key] for key in ORIGINAL.trance.COMPONENTS) != (3, weapon, 0, 1)
                        or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != roster):
                    raise VisionError("Original Repair Bay draft or committed roster differs")
                if focus is None:
                    elements, render = MEASURED.workshop_layout(driver, frame, image, vision)
                else:
                    elements = ORIGINAL.eligibility.ability_picker(image, vision.vision)
                    choices = [row for row in elements if row["role"] == "option"]
                    if ([row["label"] for row in choices] != coast.SEA_OPTIONS
                            or [row["row"] for row in choices if row["selected"]] != [focus]):
                        raise VisionError("Original Repair Bay ability picker or focus differs")
                    render = None
                return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                        "locations": ORIGINAL.trance.layout(image, elements)}
            except VisionError as failure:
                diagnostic = failure
                raise

        try:
            trace.append(vision.wait(driver, read, frame, 25))
        except (ProtocolError, VisionError) as error:
            raise VisionError(f"Original Repair Bay Workshop {phase} did not settle: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


def unit_chooser(source, vision, selected=None):
    image = source.convert("RGB")
    skin = ORIGINAL.SPECIAL
    title = shared.label(image, vision, "create-title", (366, 237, 655, 258), skin.BLUE,
                         "create-dialog", "SELECT TYPE OF UNIT TO CREATE")
    items = [
        element("create-dialog", "dialog", title["label"], bounds(image, (155, 230, 869, 544), {skin.OUTLINE}),
                "painted-outline"), title,
        element("create-list", "list", "Unit types", bounds(image, (164, 264, 854, 501), {skin.OUTLINE}),
                "painted-frame", "create-dialog"),
    ]
    offers, focus = [], []
    for index in range(12):
        y = 269 + index * 19
        if image.getpixel((797, y + 7)) not in ORIGINAL.spatial.CONTROL_FILL:
            break
        identity = f"create-option-{index}"
        glyph = shared.label(image, vision, identity + "-label", (176, y + 1, 451, y + 17), skin.BLACK, identity)
        name = glyph["label"]
        active = image.getpixel((803, y + 7)) in ORIGINAL.eligibility.aircraft.abilities.SELECTED_FILL
        offers.append(name)
        if active:
            focus.append(name)
        items.extend((element(identity, "option", name, bounds(image, (169, y, 832, y + 18),
                              ORIGINAL.spatial.CONTROL_FILL), "painted-control", "create-list", selected=active), glyph))
    if not offers or (selected is not None and focus != [selected]):
        raise VisionError("Original Repair Bay placement offers or selection have not settled")
    scroll = {(53, 61, 115), (17, 50, 79)}
    for identity, caption, role, scope in (
        ("scroll-up", "Scroll up", "button", (831, 270, 851, 291)),
        ("scroll-thumb", "Scroll thumb", "scrollbar", (831, 293, 851, 472)),
        ("scroll-down", "Scroll down", "button", (831, 475, 851, 495)),
    ):
        items.append(element(identity, role, caption, bounds(image, scope, scroll), "painted-control", "create-list"))
    for index, caption in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL")):
        x = 170 + index * 137
        identity = "create-" + caption.lower()
        glyph = shared.label(image, vision, identity + "-label", (x + 22, 513, x + 111, 530),
                             skin.BLACK, identity, caption)
        items.extend((element(identity, "button", caption, bounds(image, (x, 508, x + 135, 533),
                                                                        ORIGINAL.spatial.CONTROL_FILL),
                              "painted-control", "create-dialog"), glyph))
    return ORIGINAL.trance.layout(image, items)


def place_unit(driver, vision, directory, phase, before, prototype, name, index):
    menu = ORIGINAL.clean.open_create(driver, vision, directory, phase)
    pages = []
    options = []
    for ordinal in range(3):
        if ordinal:
            shared.send(driver, (839, 299 if prototype == 2 else 465))
        page = vision.wait(driver, lambda img: unit_chooser(img, vision),
                           directory / f"{phase}-picker-{ordinal}.png", 20)
        pages.append(page)
        options = [row for row in page["elements"] if row["role"] == "option" and row["label"] == name]
        if options:
            break
    if len(options) != 1:
        raise ProtocolError(f"Original Repair Bay placement picker did not offer {name}")
    choice, = options
    left, top, right, bottom = choice["bounds"]
    shared.send(driver, ((left + right) // 2, (top + bottom) // 2))
    focused = vision.wait(driver, lambda img: unit_chooser(img, vision, name),
                          directory / f"{phase}-focused.png", 20)
    shared.send(driver, (654, 520))
    ORIGINAL.original.stable(driver, vision, directory / f"{phase}-placed.png", 20, 1)
    world = ORIGINAL.clean.full_world(driver)
    placed, = world["units"][len(before["units"]):]
    if ((placed["runtime_id"], placed["owner"], placed["x"], placed["y"], placed["prototype_id"],
         placed["home_base_id"], placed["damage"], placed["movement_spent"]) != (index, 1, *HOME, prototype, 0, 0, 0)
            or dict(world, units=world["units"][:-1]) != before):
        raise ProtocolError("Original Repair Bay editor placement changed another world field")
    return {"menu": menu, "pages": pages, "focused": focused, "unit": placed}, world


def stage_damage(driver, initial, amount):
    passenger = initial["units"][PASSENGER]
    if ((passenger["owner"], passenger["prototype_id"], passenger["x"], passenger["y"], passenger["damage"])
            != (1, 2, *HOME, 0) or amount != 6):
        raise ProtocolError("Original Repair Bay damage fixture requires the new Scout at its home base")
    memory = ORIGINAL.original.NativeMemory(driver)
    try:
        offset = memory.address(ORIGINAL.units.UNIT_TABLE + PASSENGER * ORIGINAL.units.UNIT_STRIDE + 16)
        expected = bytes((amount,))
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            if (memory.read(offset, 1) != b"\x00" or os.pwrite(writable.fileno(), expected, offset) != 1
                    or memory.read(offset, 1) != expected):
                raise ProtocolError("Original Repair Bay Scout damage did not read back")
    finally:
        memory.close()
    world = deepcopy(initial)
    world["units"][PASSENGER]["damage"] = amount
    if ORIGINAL.clean.full_world(driver) != world:
        raise ProtocolError("Original Repair Bay damage fixture changed another world field")
    return world


def native(driver):
    result = ORIGINAL.clean.native(driver)
    world = result["world"]
    camera, selection, city = ORIGINAL.amphib.radar.camera_and_selection(driver, world)
    memory = ORIGINAL.original.NativeMemory(driver)
    try:
        links = {}
        for unit in world["units"]:
            index = unit["runtime_id"]
            if index in (SHIP, PASSENGER) and unit["owner"] == 1:
                address = ORIGINAL.units.UNIT_TABLE + index * ORIGINAL.units.UNIT_STRIDE + AMPHIB.cargo.BOARDING_WORD_OFFSET
                links[str(index)], = struct.unpack("<h", memory.read(memory.address(address), 2))
    finally:
        memory.close()
    raw = ORIGINAL.tiles.tiles_at_checkpoint(driver, world["map"])
    tiles = [dict(zip(raw["tile_columns"], values, strict=True)) for values in raw["tiles"] if tuple(values[1:3]) in ROUTE]
    return dict(result, selection=selection, camera=camera, city_name=city, boarding_words=links, tiles=tiles)


def observe(driver, vision, directory, phase, turn, painter, expected=None):
    frame = directory / f"{phase}.png"
    previous, diagnostic = None, None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            current = native(driver)
            if current["world"]["turn"] != turn or expected is not None and current["world"] != expected:
                raise VisionError("Original Repair Bay actor or Mission Year has not settled")
            with vision.Image.open(frame) as source:
                layout = painter(source.convert("RGB"), current)
            row = {"phase": phase, **current, "locations": layout}
            if row == previous:
                return row
            previous = row
        except (ProtocolError, VisionError) as error:
            previous, diagnostic = None, error
        time.sleep(.25)
    raise VisionError(f"Original Repair Bay checkpoint {phase} did not settle: {diagnostic}")


def map_layout(image, state, vision, viewed, selected=None, ship_name=None, remaining=None):
    if state["modal"] != 0:
        raise VisionError("Original Repair Bay map is still modal")
    items = MEASURED.surface(image, state, vision)
    if next(row["label"] for row in items if row["id"] == "mission-year") != f"MISSION YEAR {2100 + state['world']['turn']}":
        raise VisionError("Original Repair Bay displayed Mission Year differs")
    green = ORIGINAL.hud.GREEN_TEXT
    items.extend((
        shared.label(image, vision, "tile-coordinates", (180, 673, 241, 698), green, "map-tile-pane",
                     f"({viewed[0]},{viewed[1]})", compact=True),
        shared.label(image, vision, "tile-terrain", (138, 634, 243, 653), green, "map-tile-pane",
                     TERRAIN[viewed]),
    ))
    if selected is None:
        return ORIGINAL.trance.layout(image, items)
    unit_name = "SCOUT PATROL" if selected == PASSENGER else ship_name
    for identity, region, expected in (
        ("unit-name", (6, 632, 133, 652), unit_name),
        ("unit-stats", (8, 653, 131, 668), UNIT_STATS[unit_name]),
        ("unit-morale", (8, 669, 131, 683), "GREEN"),
        ("home-base", (8, 681, 132, 697), "GAIA'S LANDING"),
        ("movement", (8, 695, 132, 709), f"MOVES: {remaining}"),
        ("order", (8, 724, 132, 740), "NO ORDERS"),
    ):
        items.append(shared.label(image, vision, identity, region, green, "map-unit-pane", expected))
    if selected == PASSENGER:
        items.extend((
            shared.label(image, vision, "damage-caption", (8, 709, 73, 725), green, "map-unit-pane", "DAMAGED:"),
            shared.label(image, vision, "damage-percent", (74, 707, 115, 724), (255, 0, 0), "map-unit-pane",
                         "60%", compact=True),
        ))
    else:
        items.append(shared.label(image, vision, "cargo", (8, 709, 113, 725), green, "map-unit-pane", "CARGO: 1/2"))

    edge = AMPHIB.cargo.STACK_EDGE
    candidates = [x for x in (143, 209, 275) if all(image.getpixel((column, 707)) == edge for column in range(x, x + 65))]
    if len(candidates) != 1:
        raise VisionError("Original Repair Bay tile stack lacks its unique focused card")
    left, = candidates
    name = "Scout Patrol" if selected == PASSENGER else state["world"]["units"][SHIP]["prototype_name"]
    items.append(element("selected-stack-card", "option", name, bounds(image, (left, 706, left + 65, 756), {edge}),
                         "painted-outline", selected=True))
    return ORIGINAL.trance.layout(image, items)


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    prototype = config["ship_prototype"]
    if (prototype not in (STOCK, REPAIR) or tuple(tuple(xy) for xy in fixture["route"]) != ROUTE
            or fixture["passenger_damage"] != 6):
        raise ProtocolError("Original Repair Bay input requires the declared coastal route and damaged Scout")
    ship_name = "TRANSPORT FOIL" if prototype == STOCK else NAME.upper()
    with ExitStack() as close:
        observer = ORIGINAL.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = ORIGINAL.pods.ColonyVision()
        close.callback(vision.vision.close)
        menu = AMPHIB.cargo.menus.glyphs.IngameMenuVision()
        close.callback(menu.vision.close)
        driver = shared.combat.CaptureDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = coast.source_fixture(driver.work / "game", fixture["gaian_added_technologies"])
        ORIGINAL.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        shared.send(driver, (295, 524))
        ORIGINAL.original.stable(driver, vision, directory / "workshop-done.png", 20, 1)
        if (ORIGINAL.clean.full_world(driver) != opening["world"]
                or ORIGINAL.trance.design_state(driver, False)[0] != designs):
            raise ProtocolError("Original Repair Bay Workshop changed a world field or lost its committed design")

        ORIGINAL.original.timing.hold_units(driver)
        held = deepcopy(opening["world"])
        held["units"][0]["order_code"] = 2
        ORIGINAL.original.stable(driver, vision, directory / "held-opening-scout.png", 20, 1)
        if ORIGINAL.clean.full_world(driver) != held:
            raise ProtocolError("Original Repair Bay could not hold the opening Scout")
        shared.send(driver, "ctrl+k")
        warnings = [vision.wait(driver, lambda im: ORIGINAL.editor_warning(im, vision, 0),
                                directory / "editor-warning.png", 20)]
        shared.send(driver, (229, 373))
        warnings.append(vision.wait(driver, lambda im: ORIGINAL.editor_warning(im, vision, 1),
                                    directory / "editor-warning-focused.png", 20))
        shared.send(driver, (510, 402))
        ORIGINAL.original.stable(driver, vision, directory / "editor-on.png", 20, 1)
        if ORIGINAL.clean.native(driver)["editor"] != {"active": True, "used": True}:
            raise ProtocolError("Original Repair Bay editor did not activate")
        ship, world = place_unit(driver, vision, directory, "place-ship", held, prototype, ship_name, SHIP)
        passenger, world = place_unit(driver, vision, directory, "place-passenger", world, 2, "SCOUT PATROL", PASSENGER)
        shared.send(driver, (24, 538))
        shared.send(driver, "ctrl+k")
        ORIGINAL.original.stable(driver, vision, directory / "editor-off.png", 20, 1)
        world = stage_damage(driver, world, fixture["passenger_damage"])
        shared.send(driver, (241, 724))
        trace = []

        def point(phase, painter, expected=None, selection=(1, SHIP), links=(-1, SHIP), turn=1):
            row = observe(driver, vision, directory, phase, turn, painter, expected)
            if (row["editor"] != {"active": False, "used": True}
                    or row["selection"] != list(selection)
                    or row["boarding_words"] != dict(zip((str(SHIP), str(PASSENGER)), links, strict=True))
                    or turn == 1 and any(row[key] != opening[key] for key in ("energy", "native_minerals"))):
                raise ProtocolError(f"Original Repair Bay native cargo guards differ at {phase}")
            trace.append(row)
            return row

        point("damaged-passenger", lambda im, st: map_layout(im, st, vision, HOME, PASSENGER, remaining=1),
              world, selection=(1, PASSENGER), links=(-1, -1))
        driver.click(60, 539)
        driver.click(27, 427)

        def board_choices(image, state):
            items = AMPHIB.cargo.observe_menu(image, menu)
            action, = [row for row in items if row["id"] == "command-board"]
            if action["tone"] != "light":
                raise VisionError("Original Repair Bay Sentry/Board Transport is unavailable")
            return ORIGINAL.trance.layout(image, items)

        board = point("board-command", board_choices, world, selection=(1, PASSENGER), links=(-1, -1))
        command, = [row for row in board["locations"]["elements"] if row["id"] == "command-board"]
        left, top, right, bottom = command["bounds"]
        shared.send(driver, ((left + right) // 2, (top + bottom) // 2))
        world["units"][PASSENGER]["order_code"] = 1
        point("boarded", lambda im, st: map_layout(im, st, vision, HOME, SHIP, ship_name, 3), world)
        for step, (key, location) in enumerate(zip(config["sea_keys"], SEA, strict=True), 1):
            shared.send(driver, key)
            world["units"][SHIP].update(x=location[0], y=location[1], movement_spent=step * 3)
            world["units"][PASSENGER].update(x=location[0], y=location[1])
            if step < 3:
                point(f"water-{step}", lambda im, st: map_layout(im, st, vision, location, SHIP, ship_name, 3 - step), world)
            else:
                point("water-3", lambda im, st: map_layout(im, st, vision, SEA[1]), world, selection=(0, -1))

        turns.next_turn(driver, vision, directory, "ordinary-turn", 2)
        advanced = point("next-mission-year", lambda im, st: map_layout(im, st, vision, SEA[-1], SHIP, ship_name, 3),
                         turn=2)
        for index, injury in ((SHIP, 0), (PASSENGER, 5)):
            wanted = dict(world["units"][index], movement_spent=0, damage=injury)
            if advanced["world"]["units"][index] != wanted:
                raise ProtocolError(f"Original Repair Bay next-year actor {index} differs from its sampled state")

        output = {"opening": opening, "designs": designs, "workshop": workshop,
                  "editor_warnings": warnings, "placement": {"ship": ship, "passenger": passenger}, "trace": trace}
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], adapter_sha256=fingerprint(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        (directory / "completed-case.json").write_text(
            json.dumps({"case": case, "reference": metadata, "output": output}, indent=2) + "\n")
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original Repair Bay reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Repair Bay runtime metadata differs between cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Repair Bay inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Repair Bay trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
