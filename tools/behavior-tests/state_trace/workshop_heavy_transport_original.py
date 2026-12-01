#!/usr/bin/env python3
"""Observe stock Heavy Transport eligibility and a matched original boarding boundary."""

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
from state_trace import workshop_deep_pressure_hull_original as coastal
from state_trace import workshop_marine_detachment_original as shared
from state_trace import workshop_repair_bay_original as repair
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


ORIGINAL, MEASURED, CARGO = repair.ORIGINAL, repair.MEASURED, repair.AMPHIB.cargo
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-heavy-transport.json"
DOCUMENT = DIRECTORY / "design-workshop-heavy-transport.md"
ALPHAX = "bb01e3ac23793da0a46713f4851d65e63b599c24aef8300ffe45e7e57b332c42"
HOME, WATER = (19, 67), (20, 66)
STOCK, AUTHORED, SHIP = 3, 127, 7
PASSENGERS = (8, 9, 10)
NAME, ABILITY = "Heavy Transport", 1 << 19
HEAVY_OPTION = "HEAVY TRANSPORT: +50% TRANSPORT CAPACITY"


def fingerprint():
    digest = hashlib.sha256(repair.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, fixture):
    sources = coastal.source_fixture(game, fixture["gaian_added_technologies"])
    path, = (item for item in game.iterdir() if item.name.lower() == "alphax.txt")
    raw = path.read_bytes()
    field = b"Heavy Transport,        1, Disable,  Heavy,"
    prerequisite = fixture["heavy_transport_prerequisite"]
    if hashlib.sha256(raw).hexdigest() != ALPHAX or raw.count(field) != 1 or prerequisite not in {"Disable", "Metal"}:
        raise ProtocolError("Original Heavy Transport probe requires the declared pinned rules")
    replacement = raw.replace(field, b"Heavy Transport,        1, Metal,    Heavy,")
    selected = raw
    if prerequisite == "Metal":
        selected = replacement
        patch = path.with_name(".heavy-transport-fixture")
        patch.write_bytes(selected)
        patch.replace(path)
    if path.read_bytes() != selected:
        raise ProtocolError("Original Heavy Transport private rules failed exact readback")
    metadata = dict(sources, rules_original_sha256=ALPHAX, rules_enabled_sha256=hashlib.sha256(replacement).hexdigest())
    profile = {"prerequisite": prerequisite, "rules_sha256": hashlib.sha256(selected).hexdigest()}
    return metadata, profile


