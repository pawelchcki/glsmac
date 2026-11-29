#!/usr/bin/env python3
"""Trace original Blink Displacer against the starting Hive Perimeter Defense."""

from contextlib import ExitStack
from copy import deepcopy
import argparse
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
from state_trace import ai_facility_maintenance_original as maintenance
from state_trace import workshop_aaa_tracking_original as shared
from state_trace import workshop_carrier_deck_original as measured
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-blink-displacer.json"
DOCUMENT = DIRECTORY / "design-workshop-blink-displacer.md"
HOME = (19, 67)
APPROACH = (1, 5)
TARGET = (1, 3)
ATTACKER, DEFENDER = 0, 1
BLINK = 1 << 17
SLOT = 64
NAME = "Blink Scout Infantry"
PERIMETER_DEFENSE = 4


def fingerprint():
    digest = hashlib.sha256((measured.fingerprint() + maintenance.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, technologies):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    data = shared.original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(data)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    original = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if original.count(marker) != 1 or technologies != ["Matter"]:
        raise ProtocolError("Original Blink Displacer needs the declared Gaian source input")
    changed = original.replace(marker, b"TECH, Ecology, TECH, Matter, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(data).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(original).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def facilities(memory, world):
    facilities_by_base = {}
    for base in world["bases"]:
        location = shared.units.BASE_TABLE + shared.units.BASE_STRIDE * base["runtime_id"] + maintenance.FACILITY_OFFSET
        raw = memory.read(memory.address(location), maintenance.FACILITY_LENGTH)
        facilities_by_base[str(base["runtime_id"])] = [index for index in range(len(raw) * 8)
                                                       if raw[index // 8] & (1 << (index % 8))]
    return facilities_by_base


def stage(driver, world, design, authored, fixture):
    if (tuple(fixture["home"]) != HOME or tuple(fixture["approach"]) != APPROACH
            or tuple(fixture["target_base"]) != TARGET or fixture["target_owner"] != 2
            or fixture["target_facility_id"] != PERIMETER_DEFENSE or fixture["added_relationship_flags"] != 24):
        raise ProtocolError("Original Blink Displacer fixture input differs from its declared encounter")
    start, end = world["units"][ATTACKER], world["units"][DEFENDER]
    cities = [base for base in world["bases"] if base["owner"] == 2]
    if (world["turn"] != 1 or len(world["units"]) != 7 or len(world["bases"]) != 7
            or (start["owner"], start["prototype_id"], start["x"], start["y"], start["movement_spent"],
                start["order_code"]) != (1, 2, *HOME, 0, 0)
            or (end["owner"], end["prototype_id"], end["x"], end["y"], end["damage"]) != (2, 2, *TARGET, 0)
            or [(base["runtime_id"], base["x"], base["y"]) for base in cities] != [(1, *TARGET)]
            or any((entry["x"], entry["y"]) == APPROACH for entry in world["units"] + world["bases"])
            or design != 2 and (authored is None or design != authored["slot"] or authored["ability_flags"] != BLINK)):
        raise ProtocolError("Original Blink Displacer fixture needs its matched starting Scouts and Hive base")
    memory = shared.original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        table = memory.image_word(shared.tiles.MAP_TILE_POINTER)

        def address(x, y):
            return table + shared.tiles.MAP_RECORD_BYTES * (y * (world["map"]["width"] // 2) + x // 2)

        before = facilities(memory, world)
        if PERIMETER_DEFENSE not in before["1"]:
            raise ProtocolError("Original Blink Displacer target lacks its starting Perimeter Defense")
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    state = next(row for row in (process / "status").read_text().splitlines() if row.startswith("State:"))
                    if state.split()[1] == "T":
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError("Original Blink Displacer fixture could not suspend the game")

                def put(offset, value):
                    if os.pwrite(writable.fileno(), value, offset) != len(value) or memory.read(offset, len(value)) != value:
                        raise ProtocolError("Original Blink Displacer fixture failed exact readback")

                source, destination = address(*HOME), address(*APPROACH)
                origin_items = memory.word(source + 8)
                cell = memory.read(destination, 12)
                destination_items = struct.unpack_from("<I", cell, 8)[0]
                unit = memory.address(shared.units.UNIT_TABLE + ATTACKER * shared.units.UNIT_STRIDE)
                if (origin_items & 3 != 3 or cell[0] >> 5 != 3 or cell[1] < 60 or destination_items & 3
                        or memory.read(unit + 48, 4) != b"\xff" * 4):
                    raise ProtocolError("Original Blink Displacer fixture map or unstacked Scout differs")
                put(source + 8, struct.pack("<I", origin_items & ~shared.tiles.VEHICLE_PRESENT))
                put(destination + 8, struct.pack("<I", destination_items | shared.tiles.VEHICLE_PRESENT))
                put(destination + 2, bytes([(cell[2] & 0xF0) | start["owner"]]))
                put(unit, struct.pack("<hh", *APPROACH))
                if design != 2:
                    put(unit + 10, struct.pack("<h", design))
                relations = shared.combat.relations(memory)
                for owner, peer in ((1, 2), (2, 1)):
                    relations[owner, peer] |= fixture["added_relationship_flags"]
                    put(shared.combat.relation_address(memory, owner, peer), struct.pack("<I", relations[owner, peer]))
                if shared.combat.relations(memory) != relations or facilities(memory, world) != before:
                    raise ProtocolError("Original Blink Displacer fixture changed another relationship or installed facility")
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    expected = deepcopy(world)
    expected["units"][ATTACKER].update(x=APPROACH[0], y=APPROACH[1], prototype_id=design)
    if design != 2:
        expected["units"][ATTACKER]["prototype_name"] = authored["name"]
    actual = shared.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Blink Displacer fixture changed another observed world field")
    return actual


def author(driver, vision, directory, controls):
    trace = []
    phases = ("open-workshop", "open-ability-picker", "focus-blink", "choose-blink", "apply")
    for phase, control in zip(phases, controls, strict=True):
        if isinstance(control, str):
            shared.keys.raw_key(driver, control)
        else:
            driver.click(*control)
        shared.pointer.move(driver, [20, 20])
        frame = directory / f"{phase}.png"

        def read(source):
            image = source.convert("RGB")
            designs, draft = shared.trance.design_state(driver, True)
            variant = phase in ("choose-blink", "apply")
            if ((draft["slot"], draft["ability_flags"]) != (SLOT, BLINK if variant else 0)
                    or tuple(draft[key] for key in shared.trance.COMPONENTS) != (0, 0, 0, 1)
                    or [row["name"] for row in designs] != ([NAME] if phase == "apply" else [])):
                raise VisionError("Original Blink Displacer draft or retained design has not settled")
            if phase in ("open-ability-picker", "focus-blink"):
                items = shared.eligibility.ability_picker(image, vision.vision)
                options = [row for row in items if row["role"] == "option"]
                if ([row["label"] for row in options] != ["NO SPECIAL ABILITY", "BLINK DISPLACER: BYPASS BASE DEFENSES"]
                        or [row["row"] for row in options if row["selected"]] != [int(phase == "focus-blink")]):
                    raise VisionError("Original Blink Displacer Workshop picker options or focus differ")
                render = None
            else:
                items, render = measured.workshop_layout(driver, frame, image, vision)
            return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": shared.trance.layout(image, items)}

        trace.append(vision.wait(driver, read, frame, 25))
    quoted, = trace[-1]["designs"]
    if quoted["stored_cost"] != 1 or not quoted["prototyped"] or quoted["obsolete_for_player"]:
        raise ProtocolError("Original Blink Displacer committed row differs")
    return trace, quoted


def native(driver):
    state = shared.clean.native(driver)
    world = state["world"]
    memory = shared.original.NativeMemory(driver)
    try:
        selection = [memory.image_word(offset, signed=True)
                     for offset in (shared.hud.production.MAP_MODE, shared.hud.production.MAP_SELECTION)]
        relations = shared.combat.relations(memory)
        morale = [memory.read(memory.address(shared.units.UNIT_TABLE + i * shared.units.UNIT_STRIDE + 36), 1)[0]
                  for i in (ATTACKER, DEFENDER)]
        installed = facilities(memory, world)
        rank = shared.battle.anchors
        address = shared.units.BASE_TABLE + shared.units.BASE_STRIDE + rank.BASE_NAME_OFFSET
        target_name = memory.text(memory.address(address))
    finally:
        memory.close()
    tiles = shared.tiles.tiles_at_checkpoint(driver, world["map"])
    anchors = [dict(zip(tiles["tile_columns"], values, strict=True))
               for values in tiles["tiles"] if tuple(values[1:3]) in (HOME, APPROACH, TARGET)]
    battle_view = shared.battle.native_presentation(driver)
    rectangles = battle_view["battle_rectangles"]
    if rectangles:
        rectangles["left-faction-panel"] = rectangles.pop("hive-faction-panel")
        rectangles["right-faction-panel"] = rectangles.pop("gaian-faction-panel")
    return dict(state, selection=selection, relations=[relations[1, 2], relations[2, 1]], morale=morale,
                facilities=installed, tiles=anchors, target_name=target_name, battle_view=battle_view)


def observe(driver, vision, directory, phase, expected, painter):
    frame = directory / f"{phase}.png"
    previous, error = None, None
    deadline = time.monotonic() + 32
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver)
            if state["world"] != expected or state["selection"] != [1, ATTACKER]:
                raise VisionError("Original Blink Displacer expected all-player state has not settled")
            with vision.Image.open(frame) as source:
                seen = painter(source.convert("RGB"), state)
            result = {"phase": phase, **state, **seen}
            if result == previous:
                return result
            previous = result
        except (ProtocolError, VisionError) as failure:
            previous, error = None, failure
        time.sleep(.25)
    raise VisionError(f"Original Blink Displacer checkpoint {phase} did not settle: {error}")


def contact_layout(image, state, vision, choice):
    ocr = vision.vision
    blue = (92, 124, 188)
    caption = shared.research.glyph(image, ocr, "contact-caption", (402, 215, 620, 240), blue, "contact-dialog")
    message = shared.research.glyph(image, ocr, "contact-message", (317, 245, 839, 270), blue, "contact-dialog")
    if (caption["label"] != "COMMUNICATIONS OFFICER" or "CHAIRMAN YANG OF THE HIVE" not in message["label"]
            or state["battle_view"]["hud_mode"] != 0 or state["modal"] != 1):
        raise VisionError("Original Blink Displacer Hive first contact is not visible")
    items = [
        element("contact-dialog", "dialog", caption["label"], bounds(image, (162, 211, 857, 552), {(73, 108, 61)}),
                "painted-outline"),
        element("contact-portrait", "image", "Chairman Yang",
                bounds(image, (176, 243, 310, 404), {(30, 53, 30)}), "painted-frame", "contact-dialog"),
        caption, message,
    ]
    for i, label in enumerate(("YES, SWITCH TO MAIN VIEWSCREEN.", "NO, CLOSE THE CHANNEL.",
                                "DISPLAY FACTION LEADER PROFILE.")):
        y = 414 + 22 * i
        identity = f"contact-choice-{i}"
        selected = image.getpixel((824, y + 9)) in shared.eligibility.aircraft.abilities.SELECTED_FILL
        scope = (184, y + 2, 540, y + 18)
        actual = shared.setup.contrasted(ocr, image, scope, dark=True)
        if (actual.replace("YOS,", "YES,") != label or selected != (i == choice)):
            raise VisionError(f"Original Blink Displacer contact choice differs: {actual}")
        items.extend((
            element(identity, "option", label, bounds(image, (180, y, 840, y + 20), shared.spatial.CONTROL_FILL),
                    "painted-control", "contact-dialog", selected=selected),
            element(identity + "-label", "text", label, bounds(image, scope, {(0, 0, 0)}), "glyph-pixels", identity),
        ))
    for item in shared.SPECIAL.buttons(image, ocr, (("contact-ok", (180, 486, 840, 511), (487, 488, 535, 507)),)):
        items.append(dict(item, parent="contact-dialog") if item["role"] == "button" else item)
    return {"locations": shared.trance.layout(image, items)}


def combat_layout(image, state, vision, selected, blink):
    seen = shared.odds_dialog(vision, image)
    if seen["selected"] != selected or state["battle_view"]["hud_mode"] != 10 or state["modal"] != 1:
        raise VisionError("Original Blink Displacer combat focus has not settled")
    ocr = vision.vision
    battle = shared.battle
    items = seen["locations"]["elements"]
    for identity, name, panel, portrait, ink, names in (
        ("left-faction", "Gaia's Stepdaughters", (4, 569, 123, 763), (12, 578, 115, 697), battle.GAIAN,
         (("GAIA'S", (10, 694, 112, 712)), ("STEPDAUGHTERS", (10, 713, 112, 735)))),
        ("right-faction", "Human Hive", (125, 569, 244, 763), (133, 578, 237, 697), battle.BLUE,
         (("HUMAN HIVE", (130, 694, 241, 715)),)),
    ):
        items.append(element(identity, "panel", name, shared.hud.frame(image, panel, shared.hud.DARK_OUTLINE),
                             "painted-frame"))
        items.append(element(identity + "-portrait", "image", name,
                             shared.spatial.measure_bounds(image, portrait, lambda px: px not in battle.PANEL_INK),
                             "painted-pixels", identity))
        for i, (label, scope) in enumerate(names):
            glyph = shared.research.glyph(image, ocr, f"{identity}-label-{i}", scope, ink, identity)
            if glyph["label"] != label:
                raise VisionError(f"Original Blink Displacer expected combat faction {label}")
            items.append(glyph)

    attack_name = NAME if blink else "Scout Patrol"
    attacker_labels = ((("BLINK SCOUT", (276, 653, 384, 675)), ("INFANTRY", (276, 675, 384, 695))) if blink
                       else (("SCOUT PATROL", (276, 653, 384, 675)),))
    numbers = {}
    for role, name, panel, sprite, ink, labels, x, weapon, modifiers, strength_y in (
        ("attacker", attack_name, (263, 578, 512, 748), (303, 586, 375, 655), battle.GAIAN, attacker_labels,
         386, "HAND WEAPONS: 1", ((642, "INFANTRY VS. BASE"), (656, "+25%")), 670),
        ("defender", "Hive Scout Patrol", (512, 578, 762, 748), (552, 586, 613, 655), battle.BLUE,
         (("HIVE SCOUT PATROL", (515, 653, 636, 675)),), 633, "NO ARMOR: 1",
         () if blink else ((628, "PERIMETER +100%"),), 628 if blink else 642),
    ):
        items.extend((
            element(role, "panel", name, shared.hud.frame(image, panel, shared.hud.DARK_OUTLINE), "painted-frame"),
            element(role + "-sprite", "image", name,
                    shared.spatial.measure_bounds(image, sprite, lambda px: px not in battle.PANEL_INK),
                    "painted-pixels", role),
        ))
        for i, (label, scope) in enumerate(labels):
            actual = text(image, scope, ink, ocr)
            if actual != label:
                raise VisionError(f"Original Blink Displacer expected unit name {label}, read {actual}")
            items.append(element(f"{role}-name-{i}", "text", actual, bounds(image, scope, {ink}), "glyph-pixels", role))
        for y, label in ((586, "1!-1-1" if blink and role == "attacker" else "1-1-1"), (600, weapon),
                         (614, "VERY GREEN (+): -25%" if role == "attacker" else "GREEN: -12%"), *modifiers):
            area = (x, y, x + 124, y + 14)
            actual = text(image, area, battle.TEAL, ocr)
            if actual != label:
                raise VisionError(f"Original Blink Displacer {role} expected {label}, read {actual}")
            items.append(element(f"{role}-line-{y}", "text", label, bounds(image, area, {battle.TEAL}),
                                 "glyph-pixels", role))
        numbers[role] = {}
        for value, y in (("strength", strength_y), ("power", strength_y + 14)):
            area = (x, y, x + 124, y + 14)
            caption = text(image, area, battle.TEAL, ocr)
            if caption not in (value.upper() + ":", "STRENOTH:" if value == "strength" else "POWER:"):
                raise VisionError(f"Original Blink Displacer {role} has unexpected strength or power caption")
            palette = {battle.GOLD, (184, 192, 96)}
            colors = {color for _, color in image.crop(area).getcolors() or ()} & palette
            if len(colors) != 1:
                raise VisionError(f"Original Blink Displacer {role} lacks a unique painted {value}")
            gold, = colors
            number = text(image, area, gold, ocr, compact=True)
            numbers[role][value] = number
            items.extend((
                element(f"{role}-{value}-label", "text", value.upper() + ":", bounds(image, area, {battle.TEAL}),
                        "glyph-pixels", role),
                element(f"{role}-{value}", "text", number, bounds(image, area, {gold}), "glyph-pixels", role),
            ))
    expected = {"attacker": {"strength": "1.87", "power": "10"},
                "defender": {"strength": "0.87" if blink else "1.75", "power": "10"}}
    if numbers != expected or seen["odds"] != [15, 7 if blink else 14]:
        raise VisionError(f"Original Blink Displacer combat quote differs: {numbers}, {seen['odds']}")
    return dict(seen, combat_values=numbers)


def map_layout(image, state, vision, approach):
    items = measured.surface(image, state, vision)
    if state["battle_view"]["hud_mode"] != 0 or state["modal"] != 0:
        raise VisionError("Original Blink Displacer map is still modal")
    if approach:
        ocr = vision.vision
        hud = shared.hud
        xy = (180, 673, 241, 698)
        coordinate_label = text(image, xy, hud.GREEN_TEXT, ocr, compact=True)
        base_scope, hive_blue = (499, 137, 566, 152), (0, 97, 235)
        base_name = text(image, base_scope, hive_blue, ocr)
        fields = [shared.research.glyph(image, ocr, identity, box, hud.GREEN_TEXT, "map-unit-pane")
                  for identity, box in (("map-unit-name", (8, 636, 132, 653)), ("moves", (9, 694, 124, 709)),
                                        ("orders", (9, 709, 124, 724)))]
        if (coordinate_label != "(1,5)" or base_name != state["target_name"].upper()
                or [row["label"] for row in fields[1:]] != ["MOVES: 1", "NO ORDERS"]):
            raise VisionError(f"Original Blink Displacer approach location differs: {coordinate_label}, {base_name}")
        items.extend((element("map-coordinates", "text", coordinate_label, bounds(image, xy, {hud.GREEN_TEXT}),
                              "glyph-pixels", "map-tile-pane"),
                      element("target-city-label", "text", base_name, bounds(image, base_scope, {hive_blue}),
                              "glyph-pixels"), *fields))
    return {"locations": shared.trance.layout(image, items)}


def capture(args, case, directory):
    config = case["input"]
    variant = config["attacker_design"] == SLOT
    with ExitStack() as close:
        observer = shared.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = shared.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = shared.original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", config["fixture"]["gaian_added_technologies"])
        shared.original.setup(driver, observer, vision, directory, config["fixture"]["reference_rng_seed"])
        opening = native(driver)
        workshop, committed = author(driver, vision, directory, config["workshop_controls"])
        driver.click(295, 524)
        shared.pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / "done.png", 20, 1)
        if shared.clean.full_world(driver) != opening["world"] or shared.trance.design_state(driver, False)[0] != [committed]:
            raise ProtocolError("Original Blink Displacer Workshop changed map state or lost the committed design")

        prefs = directory / "confirm-odds.png"
        shared.empath.preferences(driver, vision, prefs)
        with vision.Image.open(prefs) as source:
            preferences = shared.preference_layout(source, vision)
        enabled = [row for row in preferences["elements"] if row["role"] == "checkbox"
                   and row["label"] == "CONFIRM ODDS BEFORE ATTACKING."]
        if len(enabled) != 1 or not enabled[0]["selected"]:
            raise ProtocolError("Original Blink Displacer combat confirmation checkbox is absent")

        world = stage(driver, opening["world"], config["attacker_design"], committed, config["fixture"])
        shared.original.seed_control(driver, config["fixture"]["reference_rng_seed"])
        trace = []

        def point(phase, expected, painter):
            row = observe(driver, vision, directory, phase, expected, painter)
            if (row["facilities"] != opening["facilities"] or row["energy"] != opening["energy"]
                    or row["editor"] != opening["editor"] or row["native_minerals"] != opening["native_minerals"]):
                raise ProtocolError(f"Original Blink Displacer changed an additional facility or faction field at {phase}")
            trace.append(row)
            return row

        point("staged-approach", world, lambda im, state: map_layout(im, state, vision, False))
        shared.keys.raw_key(driver, config["attack_command"])
        shared.pointer.move(driver, [20, 20])
        quoted = deepcopy(world)
        quoted["units"][ATTACKER]["movement_spent"] = 3
        point("odds-open", quoted, lambda im, state: combat_layout(im, state, vision, 0, variant))
        shared.keys.raw_key(driver, "Down")
        point("proceed-focused", quoted, lambda im, state: combat_layout(im, state, vision, 1, variant))
        shared.keys.raw_key(driver, "Up")
        point("cancel-focused", quoted, lambda im, state: combat_layout(im, state, vision, 0, variant))
        shared.keys.raw_key(driver, "Return")
        shared.pointer.move(driver, [20, 20])
        point("attack-cancelled-contact", world, lambda im, state: contact_layout(im, state, vision, 0))
        driver.click(300, 446)
        shared.pointer.move(driver, [20, 20])
        point("close-contact-focused", world, lambda im, state: contact_layout(im, state, vision, 1))
        driver.click(510, 498)
        shared.pointer.move(driver, [20, 20])
        point("return-to-approach", world, lambda im, state: map_layout(im, state, vision, True))
        output = {"opening": opening, "workshop": workshop, "committed": committed, "preferences": preferences,
                  "trace": trace}
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], adapter_sha256=fingerprint(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        receipt = {"case": case, "reference": metadata, "output": output}
        (directory / "completed-case.json").write_text(json.dumps(receipt, indent=2) + "\n")
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original Blink Displacer reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Blink Displacer runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Blink Displacer inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Blink Displacer trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
