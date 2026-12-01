#!/usr/bin/env python3
"""Trace original Marine Detachment in the Workshop and coastal combat."""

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
from state_trace import workshop_blink_displacer_original as contact
from state_trace import workshop_soporific_gas_original as combat
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


SHARED, MEASURED = combat.shared, combat.measured
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-marine-detachment.json"
DOCUMENT = DIRECTORY / "design-workshop-marine-detachment.md"
HOME, WATER, TARGET, HIVE_HOME = (19, 67), (20, 66), (21, 67), (1, 3)
ATTACKER, DEFENDER, TRANSPORT = 0, 1, 3
STOCK, MARINE = 65, 68
TECHNOLOGIES = ["DocFlex", "AdapDoc"]
ABILITY = 1 << 26
NAME = "Marine Gun Foil"
ABILITY_LABEL = "MARINE DETACHMENT: CAPTURE ENEMY SHIPS"
BASE_DESIGNS = [
    (64, "3-Pulse Sentinels", 0), (65, "Gun Foil", 0), (66, "Sea Formers", 0), (67, "Sea Colony Pod", 0),
]


def fingerprint():
    digest = hashlib.sha256((combat.fingerprint() + contact.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, technologies):
    for path in (game / "maps").iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = SHARED.amphib.coast.coastal_map()
    (game / "maps/PLANET.MP").write_bytes(terrain)
    faction, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    stock = faction.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if stock.count(marker) != 1 or technologies != TECHNOLOGIES:
        raise ProtocolError("Original Marine Detachment needs the declared Gaian technology source")
    updated = stock.replace(marker, b"TECH, Ecology, TECH, DocFlex, TECH, AdapDoc, SOCIAL,")
    faction.write_bytes(updated)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(stock).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(updated).hexdigest()}


def send(driver, control):
    if isinstance(control, str):
        SHARED.keys.raw_key(driver, control)
    else:
        driver.click(*control)
    SHARED.pointer.move(driver, [20, 20])


