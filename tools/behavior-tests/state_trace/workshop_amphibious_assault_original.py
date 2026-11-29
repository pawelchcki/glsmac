#!/usr/bin/env python3
"""Measure original Amphibious Pods refusal and committed attack from the same transport."""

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
from state_trace import ai_hive_psi_presentation_original as combat_paint, ai_production_original as units
from state_trace import ai_rival_attack_original as combat, ai_rival_pods_original as pods, original
from state_trace import workshop_clean_support_original as clean, workshop_deep_radar_original as radar
from state_trace import workshop_empath_psi_original as empath, workshop_trance_psi_original as trance
from state_trace import world_locations_original as tiles
from ui import ingame_menu_vision as menus, map_hud_locations_original as hud, spatial
from ui import multiplayer_setup_original as setup, unit_orders_original as keys
from ui import workshop_coastal_foil_original as coast, workshop_police_chassis_eligibility_original as eligibility
from ui import workshop_research_auto_design_original as research, workshop_tooltips_original as pointer
from ui import workshop_trace_original as stock, workshop_transport_cargo_original as cargo
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-amphibious-assault.json"
DOCUMENT = DIRECTORY / "design-workshop-amphibious-assault.md"
DESIGN, ABILITY, SHIP, PASSENGER, ENEMY = 68, 8, 7, 8, 1
BASE_DESIGNS = ["Gun Cruiser", "Destroyer Transport", "Sea Formers", "Sea Colony Pod"]
CARGO_ROWS = ["UNITY GUNSHIP", *[s.upper() for s in BASE_DESIGNS], "SCOUT INFANTRY"]
NAME = "Scout Infantry"
RECIPE = (0, 0, 0, 1)