def author(driver, vision, directory, controls, enabled):
    steps = [
        ("open-workshop", 67, 17, 0, None, None), ("select-stock", STOCK, 19, 0, None, 24),
        ("open-picker", STOCK, 19, 0, 0, None),
    ]
    if enabled:
        steps.extend((
            ("focus-deep-hull", STOCK, 19, 0, 1, None), ("focus-carrier-deck", STOCK, 19, 0, 2, None),
            ("focus-heavy-transport", STOCK, 19, 0, 3, None),
            ("choose-heavy-transport", STOCK, 19, ABILITY, None, 32),
            ("apply-heavy-transport", AUTHORED, 19, ABILITY, None, 32),
        ))
    else:
        steps.extend((("cancel-picker", STOCK, 19, 0, None, 24), ("reopen-picker", STOCK, 19, 0, 0, None),
                      ("cancel-reopened-picker", STOCK, 19, 0, None, 24)))
    options = list(coastal.SEA_OPTIONS)
    if enabled:
        options.insert(3, HEAVY_OPTION)
    trace = []
    for (phase, slot, weapon, flags, focus, cost), control in zip(steps, controls, strict=True):
        shared.send(driver, control)
        frame = directory / f"{phase}.png"
        diagnostic = None

        def read(source):
            nonlocal diagnostic
            try:
                image = source.convert("RGB")
                designs, draft = ORIGINAL.trance.design_state(driver, True)
                roster = list(coastal.STARTING_ROSTER)
                if phase == "apply-heavy-transport":
                    roster.append((AUTHORED, NAME, ABILITY))
                if ((draft["slot"], draft["ability_flags"]) != (slot, flags)
                        or tuple(draft[key] for key in ORIGINAL.trance.COMPONENTS) != (3, weapon, 0, 1)
                        or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != roster):
                    raise VisionError("Original Heavy Transport draft or roster differs")
                if focus is not None:
                    paint = ORIGINAL.eligibility.ability_picker(image, vision.vision)
                    choices = [row for row in paint if row["role"] == "option"]
                    if ([row["label"] for row in choices] != options
                            or [row["row"] for row in choices if row["selected"]] != [focus]):
                        raise VisionError("Original Heavy Transport picker contents or focus differ")
                    render = None
                else:
                    paint, render = MEASURED.workshop_layout(driver, frame, image, vision)
                    if cost is not None and render["cost_minerals"] != cost:
                        raise VisionError("Original Heavy Transport Workshop quote differs")
                return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                        "locations": ORIGINAL.trance.layout(image, paint)}
            except (ProtocolError, VisionError) as error:
                diagnostic = error
                raise

        try:
            trace.append(vision.wait(driver, read, frame, 25))
        except (ProtocolError, VisionError) as error:
            raise VisionError(f"Original Heavy Transport Workshop {phase} did not settle: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


def native(driver):
    state = ORIGINAL.clean.native(driver)
    world = state["world"]
    camera, selection, city = ORIGINAL.amphib.radar.camera_and_selection(driver, world)
    links = {}
    memory = ORIGINAL.original.NativeMemory(driver)
    try:
        for actor in world["units"]:
            slot = actor["runtime_id"]
            if actor["owner"] == 1:
                address = ORIGINAL.units.UNIT_TABLE + slot * ORIGINAL.units.UNIT_STRIDE + CARGO.BOARDING_WORD_OFFSET
                links[str(slot)], = struct.unpack("<h", memory.read(memory.address(address), 2))
    finally:
        memory.close()
    terrain = ORIGINAL.tiles.tiles_at_checkpoint(driver, world["map"])
    tiles = [dict(zip(terrain["tile_columns"], row, strict=True))
             for row in terrain["tiles"] if tuple(row[1:3]) in (HOME, WATER)]
    return dict(state, selection=selection, camera=camera, city_name=city, boarding_words=links, tiles=tiles)


def observe(driver, vision, directory, phase, guard, painter):
    frame = directory / f"{phase}.png"
    prior, diagnostic = None, None
    deadline = time.monotonic() + 28
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            current = native(driver)
            if not guard(current):
                raise VisionError("Original Heavy Transport world or selection was different")
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
                layout = painter(image, current)
            sampled = {"phase": phase, **current, "locations": layout}
            if sampled == prior:
                return sampled
            prior = sampled
        except (ProtocolError, VisionError) as error:
            prior, diagnostic = None, error
        time.sleep(.25)
    raise VisionError(f"Original Heavy Transport {phase} did not settle: {diagnostic}")


def map_layout(image, state, vision, prototype, capacity):
    items = MEASURED.surface(image, state, vision)
    green, orange = ORIGINAL.hud.GREEN_TEXT, ORIGINAL.hud.ORANGE_TEXT
    actor = state["world"]["units"][state["selection"][1]]
    location = (actor["x"], actor["y"])
    coords_box = (180, 673, 241, 698)
    coords = text(image, coords_box, green, vision.vision, compact=True)
    terrain_by_coords = {"(19,67)": "FLAT & ARID", "(20,66)": "DEPTH: 468M"}
    if coords not in terrain_by_coords or location == HOME and coords != "(19,67)":
        raise VisionError("Original Heavy Transport tile pane did not show the dock or its adjoining shallows")
    items.extend((
        element("open-map-menu", "button", "MENU", ORIGINAL.hud.button_face(
            image, (0, 521, 130, 555), (20, 539), ORIGINAL.hud.HUD_BUTTON), "painted-control"),
        shared.label(image, vision, "open-map-menu-label", (20, 529, 108, 549), orange, "open-map-menu", "MENU"),
        element("tile-coordinates", "text", coords, bounds(image, coords_box, {green}), "glyph-pixels", "map-tile-pane"),
        shared.label(image, vision, "tile-terrain", (138, 634, 243, 653), green, "map-tile-pane",
                     terrain_by_coords[coords]),
    ))
    is_ship = actor["runtime_id"] == SHIP
    moves_box = (8, 696, 135, 710)
    moves = text(image, moves_box, green, vision.vision)
    allowed_moves = ({"MOVES: 2", "MOVES: 3"} if location == WATER else {"MOVES: 3"}) if is_ship else {"MOVES: 1"}
    if moves not in allowed_moves:
        raise VisionError("Original Heavy Transport selected unit movement label differs")
    expected_stats = "(0-1-3, HEAVY)" if prototype == AUTHORED else "(0-1-3)"
    for key, scope, label in (
        ("unit-name", (8, 634, 136, 653), actor["prototype_name"].upper()),
        ("unit-stats", (8, 653, 136, 668), expected_stats if is_ship else "(1-1-1)"),
        ("unit-morale", (8, 668, 131, 683), "GREEN"),
        ("home-base", (8, 682, 135, 697), "GAIA'S LANDING"),
        ("unit-moves", moves_box, moves),
    ):
        items.append(shared.label(image, vision, key, scope, green, "map-unit-pane", label))
    if is_ship:
        count = sum(link == SHIP for link in state["boarding_words"].values())
        items.append(shared.label(image, vision, "cargo-capacity", (8, 709, 135, 724), green, "map-unit-pane",
                                  f"CARGO: {count}/{capacity}"))
    order_box = (8, 724, 135, 739) if is_ship else (8, 709, 135, 724)
    items.append(ORIGINAL.research.glyph(image, vision.vision, "unit-order", order_box, green, "map-unit-pane"))
    edge = CARGO.STACK_EDGE
    focus = [x for x in range(143, 739, 66) if all(image.getpixel((i, 707)) == edge for i in range(x, x + 65))]
    if len(focus) != 1:
        raise VisionError("Original Heavy Transport did not show one selected tile card")
    left, = focus
    items.append(element("selected-dock-card", "option", actor["prototype_name"],
                         bounds(image, (left, 706, left + 65, 756), {edge}), "painted-outline", selected=True))
    return items


def action_elements(image, reader, submenu):
    visible = CARGO.menus.observe(image, reader)
    child = visible["child"]
    if (not visible["headers"] or (child is not None) != submenu
            or child is not None and child["parent_index"] != 4):
        raise VisionError("Original Heavy Transport menu state differs")
    items = [element("map-menu", "menu", "Main menu", visible["menu_bounds"], "painted-menu")]
    for row in visible["headers"]:
        identity = f"map-menu-header-{row['index']}"
        items.extend((element(identity, "option", row["label"], row["bounds"], "painted-control", "map-menu",
                              selected=row["active"]),
                      element(identity + "-label", "text", row["label"], row["glyph_bounds"], "glyph-pixels", identity)))
    if child is None:
        return items
    items.append(element("action-menu", "menu", "Action", child["bounds"], "painted-menu", "map-menu-header-4"))
    for row in child["rows"]:
        label = row.get("label")
        identity = "board-action" if label == CARGO.contract.BOARD_LABEL else f"action-row-{row['index']}"
        items.append(element(identity, "option" if label else "separator", label, row["bounds"],
                             "painted-control", "action-menu", tone=row.get("tone")))
        if label:
            items.append(element(identity + "-label", "text", label, row["glyph_bounds"], "glyph-pixels", identity))
        if row["right_glyph_bounds"] is not None:
            shortcut = None
            if identity == "board-action":
                ink = next(color for color, tone in CARGO.menus.glyphs.IngameMenuVision.FONTS.items() if tone == row["tone"])
                shortcut = text(image, tuple(row["right_glyph_bounds"]), ink, reader.vision, compact=True)
                if shortcut != "L":
                    raise VisionError("Original Heavy Transport Sentry/Board shortcut differs")
            items.append(element(identity + "-shortcut", "text", shortcut, row["right_glyph_bounds"],
                                 "glyph-pixels", identity))
    return items


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    enabled = fixture["heavy_transport_prerequisite"] == "Metal"
    prototype = config["ship_prototype"]
    if prototype not in ((STOCK, AUTHORED) if enabled else (None,)) or tuple(fixture["dock_xy"]) != HOME:
        raise ProtocolError("Original Heavy Transport requires a declared rules profile and dock")
    with ExitStack() as close:
        observer = ORIGINAL.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = ORIGINAL.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = shared.combat.CaptureDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources, profile = source_fixture(driver.work / "game", fixture)
        ORIGINAL.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"], enabled)
        shared.send(driver, (295, 524))
        ORIGINAL.original.stable(driver, vision, directory / "workshop-done.png", 20, 1)
        after_workshop = native(driver)
        if (opening["world"] != after_workshop["world"]
                or ORIGINAL.trance.design_state(driver, False)[0] != designs):
            raise ProtocolError("Original Heavy Transport Workshop changed a world field or lost a design")
        output = {"rules": profile, "opening": opening, "workshop": workshop,
                  "designs": designs, "after_workshop": after_workshop}
        if enabled:
            reader = CARGO.menus.glyphs.IngameMenuVision()
            close.callback(reader.close)
            output.update(boarding(driver, vision, reader, directory, opening, prototype, config))
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], adapter_sha256=fingerprint(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        (directory / "completed-case.json").write_text(
            json.dumps({"case": case, "reference": metadata, "output": output}, indent=2) + "\n")
        return metadata, output


def setup_boarding(driver, vision, directory, opening, prototype):
    ORIGINAL.original.timing.hold_units(driver)
    held = deepcopy(opening["world"])
    held["units"][0]["order_code"] = 2
    ORIGINAL.original.stable(driver, vision, directory / "opening-scout-held.png", 20, 1)
    if ORIGINAL.clean.full_world(driver) != held:
        raise ProtocolError("Original Heavy Transport did not hold the opening Scout")
    shared.send(driver, "ctrl+k")
    warnings = [vision.wait(driver, lambda im: ORIGINAL.editor_warning(im, vision, 0),
                            directory / "editor-warning.png", 20)]
    shared.send(driver, (229, 373))
    warnings.append(vision.wait(driver, lambda im: ORIGINAL.editor_warning(im, vision, 1),
                                directory / "editor-warning-focused.png", 20))
    shared.send(driver, (510, 402))
    ORIGINAL.original.stable(driver, vision, directory / "editor-on.png", 20, 1)
    if ORIGINAL.clean.native(driver)["editor"] != {"active": True, "used": True}:
        raise ProtocolError("Original Heavy Transport Scenario Editor did not activate")
    ship_name = NAME.upper() if prototype == AUTHORED else "TRANSPORT FOIL"
    ship, world = repair.place_unit(driver, vision, directory, "ship", held, prototype, ship_name, SHIP)
    placement = {"ship": ship}
    for scout in PASSENGERS:
        result, world = repair.place_unit(driver, vision, directory, f"scout-{scout}", world, 2, "SCOUT PATROL", scout)
        placement[f"scout_{scout}"] = result
    shared.send(driver, (24, 538))
    shared.send(driver, "ctrl+k")
    ORIGINAL.original.stable(driver, vision, directory / "editor-off.png", 20, 1)
    return warnings, placement, deepcopy(world)


def boarding(driver, vision, reader, directory, opening, prototype, config):
    warnings, placement, world = setup_boarding(driver, vision, directory, opening, prototype)
    capacity = 3 if prototype == AUTHORED else 2
    trace, navigation = [], []

    def unchanged(state):
        return (state["editor"] == {"active": False, "used": True}
                and all(state[field] == opening[field] for field in ("energy", "native_minerals")))

    def point(phase, world_guard, selected=None, menu=None):
        def guard(state):
            mode, slot = state["selection"]
            return (unchanged(state) and mode == 1 and (selected is None or slot == selected)
                    and world_guard(state["world"]) and state["modal"] == int(menu == "action"))

        def painter(image, state):
            elements = map_layout(image, state, vision, prototype, capacity)
            if menu is not None:
                elements.extend(action_elements(image, reader, menu == "action"))
            elif CARGO.menus.observe(image, reader)["headers"]:
                raise VisionError("Original Heavy Transport main menu is still visible")
            return ORIGINAL.trance.layout(image, elements)

        result = observe(driver, vision, directory, phase, guard, painter)
        trace.append(result)
        return result

    def activate(slot, phase):
        visited = []
        for step in range(6):
            if step:
                shared.send(driver, config["selection_key"])
            current = native(driver)
            if current["world"] != world or current["modal"] or not unchanged(current):
                raise ProtocolError("Original Heavy Transport Tab unexpectedly changed gameplay")
            visited.append(current["selection"])
            if current["selection"] == [1, slot]:
                break
        else:
            raise ProtocolError(f"Original Heavy Transport could not activate dock actor {slot}")
        navigation.append({"phase": phase, "target": slot, "selections": visited})

    activate(SHIP, "empty-ship")
    point("empty-ship", lambda observed: observed == world, SHIP)
    for scout in PASSENGERS:
        activate(scout, f"select-scout-{scout}")
        point(f"select-scout-{scout}", lambda observed: observed == world, scout)
        previous = deepcopy(world)
        previous["units"][scout]["order_code"] = 1
        if scout == PASSENGERS[0]:
            driver.click(60, 539)
            driver.click(27, 427)
            menu = point("first-board-option", lambda observed: observed == world, scout, menu="action")
            command, = [row for row in menu["locations"]["elements"] if row["id"] == "board-action"]
            if command["tone"] != "light":
                raise ProtocolError("Original Heavy Transport Sentry/Board command is disabled")
            left, top, right, bottom = command["bounds"]
            shared.send(driver, ((left + right) // 2, (top + bottom) // 2))
            point("first-board-root-menu", lambda observed: observed == previous, menu="root")
            shared.send(driver, (60, 539))
        else:
            shared.send(driver, config["board_shortcut"])
        result = point(f"after-board-{scout}", lambda observed: observed == previous)
        world = result["world"]

    activate(SHIP, "ship-before-departure")
    onboard = point("ship-before-departure", lambda observed: observed == world, SHIP)
    expected = deepcopy(world)
    expected["units"][SHIP].update(x=WATER[0], y=WATER[1], movement_spent=3)
    for scout in PASSENGERS:
        if onboard["boarding_words"][str(scout)] == SHIP:
            expected["units"][scout].update(x=WATER[0], y=WATER[1])
    shared.send(driver, config["departure"])
    time.sleep(1.5)
    final = point("ship-shallow-water", lambda observed: observed == expected, SHIP)
    if final["boarding_words"] != onboard["boarding_words"]:
        raise ProtocolError("Original Heavy Transport departure changed a recorded boarding attachment")
    return {"editor_warnings": warnings, "placements": placement, "navigation": navigation, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original Heavy Transport reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Heavy Transport runtime metadata differs between cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Heavy Transport inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Heavy Transport trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