def author(driver, vision, directory, controls):
    stages = (
        ("open-workshop", 68, 0, 10, None), ("select-transport", 3, 19, 0, None),
        ("transport-picker", 3, 19, 0, 0), ("cancel-transport", 3, 19, 0, None),
        ("select-gun-foil", STOCK, 0, 0, None), ("gun-foil-picker", STOCK, 0, 0, 0),
        ("focus-marine", STOCK, 0, 0, 1), ("choose-marine", MARINE, 0, 0, None),
        ("apply-marine", MARINE, 0, 0, None),
    )
    trace = []
    for (phase, slot, weapon, armor, focus), control in zip(stages, controls, strict=True):
        send(driver, control)
        frame = directory / f"{phase}.png"
        diagnostic = None

        def painted(source):
            nonlocal diagnostic
            try:
                image = source.convert("RGB")
                designs, draft = SHARED.trance.design_state(driver, True)
                roster = BASE_DESIGNS + [(MARINE, NAME, ABILITY)] if phase == "apply-marine" else BASE_DESIGNS
                flags = ABILITY if phase in ("choose-marine", "apply-marine") else 0
                if ((draft["slot"], draft["ability_flags"]) != (slot, flags)
                        or tuple(draft[key] for key in SHARED.trance.COMPONENTS) != (3, weapon, armor, 1)
                        or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != roster):
                    raise VisionError("Original Marine Detachment draft or roster differs")
                if focus is None:
                    items, render = MEASURED.workshop_layout(driver, frame, image, vision)
                else:
                    items = SHARED.eligibility.ability_picker(image, vision.vision)
                    choices = [row for row in items if row["role"] == "option"]
                    wanted = ["NO SPECIAL ABILITY"] + ([] if slot == TRANSPORT else [ABILITY_LABEL])
                    if ([row["label"] for row in choices] != wanted
                            or [row["row"] for row in choices if row["selected"]] != [focus]):
                        raise VisionError("Original Marine Detachment option eligibility or focus differs")
                    render = None
                return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                        "locations": SHARED.trance.layout(image, items)}
            except VisionError as error:
                diagnostic = error
                raise

        try:
            trace.append(vision.wait(driver, painted, frame, 25))
        except (ProtocolError, VisionError) as error:
            raise VisionError(f"Original Marine Detachment Workshop {phase} did not settle: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


def stage(driver, world, fixture, prototype, designs):
    expected = deepcopy(world)
    attacker, defender = expected["units"][:2]
    if (world["turn"] != 1 or len(world["units"]) != 7 or len(world["bases"]) != 7
            or tuple(world["map"][key] for key in ("width", "height")) != (40, 80)
            or any((row["x"], row["y"]) in (WATER, TARGET) for row in world["units"] + world["bases"])):
        raise ProtocolError("Original Marine Detachment needs the declared empty coast and starting roster")
    for actor, index, owner, xy in ((attacker, ATTACKER, 1, HOME), (defender, DEFENDER, 2, HIVE_HOME)):
        if ((actor["runtime_id"], actor["owner"], actor["prototype_id"], actor["x"], actor["y"],
             actor["damage"], actor["movement_spent"], actor["order_code"], actor["home_base_id"])
                != (index, owner, 2, *xy, 0, 0, 0, -1)):
            raise ProtocolError("Original Marine Detachment needs two unmodified opening Scouts")
    design, = [row for row in designs if row["slot"] == prototype]
    if (tuple(design[key] for key in SHARED.trance.COMPONENTS) != (3, 0, 0, 1)
            or design["ability_flags"] != (ABILITY if prototype == MARINE else 0)):
        raise ProtocolError("Original Marine Detachment treatment must match the stock foil recipe")

    memory = SHARED.original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        grid = memory.image_word(SHARED.tiles.MAP_TILE_POINTER)

        def tile(xy):
            x, y = xy
            return grid + SHARED.tiles.MAP_RECORD_BYTES * (y * 20 + x // 2)

        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            def put(address, value):
                if (os.pwrite(writable.fileno(), value, address) != len(value)
                        or memory.read(address, len(value)) != value):
                    raise ProtocolError("Original Marine Detachment fixture field failed exact readback")

            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    status = next(row for row in (process / "status").read_text().splitlines()
                                  if row.startswith("State:"))
                    if status.split()[1] == "T":
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError("Original Marine Detachment fixture could not suspend the game")

                source, target, water = map(tile, (HIVE_HOME, TARGET, WATER))
                terrain = memory.read(target, 12)
                items = memory.word(target + 8)
                locals_ = [memory.address(SHARED.units.UNIT_TABLE + i * SHARED.units.UNIT_STRIDE)
                           for i in (ATTACKER, DEFENDER)]
                launch, victim = locals_
                if (memory.word(source + 8) & 3 != 3 or items & 3 or terrain[1] != 50 or not terrain[4] & 2
                        or memory.read(water + 1, 1) != b"\x32" or memory.word(water + 8) & 3
                        or memory.read(victim + 48, 4) != b"\xff" * 4
                        or [memory.read(index + 36, 1) for index in locals_] != [b"\x01", b"\x01"]):
                    raise ProtocolError("Original Marine Detachment needs the sampled unstacked Scouts and visible shallows")
                put(source + 8, struct.pack("<I", memory.word(source + 8) & ~SHARED.tiles.VEHICLE_PRESENT))
                put(target + 8, struct.pack("<I", items | SHARED.tiles.VEHICLE_PRESENT))
                put(target + 2, bytes([(terrain[2] & 0xF0) | 2]))
                put(launch + 10, struct.pack("<h", prototype))
                put(victim, struct.pack("<hh", *TARGET))
                put(victim + 10, struct.pack("<h", TRANSPORT))
                put(victim + 16, bytes([fixture["defender_damage"]]))
                relations = SHARED.combat.relations(memory)
                for owner, peer in ((1, 2), (2, 1)):
                    relations[owner, peer] |= fixture["added_relationship_flags"]
                    put(SHARED.combat.relation_address(memory, owner, peer), struct.pack("<I", relations[owner, peer]))
                if SHARED.combat.relations(memory) != relations:
                    raise ProtocolError("Original Marine Detachment fixture changed an additional relationship")
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()

    attacker.update(prototype_id=prototype, prototype_name=design["name"])
    defender.update(x=TARGET[0], y=TARGET[1], prototype_id=TRANSPORT, prototype_name="Transport Foil",
                    damage=fixture["defender_damage"])
    actual = SHARED.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Marine Detachment stage changed an additional all-player field")
    return actual


def native(driver, fixture):
    state = combat.native(driver, fixture)
    memory = SHARED.original.NativeMemory(driver)
    try:
        state["morale"] = [{"slot": actor["runtime_id"], "value": memory.read(memory.address(
            SHARED.units.UNIT_TABLE + actor["runtime_id"] * SHARED.units.UNIT_STRIDE + 36), 1)[0]}
            for actor in state["world"]["units"]
            if (actor["runtime_id"] == ATTACKER
                or (actor["owner"], actor["x"], actor["y"]) == (2, *HIVE_HOME)
                or (actor["prototype_id"], actor["x"], actor["y"]) == (TRANSPORT, *TARGET))]
    finally:
        memory.close()
    readings = SHARED.tiles.tiles_at_checkpoint(driver, state["world"]["map"])
    state["tiles"] = [{"tile_xy": row[1:3], "contour": row[4], "region": row[5], "visibility_mask": row[6],
                       "territory_owner": row[7], "occupant": row[8], "items": row[9]}
                      for row in readings["tiles"] if tuple(row[1:3]) in (HOME, WATER, TARGET, HIVE_HOME)]
    return state


def observe(driver, vision, directory, fixture, phase, expected, painter):
    frame = directory / f"{phase}.png"
    previous, diagnostic = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver, fixture)
            if state["world"] != expected:
                raise VisionError("Original Marine Detachment all-player checkpoint has not settled")
            with vision.Image.open(frame) as source:
                read = painter(source.convert("RGB"), state)
            result = {"phase": phase, **state, **read}
            if result == previous:
                return result
            previous = result
        except (ProtocolError, VisionError) as error:
            previous, diagnostic = None, error
        time.sleep(.25)
    raise VisionError(f"Original Marine Detachment checkpoint {phase} did not settle: {diagnostic}")


def label(image, vision, identity, region, ink, parent=None, expected=None, compact=False):
    observed = text(image, region, ink, vision.vision, compact=compact)
    if expected is not None and observed != expected:
        raise VisionError(f"Original Marine Detachment {identity} read {observed}, expected {expected}")
    return element(identity, "text", observed, bounds(image, region, {ink}), "glyph-pixels", parent)


def map_layout(image, state, vision, xy, actor_name=None):
    if state["modal"] != 0 or state["battle_view"]["hud_mode"] != 0:
        raise VisionError("Original Marine Detachment map is still modal")
    items = MEASURED.surface(image, state, vision)
    green = SHARED.hud.GREEN_TEXT
    items.append(label(image, vision, "tile-coordinates", (180, 673, 241, 698), green, "map-tile-pane",
                       f"({xy[0]},{xy[1]})", compact=True))
    items.append(label(image, vision, "tile-terrain", (138, 634, 243, 653), green, "map-tile-pane"))
    if actor_name:
        items.extend((
            label(image, vision, "unit-name", (6, 632, 133, 652), green, "map-unit-pane", actor_name.upper()),
            label(image, vision, "unit-stats", (8, 653, 131, 668), green, "map-unit-pane"),
            label(image, vision, "unit-movement", (8, 695, 119, 709), green, "map-unit-pane"),
        ))
    return {"locations": SHARED.trance.layout(image, items)}


def odds_layout(image, state, vision, focus, actor):
    if state["modal"] != 1 or state["battle_view"]["hud_mode"] != 10:
        raise VisionError("Original Marine Detachment has no active combat forecast")
    navy, highlight = (92, 124, 188), (132, 192, 200)
    caption = label(image, vision, "caption", (396, 260, 625, 282), navy, "dialog", "SECURITY CHIEF")
    opening = label(image, vision, "introduction", (387, 289, 840, 311), navy, "dialog")
    body = (387, 311, 842, 331)
    observed = label(image, vision, "damage-language", body, navy, "dialog")
    quoted = label(image, vision, "odds-quote", body, highlight, "dialog", "120TO7:", compact=True)
    if (not opening["label"].startswith("OUR FORCES ARE READY TO BEGIN THE ASSAULT")
            or not observed["label"].startswith("DAMAGE INTO ACCOUNT, THEIR ODDS ARE")):
        raise VisionError("Original Marine Detachment forecast did not explain the damaged defender odds")
    quoted["label"] = "120 TO 7"
    entries, selected, controls = SHARED.empath.live.read_choices(vision, image, (430, 452), 480)
    if (entries[0] != "NO. CALL OFF THE ATTACK." or not entries[1].endswith("PROCEED AS ORDERED.")
            or selected != focus):
        raise VisionError("Original Marine Detachment attack choice focus differs")
    entries[1] = "YES. PROCEED AS ORDERED."
    items = [
        element("dialog", "dialog", caption["label"], bounds(image, (168, 250, 856, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        caption, opening, observed, quoted,
        label(image, vision, "question-end", (387, 330, 842, 351), navy, "dialog", "TO PROCEED?"),
        element("illustration", "image", "Attack illustration",
                bounds(image, (177, 286, 379, 409), {(30, 53, 30)}), "painted-frame", "dialog"),
    ]
    items.extend(dict(control, parent="dialog", label=entries[index] if index < 2 else "OK")
                 for index, control in enumerate(controls))
    for identity, title, region in (
        ("row-0", entries[0], (184, 422, 463, 437)),
        ("row-1", entries[1], (184, 444, 463, 459)),
        ("ok", "OK", (491, 473, 531, 491)),
    ):
        items.append(element(identity + "-label", "text", title, bounds(image, region, {SHARED.SPECIAL.BLACK}),
                             "glyph-pixels", identity))

    battle, hud = SHARED.battle, SHARED.hud
    for identity, name, frame, portrait, ink, labels in (
        ("left-faction", "Gaia's Stepdaughters", (4, 569, 123, 763), (12, 578, 115, 697), battle.GAIAN,
         (("GAIA'S", (10, 694, 112, 712)), ("STEPDAUGHTERS", (10, 713, 112, 735)))),
        ("right-faction", "Human Hive", (125, 569, 244, 763), (133, 578, 237, 697), battle.BLUE,
         (("HUMAN HIVE", (130, 694, 241, 715)),)),
    ):
        items.append(element(identity, "panel", name, hud.frame(image, frame, hud.DARK_OUTLINE), "painted-frame"))
        body = SHARED.spatial.measure_bounds(image, portrait, lambda px: px not in battle.PANEL_INK)
        items.append(element(identity + "-portrait", "image", name, body, "painted-pixels", identity))
        for index, (name, region) in enumerate(labels):
            items.append(label(image, vision, f"{identity}-label-{index}", region, ink, identity, name))

    values = {}
    for role, frame, sprite, ink, x, names, fields in (
        ("attacker", (263, 578, 512, 748), (293, 581, 383, 655), battle.GAIAN, 386,
         ((actor.upper(), (275, 653, 385, 674)),),
         (("(1)-1-4", "HAND WEAPONS: 1", "VERY GREEN (+): -25%"), "1.50", "10")),
        ("defender", (512, 578, 762, 748), (541, 581, 624, 655), battle.BLUE, 633,
         (("HIVE TRANSPORT", (515, 653, 635, 676)), ("FOIL", (515, 675, 635, 697))),
         (("0-1-3", "NO ARMOR: 1", "GREEN: -12%", "NON COMBAT -50%"), "0.43", "2")),
    ):
        title = " ".join(name for name, _ in names)
        items.append(element(role, "panel", title, hud.frame(image, frame, hud.DARK_OUTLINE), "painted-frame"))
        body = SHARED.spatial.measure_bounds(image, sprite, lambda px: px not in battle.PANEL_INK)
        items.append(element(role + "-sprite", "image", title, body, "painted-pixels", role))
        for index, (name, region) in enumerate(names):
            items.append(label(image, vision, f"{role}-name-{index}", region, ink, role, name))
        marks, strength, power = fields
        for index, value in enumerate(marks):
            identity = ("stats", "equipment", "morale", "modifier")[index]
            y = 586 + index * 14
            items.append(label(image, vision, f"{role}-{identity}", (x, y, x + 125, y + 14), battle.TEAL,
                               role, value))
        for identity, y, expected in (("strength", 642, strength), ("power", 656, power)):
            region = (x, y, x + 125, y + 14)
            palette = {battle.GOLD, (184, 192, 96)}
            paints = {color for _, color in image.crop(region).getcolors() or ()} & palette
            if len(paints) != 1:
                raise VisionError(f"Original Marine Detachment {role} {identity} ink differs")
            ink, = paints
            reading = label(image, vision, f"{role}-{identity}", region, ink, role, expected, compact=True)
            reading["label"] = f"{identity.upper()}: {reading['label']}"
            reading["bounds"] = bounds(image, region, {ink, battle.TEAL})
            items.append(reading)
        values[role] = {"strength": strength, "power": power}
    return {"odds": [120, 7], "entries": entries, "selected": focus, "combat_values": values,
            "locations": SHARED.trance.layout(image, items)}


def promotion_layout(image, state, vision, attacker):
    if state["modal"] != 1:
        raise VisionError("Original Marine Detachment promotion dialog is still closed")
    blue = (92, 124, 188)
    caption = label(image, vision, "caption", (399, 260, 621, 281), blue, "dialog", "SECURITY CHIEF")
    reports = [label(image, vision, f"report-{index}", (383, y, 850, y + 21), blue, "dialog")
               for index, y in enumerate((289, 311), 1)]
    message = " ".join(row["label"] for row in reports)
    if attacker.upper() not in message or not message.endswith("ACHIEVED GREEN STATUS."):
        raise VisionError("Original Marine Detachment promotion shows a different actor or rank")
    button = SHARED.empath.setup_label(vision, image, (490, 422, 532, 442))
    if button != "OK":
        raise VisionError("Original Marine Detachment promotion OK is unavailable")
    items = [
        element("dialog", "dialog", caption["label"], bounds(image, (168, 250, 856, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        element("illustration", "image", None, bounds(image, (175, 285, 381, 410), {(30, 53, 30)}),
                "painted-illustration-frame", "dialog"),
        caption, *reports,
        element("ok", "button", button, bounds(image, (175, 417, 853, 451), SHARED.spatial.CONTROL_FILL),
                "painted-control", "dialog"),
    ]
    return {"locations": SHARED.trance.layout(image, items)}


def page_layout(image, state, vision, phase):
    if state["modal"] != 1 or state["battle_view"]["hud_mode"] != 0:
        raise VisionError("Original Marine Detachment monument page has not settled")
    return {"locations": SHARED.trance.milestone_layout(image, vision, phase)}


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    prototype = config["attacker_prototype"]
    actor_name = NAME if prototype == MARINE else "Gun Foil"
    if (prototype not in (STOCK, MARINE)
            or [tuple(fixture[key]) for key in ("home", "water", "defender_tile", "defender_origin")]
            != [HOME, WATER, TARGET, HIVE_HOME]
            or fixture["defender_damage"] != 8 or fixture["added_relationship_flags"] != 24):
        raise ProtocolError("Original Marine Detachment encounter input differs")
    with ExitStack() as close:
        observer = SHARED.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = SHARED.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = combat.CaptureDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        source = source_fixture(driver.work / "game", fixture["gaian_added_technologies"])
        SHARED.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver, fixture)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        send(driver, (295, 524))
        SHARED.original.stable(driver, vision, directory / "workshop-done.png", 20, 1)
        if (SHARED.clean.full_world(driver) != opening["world"]
                or SHARED.trance.design_state(driver, False)[0] != designs):
            raise ProtocolError("Original Marine Detachment Workshop changed a world field or lost its design")
        preference = directory / "confirm-odds.png"
        SHARED.empath.preferences(driver, vision, preference)
        with vision.Image.open(preference) as frame:
            preferences = SHARED.preference_layout(frame, vision)
        if not any(row["role"] == "checkbox" and row["label"] == "CONFIRM ODDS BEFORE ATTACKING." and row["selected"]
                   for row in preferences["elements"]):
            raise ProtocolError("Original Marine Detachment combat confirmation checkbox is absent")
        prepared = stage(driver, opening["world"], fixture, prototype, designs)
        SHARED.original.seed_control(driver, fixture["reference_rng_seed"])
        trace = []

        def point(phase, expected, painter, morale, selection=(1, ATTACKER)):
            row = observe(driver, vision, directory, fixture, phase, expected, painter)
            if (row["energy"] != opening["energy"] or row["native_minerals"] != opening["native_minerals"]
                    or row["editor"] != opening["editor"] or row["selection"] != list(selection)
                    or [actor["value"] for actor in row["morale"]] != list(morale)):
                raise ProtocolError(f"Original Marine Detachment native guard differs at {phase}")
            trace.append(row)

        point("prepared", prepared, lambda im, st: map_layout(im, st, vision, HOME), (1, 1))
        send(driver, config["launch_key"])
        launched = deepcopy(prepared)
        launched["units"][ATTACKER].update(x=WATER[0], y=WATER[1], movement_spent=3)
        point("launch-contact", launched, lambda im, st: contact.contact_layout(im, st, vision, 0), (1, 1))
        send(driver, "Down")
        point("close-channel-focused", launched, lambda im, st: contact.contact_layout(im, st, vision, 1), (1, 1))
        send(driver, "Return")
        point("launch-settled", launched, lambda im, st: map_layout(im, st, vision, WATER, actor_name), (1, 1))

        send(driver, config["attack_key"])
        forecast = deepcopy(launched)
        forecast["units"][ATTACKER]["movement_spent"] = 6
        point("odds-open", forecast, lambda im, st: odds_layout(im, st, vision, 0, actor_name), (1, 1))
        send(driver, "Down")
        point("proceed-focused", forecast, lambda im, st: odds_layout(im, st, vision, 1, actor_name), (1, 1))
        send(driver, "Return")
        outcome = deepcopy(forecast)
        outcome["units"][ATTACKER]["damage"] = 1
        outcome["units"][DEFENDER]["damage"] = 10
        point("promotion", outcome, lambda im, st: promotion_layout(im, st, vision, actor_name), (2, 1))

        send(driver, (510, 432))
        removed = deepcopy(outcome)
        removed["units"].pop(DEFENDER)
        for actor in removed["units"][DEFENDER:]:
            actor["runtime_id"] -= 1
        for phase in ("milestone", "gallery"):
            point(phase, removed, lambda im, st: page_layout(im, st, vision, phase), (2,))
            send(driver, (925, 759))
        removed["units"][ATTACKER]["movement_spent"] = 15
        point("settled-map", removed, lambda im, st: map_layout(im, st, vision, TARGET), (2,), (0, -1))
        output = {"opening": opening, "designs": designs, "workshop": workshop,
                  "preferences": preferences, "trace": trace}
        metadata = dict(driver.metadata, **source, contract=case["algorithm"], adapter_sha256=fingerprint(),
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
        raise ProtocolError("Undeclared original Marine Detachment reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Marine Detachment runner metadata differs between cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Marine Detachment inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Marine Detachment trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