def fingerprint():
    digest = hashlib.sha256((clean.fingerprint() + empath.fingerprint() + cargo.fingerprint()
                            + radar.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT, Path(menus.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, fixture):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = coast.coastal_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    data = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if data.count(marker) != 1 or fixture["gaian_added_technologies"] != ["DocFlex", "DocInit"]:
        raise ProtocolError("Original Amphibious probe requires the declared Gaian technology source")
    changed = data.replace(marker, b"TECH, Ecology, TECH, DocFlex, TECH, DocInit, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(data).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def author(driver, vision, directory, controls):
    trace = []
    steps = ("open-workshop", "open-ability-picker", "focus-amphibious", "choose-amphibious", "apply-design", "done")
    for step, control in zip(steps, controls, strict=True):
        if isinstance(control, str):
            keys.raw_key(driver, control)
        else:
            driver.click(*control)
        pointer.move(driver, [20, 20])
        if step == "done":
            continue
        frame = directory / f"{step}.png"

        def observe(source):
            image = source.convert("RGB")
            designs, draft = trance.design_state(driver, True)
            if step in ("open-ability-picker", "focus-amphibious"):
                items = eligibility.ability_picker(image, vision.vision)
                rows = [item for item in items if item["role"] == "option"]
                if ([row["label"] for row in rows] != ["NO SPECIAL ABILITY", "AMPHIBIOUS PODS: ATTACKS FROM SHIP"]
                        or [row["row"] for row in rows if row["selected"]] != [int(step == "focus-amphibious")]):
                    raise VisionError("Original Amphibious Pods rows or focus differ")
                render = None
            else:
                items, render = research.workshop_layout(driver, frame, image, vision)
                items = [row for row in items if row["id"] not in ("draft-cost", "draft-stats")]
                items.extend((
                    element("draft-cost", "text", f"COST: {render['cost_minerals']}",
                            bounds(image, (455, 225, 569, 243), {stock.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
                    element("draft-stats", "text", "1~-1-1 AMPHIBIOUS",
                            bounds(image, (414, 418, 613, 445), {stock.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
                ))
            names = [*BASE_DESIGNS, NAME] if step == "apply-design" else BASE_DESIGNS
            if ((draft["slot"], draft["ability_flags"]) != (DESIGN, ABILITY)
                    or tuple(draft[name] for name in trance.COMPONENTS) != RECIPE
                    or [(row["slot"], row["name"]) for row in designs] != list(enumerate(names, 64))):
                raise VisionError("Original Amphibious draft or design roster has not settled")
            return {"action": step, "draft": draft, "designs": designs, "render": render,
                    "locations": trance.layout(image, items)}
        trace.append(vision.wait(driver, observe, frame, 25))
    return trace, trace[-1]["designs"][-1]


def create_late(source, vision, picked):
    image = source.convert("RGB")
    ocr = vision.vision
    outline = bounds(image, (155, 230, 869, 544), {clean.city.SPECIAL.OUTLINE})
    title = research.glyph(image, ocr, "create-title", (366, 237, 655, 258), clean.city.SPECIAL.BLUE, "create-dialog")
    if title["label"] != "SELECT TYPE OF UNIT TO CREATE":
        raise VisionError("Original Amphibious editor picker is not visible")
    items = [element("create-dialog", "dialog", title["label"], outline, "painted-outline"), title]
    for index, expected in enumerate(CARGO_ROWS):
        y = 269 + index * 19
        name = f"create-option-{index}"
        scope = (177, y + 1, 451, y + 17)
        if expected == "SCOUT INFANTRY":
            read = research.glyph(image, ocr, name + "-label", scope, clean.city.BLACK, name)
            if read["label"] != expected:
                raise VisionError("Original Amphibious unit choice differs")
        else:
            read = element(name + "-label", "text", expected, bounds(image, scope, {clean.city.BLACK}),
                           "glyph-pixels", name)
        active = image.getpixel((803, y + 7)) in eligibility.aircraft.abilities.SELECTED_FILL
        if active != (picked and index == len(CARGO_ROWS) - 1):
            raise VisionError("Original Amphibious unit creation focus differs")
        items.extend((element(name, "option", expected, bounds(image, (169, y, 832, y + 18), spatial.CONTROL_FILL),
                              "painted-control", "create-dialog", selected=active), read))
    for index, expected in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL")):
        x = 170 + 137 * index
        name = "create-" + expected.lower()
        label = research.glyph(image, ocr, name + "-label", (x + 22, 513, x + 111, 530), clean.city.BLACK, name)
        if label["label"] != expected:
            raise VisionError("Original Amphibious creation footer changed")
        items.extend((element(name, "button", expected, bounds(image, (x, 508, x + 135, 533), spatial.CONTROL_FILL),
                              "painted-control", "create-dialog"), label))
    for name, search in (("scroll-up", (831, 270, 851, 290)), ("scroll-thumb", (831, 423, 851, 448)),
                         ("scroll-down", (831, 476, 851, 496))):
        items.append(element(name, "button", None, bounds(image, search, {(53, 61, 115), (17, 50, 79)}),
                             "painted-control", "create-dialog"))
    return trance.layout(image, items)


def editor_create(driver, vision, directory, phase, before, design, home):
    menu = clean.open_create(driver, vision, directory, phase)
    init = vision.wait(driver, lambda im: clean.create_layout(im, vision, False),
                       directory / f"{phase}-opening.png", 20)
    if design == DESIGN:
        driver.click(839, 465)
        driver.click(839, 465)
        vision.wait(driver, lambda im: create_late(im, vision, False), directory / f"{phase}-scrolled.png", 20)
        click = [300, 374]

        def focus(im):
            return create_late(im, vision, True)
    else:
        name, click = ("TRANSPORT FOIL", [300, 336]) if design == 3 else ("SCOUT PATROL", [300, 316])

        def focus(im):
            return clean.create_layout(im, vision, False, name)
    driver.click(*click)
    pointer.move(driver, [20, 20])
    selected = vision.wait(driver, focus, directory / f"{phase}-focused.png", 20)
    driver.click(654, 520)
    pointer.move(driver, [20, 20])
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        state = clean.native(driver)
        world = state["world"]
        if len(world["units"]) == len(before["units"]) + 1 and not state["modal"]:
            actor = world["units"][-1]
            if ((actor["owner"], actor["prototype_id"], actor["home_base_id"], actor["movement_spent"])
                    != (1, design, 0, 0) or [actor["x"], actor["y"]] != home
                    or dict(world, units=world["units"][:-1]) != before):
                raise ProtocolError("Original Amphibious actor placement changed another world field")
            return {"phase": phase, "menu": menu, "opening": init, "picker": selected, "actor": actor}, world
        time.sleep(.25)
    raise ProtocolError("Original editor did not append the declared Amphibious actor")


def prepare_defender(driver, world, fixture):
    expected = deepcopy(world)
    enemy = expected["units"][ENEMY]
    target = fixture["defender_tile"]
    if ((enemy["owner"], enemy["prototype_id"], enemy["x"], enemy["y"]) != (2, 2, 1, 3)
            or any([row["x"], row["y"]] == target for row in world["units"] + world["bases"])):
        raise ProtocolError("Original Amphibious target must be unoccupied dry land")
    memory = original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        table = memory.image_word(tiles.MAP_TILE_POINTER)

        def address(x, y):
            return table + tiles.MAP_RECORD_BYTES * (y * (world["map"]["width"] // 2) + x // 2)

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
                    raise ProtocolError("Original Amphibious fixture could not suspend the game")

                def write(offset, value):
                    if (os.pwrite(writable.fileno(), value, offset) != len(value)
                            or memory.read(offset, len(value)) != value):
                        raise ProtocolError("Original Amphibious declared field failed readback")

                start, end = address(enemy["x"], enemy["y"]), address(*target)
                data = memory.read(end, 12)
                items = struct.unpack_from("<I", data, 8)[0]
                actor = memory.address(units.UNIT_TABLE + ENEMY * units.UNIT_STRIDE)
                if (data[0] >> 5 != 3 or data[1] < 60 or not data[4] & 2 or items & 3
                        or memory.read(actor + 48, 4) != b"\xff" * 4
                        or not memory.word(start + 8) & tiles.VEHICLE_PRESENT):
                    raise ProtocolError("Original target must be visible arid land and the source actor unstacked")
                write(start + 8, struct.pack("<I", memory.word(start + 8) & ~tiles.VEHICLE_PRESENT))
                write(end + 8, struct.pack("<I", items | tiles.VEHICLE_PRESENT))
                write(end + 2, bytes([(data[2] & 0xf0) | 2]))
                write(actor, struct.pack("<hh", *target))
                relations = combat.relations(memory)
                for owner, peer in ((1, 2), (2, 1)):
                    relations[owner, peer] |= fixture["added_relationship_flags"]
                    write(combat.relation_address(memory, owner, peer), struct.pack("<I", relations[owner, peer]))
                if combat.relations(memory) != relations:
                    raise ProtocolError("Original Amphibious fixture changed an undeclared relationship")
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    enemy.update(x=target[0], y=target[1])
    actual = clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Amphibious stage changed an undeclared world field")
    return actual


def native(driver, fixture):
    result = clean.native(driver)
    world = result["world"]
    camera, selection, _ = radar.camera_and_selection(driver, world)
    memory = original.NativeMemory(driver)
    try:
        actors = {}
        for row in world["units"]:
            if row["prototype_id"] not in (2, 3, DESIGN) or row["owner"] not in (1, 2):
                continue
            slot = row["runtime_id"]
            raw = memory.read(memory.address(units.UNIT_TABLE + slot * units.UNIT_STRIDE), units.UNIT_STRIDE)
            actors[str(slot)] = {"boarding_word": struct.unpack_from("<h", raw, cargo.BOARDING_WORD_OFFSET)[0],
                                 "morale": raw[36]}
        relations = [combat.relations(memory)[1, 2], combat.relations(memory)[2, 1]]
    finally:
        memory.close()
    sites = {tuple(fixture[key]) for key in ("home", "water", "defender_tile")}
    census = tiles.tiles_at_checkpoint(driver, world["map"])["tiles"]
    record = [{"tile_xy": row[1:3], "contour": row[4], "region": row[5], "visible_mask": row[6],
               "occupant": row[8], "items": row[9]} for row in census if (row[1], row[2]) in sites]
    return dict(result, camera=camera, selection=selection, actor_fields=actors, relations=relations,
                encounter_tiles=record, battle_view=combat_paint.native_presentation(driver))


def hud_layout(source, vision, name, xy, cargo_count=None):
    image = source.convert("RGB")
    ocr = vision.vision
    items = []
    for identity, expected, region in (
        ("unit-name", name, (8, 634, 136, 655)),
        ("unit-home", "GAIA'S LANDING", (8, 680, 130, 697)),
        ("tile-coordinates", f"({xy[0]},{xy[1]})", (180, 673, 240, 698)),
    ):
        observed = text(image, region, hud.GREEN_TEXT, ocr, compact=identity == "tile-coordinates")
        if observed != expected:
            raise VisionError(f"Original Amphibious HUD expected {expected}, read {observed}")
        items.append(element(identity, "text", observed, bounds(image, region, {hud.GREEN_TEXT}), "glyph-pixels"))
    region = (8, 695, 119, 709)
    item = text(image, region, hud.GREEN_TEXT, ocr)
    if not item.startswith("MOVES:"):
        raise VisionError(f"Original Amphibious HUD has no movement readout: {item}")
    items.append(element("unit-moves", "text", item, bounds(image, region, {hud.GREEN_TEXT}), "glyph-pixels"))
    if cargo_count is not None:
        region = (8, 710, 113, 725)
        label = text(image, region, hud.GREEN_TEXT, ocr)
        expected = f"CARGO: {cargo_count}/2"
        if label != expected:
            raise VisionError(f"Original Amphibious HUD expected {expected}, read {label}")
        items.append(element("civil-cargo", "text", label, bounds(image, region, {hud.GREEN_TEXT}), "glyph-pixels"))
    return trance.layout(image, items)


def observe(driver, vision, directory, fixture, phase, reader, expected=None, selection=None):
    frame = directory / f"{phase}.png"
    deadline = time.monotonic() + 28
    previous, error = None, None
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver, fixture)
            if ((expected is not None and state["world"] != expected)
                    or (selection is not None and state["selection"] != selection)):
                raise VisionError("Original Amphibious actor or world has not settled")
            with vision.Image.open(frame) as source:
                observed = reader(source)
            point = {"phase": phase, **state, **observed}
            if point == previous:
                return point
            previous = point
        except (ProtocolError, VisionError) as failure:
            previous, error = None, failure
        time.sleep(.23)
    raise VisionError(f"Original Amphibious checkpoint {phase} did not settle: {error}")


def command(driver, vision, menu, directory, fixture, phase, label, world, selected):
    driver.click(60, 539)
    driver.click(27, 427)

    def layout(source):
        image = source.convert("RGB")
        items = cargo.observe_menu(image, menu)
        choices = [row for row in items if row.get("label") == label and row["role"] == "option"]
        if len(choices) != 1 or choices[0]["tone"] != "light":
            raise VisionError(f"Original Amphibious Action command is unavailable: {label}")
        return {"locations": trance.layout(image, items)}

    point = observe(driver, vision, directory, fixture, phase, layout, world, selected)
    choice, = [row for row in point["locations"]["elements"] if row["role"] == "option" and row["label"] == label]
    left, top, right, bottom = choice["bounds"]
    driver.click((left + right) // 2, (top + bottom) // 2)
    pointer.move(driver, [20, 20])
    return point


def promotion(source, vision):
    image = source.convert("RGB")
    ocr = vision.vision
    blue = (92, 124, 188)
    texts = [text(image, region, blue, ocr) for region in ((208, 258, 816, 282), (385, 288, 842, 309),
                                                           (385, 309, 843, 332))]
    if (texts[0] != "SECURITY CHIEF" or "OUR SCOUT INFANTRY" not in texts[1]
            or "ACHIEVED DISCIPLINED STATUS" not in texts[2]):
        raise VisionError(f"Original Amphibious promotion is not visible: {texts}")
    if setup.contrasted(ocr, image, (490, 422, 532, 442), dark=True) != "OK":
        raise VisionError("Original Amphibious notice OK has not appeared")
    items = [
        element("dialog", "dialog", texts[0], bounds(image, (168, 250, 856, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        element("illustration", "image", None, bounds(image, (175, 285, 381, 410), {(30, 53, 30)}),
                "painted-illustration-frame", "dialog"),
        element("ok", "button", "OK", bounds(image, (175, 417, 853, 451), spatial.CONTROL_FILL),
                "painted-control", "dialog"),
        element("ok-label", "text", "OK", bounds(image, (498, 424, 523, 440), {(0, 0, 0)}), "glyph-pixels", "ok"),
    ]
    for i, (label, region) in enumerate(zip(texts, ((208, 258, 816, 282), (385, 288, 842, 309),
                                                  (385, 309, 843, 332)), strict=True)):
        items.append(element(f"line-{i}", "text", label, bounds(image, region, {blue}), "glyph-pixels", "dialog"))
    return {"locations": trance.layout(image, items)}


def spotting(source, vision):
    image = source.convert("RGB")
    region = (414, 522, 610, 543)
    label = text(image, region, (232, 212, 140), vision.vision)
    if "HIVE SCOUT PATROL UNIT SPOTTED" not in label:
        raise VisionError("Original Hive Scout spotting notice is absent")
    return {"locations": trance.layout(image, [element("spotted", "text", label,
                         bounds(image, region, {(232, 212, 140)}), "glyph-pixels")])}


def refusal(source, vision, xy):
    image = source.convert("RGB")
    region = (299, 522, 725, 545)
    ink = (232, 212, 140)
    label = text(image, region, ink, vision.vision).replace("“", '"').replace("”", '"')
    if ("ONLY UNITS WITH" not in label or "AMPHIBIOUS PODS" not in label or "ATTACK FROM THE SEA" not in label):
        raise VisionError(f"Original plain cargo refusal footer is not visible: {label}")
    layout = hud_layout(image, vision, "SCOUT PATROL", xy)
    layout["elements"].append(element("refusal", "text", label, bounds(image, region, {ink}), "glyph-pixels"))
    return {"locations": layout}


def spotting_cleared(source, vision):
    image = source.convert("RGB")
    try:
        spotting(image, vision)
    except VisionError:
        return True
    raise VisionError("Original Hive Scout spotting notice is still visible")


def odds(source, vision, focused):
    output = empath.odds_dialog(vision, source)
    if output["selected"] != focused or output["odds"] != [14, 7]:
        raise VisionError("Original Amphibious odds or focus has not settled")
    image = source.convert("RGB")
    items = output["locations"]["elements"]
    for role, name, panel, region, color, stat_left in (
        ("attacker", "SCOUT INFANTRY", (263, 578, 512, 748), (266, 653, 502, 675), combat_paint.GAIAN, 386),
        ("defender", "HIVE SCOUT PATROL", (512, 578, 762, 748), (513, 653, 700, 675), combat_paint.BLUE, 633),
    ):
        if text(image, region, color, vision.vision) != name:
            raise VisionError(f"Original Amphibious battle card name differs at {role}")
        items.extend((
            element(role, "panel", name, hud.frame(image, panel, hud.DARK_OUTLINE), "painted-frame"),
            element(role + "-unit", "text", name, bounds(image, region, {color}), "glyph-pixels", role),
        ))
        strength = "STRENGTH: 1.75" if role == "attacker" else "STRENGTH: 0.87"
        power = "POWER: 10"
        for idx, label in enumerate((None, "HAND WEAPONS: 1" if role == "attacker" else "NO ARMOR: 1",
                                     "GREEN: -12%", strength, power)):
            top = 586 + 14 * idx
            scope = (stat_left, top, stat_left + 117, top + 14)
            measured = bounds(image, scope, {combat_paint.TEAL, combat_paint.GOLD})
            items.append(element(f"{role}-stat-{idx}", "text", label, measured, "glyph-pixels", role))
    return output


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    design = config["cargo_prototype"]
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = pods.ColonyVision()
        close.callback(vision.vision.close)
        menu = menus.IngameMenuVision()
        close.callback(menu.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture)
        original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = clean.native(driver)
        coast_state = coast.coast_state(driver, opening["world"])
        workshop, committed = author(driver, vision, directory, config["workshop_controls"])
        original.stable(driver, vision, directory / "done.png", 20, 1)
        if clean.full_world(driver) != opening["world"] or trance.design_state(driver, False)[0][-1] != committed:
            raise ProtocolError("Original Amphibious Workshop changed an undeclared world field or lost the design")
        keys.raw_key(driver, "h")
        keys.raw_key(driver, "ctrl+k")
        vision.wait(driver, lambda im: vision.require_text(im, (366, 260, 663, 280), "SCENARIO EDITOR"),
                    directory / "editor-warning.png", 20)
        driver.click(229, 373)
        driver.click(510, 402)
        original.stable(driver, vision, directory / "editor-on.png", 20, 1)
        held = deepcopy(opening["world"])
        held["units"][0]["order_code"] = 2
        baseline = clean.native(driver)
        if baseline["editor"] != {"active": True, "used": True} or baseline["world"] != held:
            raise ProtocolError("Original Amphibious editor fixture changed another faction or starting actor")
        ship, world = editor_create(driver, vision, directory, "foil", held, 3, fixture["home"])
        passenger, world = editor_create(driver, vision, directory, "infantry", world, design, fixture["home"])
        driver.click(24, 538)
        keys.raw_key(driver, "ctrl+k")
        pointer.move(driver, [20, 20])
        original.stable(driver, vision, directory / "editor-off.png", 20, 1)
        if clean.native(driver)["editor"] != {"active": False, "used": True}:
            raise ProtocolError("Original Amphibious editor did not deactivate")
        driver.click(241, 724)
        pointer.move(driver, [20, 20])
        trace = []
        name = "SCOUT INFANTRY" if design == DESIGN else "SCOUT PATROL"

        def point(phase, reader, expected=None, selection=None):
            current = observe(driver, vision, directory, fixture, phase, reader, expected, selection)
            if current["editor"] != {"active": False, "used": True} or current["energy"] != opening["energy"]:
                raise ProtocolError("Original Amphibious action changed the editor or any faction treasury")
            trace.append(current)
            return current

        def painted(name, xy, count=None):
            return lambda im: {"locations": hud_layout(im, vision, name, xy, count)}

        point("cargo-selected", painted(name, fixture["home"]), world, [1, PASSENGER])
        trace.append(command(driver, vision, menu, directory, fixture, "board-command", cargo.contract.BOARD_LABEL,
                             world, [1, PASSENGER]))
        world = deepcopy(world)
        world["units"][PASSENGER]["order_code"] = 1
        point("boarded", painted("TRANSPORT FOIL", fixture["home"], 1), world, [1, SHIP])
        keys.raw_key(driver, config["sea_key"])
        world = deepcopy(world)
        for index in (SHIP, PASSENGER):
            world["units"][index].update(x=fixture["water"][0], y=fixture["water"][1])
        world["units"][SHIP]["movement_spent"] = 3
        point("launched", painted("TRANSPORT FOIL", fixture["water"], 1), world, [1, SHIP])
        empath.preferences(driver, vision, directory / "confirm-odds.png")
        trace.append(command(driver, vision, menu, directory, fixture, "unload-command", cargo.contract.UNLOAD_LABEL,
                             world, [1, SHIP]))
        world = deepcopy(world)
        world["units"][PASSENGER]["order_code"] = 0
        point("unload-selected", painted(name, fixture["water"]), world, [1, PASSENGER])
        world = prepare_defender(driver, world, fixture)
        original.seed_control(driver, fixture["seed_before_encounter"])
        point("prepared", painted(name, fixture["water"]), world, [1, PASSENGER])
        keys.raw_key(driver, config["attack_key"])
        point("spotted", lambda im: spotting(im, vision), world, [1, PASSENGER])
        vision.wait(driver, lambda im: spotting_cleared(im, vision), directory / "spotting-cleared.png", 20)
        keys.raw_key(driver, config["attack_key"])
        if design == 2:
            blocked = point("refused", lambda im: refusal(im, vision, fixture["water"]), world, [1, PASSENGER])
            if blocked["modal"] or blocked["battle_view"]["hud_mode"]:
                raise ProtocolError("Original plain cargo refusal unexpectedly opened a modal or battle view")

            def returned(im):
                image = im.convert("RGB")
                pixels = image.load()
                if any(pixels[x, y] == (232, 212, 140) for y in range(522, 545) for x in range(299, 725)):
                    raise VisionError("Original plain cargo refusal footer has not cleared")
                return {"locations": hud_layout(image, vision, name, fixture["water"])}

            point("refusal-cleared", returned, world, [1, PASSENGER])
        else:
            world = deepcopy(world)
            world["units"][PASSENGER]["movement_spent"] = 3
            point("odds", lambda im: odds(im, vision, 0), world, [1, PASSENGER])
            keys.raw_key(driver, "Down")
            point("proceed-selected", lambda im: odds(im, vision, 1), world, [1, PASSENGER])
            keys.raw_key(driver, "Return")
            point("promotion", lambda im: promotion(im, vision))
            driver.click(510, 432)
            pointer.move(driver, [20, 20])
            for stage in ("milestone", "gallery"):
                point(stage, lambda im: {"locations": trance.milestone_layout(im.convert("RGB"), vision, stage)})
                driver.click(925, 759)
                pointer.move(driver, [20, 20])
            world["units"].pop(ENEMY)
            for row in world["units"]:
                if row["runtime_id"] > ENEMY:
                    row["runtime_id"] -= 1
            world["units"][PASSENGER - 1].update(damage=2, order_code=1)
            point("resolved", painted("TRANSPORT FOIL", fixture["water"], 1), world, [1, SHIP - 1])
        result = {"opening": opening, "coast": coast_state, "workshop": workshop, "committed_design": committed,
                  "placement": [ship, passenger], "trace": trace}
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
        raise ProtocolError("Undeclared original Workshop Amphibious Pods request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, result = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Amphibious runtime differs across independent cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": result})
    if initial != fingerprint():
        raise ProtocolError("Original Amphibious inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Amphibious trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
