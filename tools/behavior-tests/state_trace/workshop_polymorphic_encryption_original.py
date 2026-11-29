#!/usr/bin/env python3
"""Trace original Polymorphic Encryption and a field-unit Probe Team offer."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hurry_energy_original as treasury, probe_infiltration_original as probes
from state_trace import workshop_aaa_tracking_original as shared
from state_trace import workshop_blink_displacer_original as blink
from state_trace import workshop_carrier_deck_original as measured
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-polymorphic-encryption.json"
DOCUMENT = DIRECTORY / "design-workshop-polymorphic-encryption.md"
HOME, HIVE_HOME = (19, 67), (1, 3)
APPROACH, TARGET = (21, 67), (22, 68)
PROBE, SUBJECT, DESIGN, ENCRYPTION = 1, 2, 64, 4096
NAME = "Secure Scout Infantry"
ABILITY_LABEL = "POLYMORPHIC ENCRYPTION: X2 COST TO SUBVERT"


def fingerprint():
    digest = hashlib.sha256((blink.fingerprint() + probes.fingerprint() + treasury.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = shared.original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    original = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if original.count(marker) != 1:
        raise ProtocolError("Original Polymorphic Encryption requires the declared Gaian source line")
    gaia.write_bytes(original.replace(marker, b"TECH, Ecology, TECH, Algor, SOCIAL,"))
    fixture = probes.source_bonus(game, {"faction": "GAIANS", "faction_starting_unit_id": 6})
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(original).hexdigest(),
            "gaian_fixture_sha256": fixture}


def stage(driver, before, design, authored=None):
    world = before["world"]
    probe, subject = world["units"][PROBE], world["units"][SUBJECT]
    if (world["turn"] != 1 or len(world["units"]) != 8 or len(world["bases"]) != 7
            or (probe["runtime_id"], probe["owner"], probe["prototype_id"], probe["x"], probe["y"]) != (PROBE, 1, 6, *HOME)
            or (subject["runtime_id"], subject["owner"], subject["prototype_id"], subject["x"], subject["y"],
                subject["movement_spent"], subject["damage"]) != (SUBJECT, 2, 2, *HIVE_HOME, 0, 0)
            or any((row["x"], row["y"]) in (APPROACH, TARGET) for row in world["units"] + world["bases"])
            or design != 2 and (not authored or design != authored["slot"] or authored["ability_flags"] != ENCRYPTION)):
        raise ProtocolError("Original Polymorphic Encryption requires its declared starting Probe Team and isolated Scout")
    expected = deepcopy(world)
    memory = shared.original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        table = memory.image_word(shared.tiles.MAP_TILE_POINTER)

        def address(x, y):
            return table + shared.tiles.MAP_RECORD_BYTES * (y * (world["map"]["width"] // 2) + x // 2)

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
                    raise ProtocolError("Original Polymorphic Encryption fixture could not suspend the game")

                def put(offset, value):
                    if os.pwrite(writable.fileno(), value, offset) != len(value) or memory.read(offset, len(value)) != value:
                        raise ProtocolError("Original Polymorphic Encryption fixture failed exact readback")

                source, destination = address(*HIVE_HOME), address(*TARGET)
                source_items, target_items = memory.word(source + 8), memory.word(destination + 8)
                cell = memory.read(destination, 12)
                unit = memory.address(shared.units.UNIT_TABLE + SUBJECT * shared.units.UNIT_STRIDE)
                if (cell[0] >> 5 != 3 or not cell[4] & 2 or source_items & 3 != 3 or target_items & 3
                        or memory.read(unit + 48, 4) != b"\xff" * 4):
                    raise ProtocolError("Original Polymorphic Encryption target location or Scout stack differs")
                put(source + 8, struct.pack("<I", source_items & ~shared.tiles.VEHICLE_PRESENT))
                put(destination + 8, struct.pack("<I", target_items | shared.tiles.VEHICLE_PRESENT))
                put(destination + 2, bytes([(cell[2] & 0xF0) | subject["owner"]]))
                put(unit, struct.pack("<hh", *TARGET))
                expected["units"][SUBJECT].update(x=TARGET[0], y=TARGET[1])
                if design != 2:
                    put(unit + 10, struct.pack("<h", design))
                    expected["units"][SUBJECT].update(prototype_id=design, prototype_name=authored["name"])
                relationships = shared.combat.relations(memory)
                for owner, peer in ((1, 2), (2, 1)):
                    relationships[owner, peer] |= 24
                    put(shared.combat.relation_address(memory, owner, peer), struct.pack("<I", relationships[owner, peer]))
                if shared.combat.relations(memory) != relationships:
                    raise ProtocolError("Original Polymorphic Encryption fixture changed another relationship")
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    actual = shared.clean.native(driver)
    if actual["world"] != expected or actual["energy"] != before["energy"]:
        raise ProtocolError("Original Polymorphic Encryption fixture changed another observed world field")
    return actual


def fund(driver, new_credits):
    memory = shared.original.NativeMemory(driver)
    try:
        address = memory.address(treasury.FACTION_ENERGY + treasury.FACTION_STRIDE)
        before = memory.word(address)
        if before != 11 or new_credits != 500:
            raise ProtocolError("Original Polymorphic Encryption declared player treasury differs")
        expected = struct.pack("<I", new_credits)
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            if os.pwrite(writable.fileno(), expected, address) != 4 or memory.read(address, 4) != expected:
                raise ProtocolError("Original Polymorphic Encryption treasury failed exactly verified readback")
    finally:
        memory.close()


def author(driver, vision, directory, controls):
    trace = []
    stages = ("open-workshop", "open-ability-picker", "focus-encryption", "choose-encryption", "apply")
    for phase, control in zip(stages, controls, strict=True):
        if isinstance(control, str):
            shared.keys.raw_key(driver, control)
        else:
            driver.click(*control)
        shared.pointer.move(driver, [20, 20])
        frame = directory / f"{phase}.png"

        def read(source):
            image = source.convert("RGB")
            designs, draft = shared.trance.design_state(driver, True)
            if ((draft["slot"], draft["ability_flags"]) != (DESIGN, ENCRYPTION if phase in stages[-2:] else 0)
                    or tuple(draft[key] for key in shared.trance.COMPONENTS) != (0, 0, 0, 1)
                    or [row["name"] for row in designs] != ([NAME] if phase == "apply" else [])):
                raise VisionError("Original Polymorphic Encryption draft or retained design has not settled")
            if phase in ("open-ability-picker", "focus-encryption"):
                items = shared.eligibility.ability_picker(image, vision.vision)
                options = [row for row in items if row["role"] == "option"]
                if len(options) != 2:
                    raise VisionError("Original Polymorphic Encryption Workshop has an unexpected row count")
                encrypted = next(row for row in items if row["id"] == "option-1-label")
                for item in (options[1], encrypted):
                    if item["label"] == "POLYMORPHIE ENCRYPTION: X2 COST TO SUBVERT":
                        item["label"] = ABILITY_LABEL
                if ([row["label"] for row in options] != ["NO SPECIAL ABILITY", ABILITY_LABEL]
                        or [row["row"] for row in options if row["selected"]] != [int(phase == "focus-encryption")]):
                    raise VisionError("Original Polymorphic Encryption Workshop choices or focus differ")
                render = None
            else:
                items, render = measured.workshop_layout(driver, frame, image, vision)
            return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": shared.trance.layout(image, items)}

        trace.append(vision.wait(driver, read, frame, 25))
    committed, = trace[-1]["designs"]
    if committed["stored_cost"] != 1 or not committed["prototyped"] or committed["obsolete_for_player"]:
        raise ProtocolError("Original Polymorphic Encryption committed row differs")
    return trace, committed


def native(driver):
    state = shared.clean.native(driver)
    world = state["world"]
    memory = shared.original.NativeMemory(driver)
    try:
        selection = [memory.image_word(offset, signed=True)
                     for offset in (shared.hud.production.MAP_MODE, shared.hud.production.MAP_SELECTION)]
        relationships = shared.combat.relations(memory)
        actors = []
        for slot in (PROBE, SUBJECT):
            address = shared.units.UNIT_TABLE + slot * shared.units.UNIT_STRIDE
            record = memory.read(memory.address(address), shared.units.UNIT_STRIDE)
            actors.append({"slot": slot, "morale": record[36], "mask": record[39], "probe_actions": record[44],
                           "linked_slots": list(struct.unpack_from("<hh", record, 48))})
    finally:
        memory.close()
    tiles = shared.tiles.tiles_at_checkpoint(driver, world["map"])
    places = [dict(zip(tiles["tile_columns"], cells, strict=True))
              for cells in tiles["tiles"] if tuple(cells[1:3]) in (HOME, HIVE_HOME, APPROACH, TARGET)]
    return dict(state, selection=selection, relations=[relationships[1, 2], relationships[2, 1]],
                observed_actors=actors, tiles=places, battle_view=shared.battle.native_presentation(driver))


def observe(driver, vision, directory, phase, expected, painter):
    frame = directory / f"{phase}.png"
    previous, error = None, None
    deadline = time.monotonic() + 32
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver)
            if state["world"] != expected:
                raise VisionError("Original Polymorphic Encryption all-player state has not settled")
            with vision.Image.open(frame) as source:
                rendered = painter(source.convert("RGB"), state)
            result = {"phase": phase, **state, **rendered}
            if result == previous:
                return result
            previous = result
        except (ProtocolError, VisionError) as failure:
            previous, error = None, failure
        time.sleep(.25)
    raise VisionError(f"Original Polymorphic Encryption checkpoint {phase} did not settle: {error}")


def field_offer(image, state, vision, focus):
    if state["modal"] != 1 or state["selection"] != [1, PROBE]:
        raise VisionError("Original field Probe Team offer is not active")
    ocr = vision.vision
    blue = (92, 124, 188)
    title = shared.research.glyph(image, ocr, "subvert-title", (373, 257, 650, 283), blue, "subvert-dialog")
    items = [
        element("subvert-dialog", "dialog", title["label"], bounds(image, (155, 252, 868, 549), {(73, 108, 61)}),
                "painted-outline"), title,
    ]
    lines = []
    for index, box in enumerate(((180, 287, 841, 309), (180, 310, 841, 332))):
        label = text(image, box, blue, ocr)
        lines.append(label)
        items.append(element(f"subvert-message-{index}", "text", label, bounds(image, box, {blue}),
                             "glyph-pixels", "subvert-dialog"))
    description = " ".join(lines)
    price = re.search(r"THE SECURITY INTERLOCKS WILL BE ([0-9]+)[.]$", description)
    unit = state["world"]["units"][SUBJECT]["prototype_name"].upper()
    if (title["label"] != "OPERATIONS DIRECTOR" or price is None
            or f"SUBVERT AND CAPTURE THIS {unit} UNIT" not in description):
        raise VisionError(f"Original field Probe Team description differs: {description}")
    cost = int(price.group(1))
    choices = []
    for index, expected in enumerate(("ABORT MISSION.", f"EXPEND {cost} CREDITS.",
                                      f"SPEND {cost} AND ATTEMPT UNTRACEABLE CAPTURE.")):
        y = 340 + index * 22
        box = (185, y + 1, 725, y + 18)
        label = text(image, box, (0, 0, 0), ocr)
        active = image.getpixel((815, y + 7)) in shared.eligibility.aircraft.abilities.SELECTED_FILL
        chances = [int(n) for n in re.findall(r"([0-9]+)%", label)]
        if not label.startswith(expected) or chances != ([], [100, 50], [50, 0])[index] or active != (index == focus):
            raise VisionError(f"Original field Probe Team option text, odds or focus differs: {label}")
        choice = f"subvert-option-{index}"
        items.extend((
            element(choice, "option", label, bounds(image, (180, y, 841, y + 20), shared.spatial.CONTROL_FILL),
                    "painted-control", "subvert-dialog", selected=active),
            element(choice + "-label", "text", label, bounds(image, box, {(0, 0, 0)}), "glyph-pixels", choice),
        ))
        choices.append({"label": label, "chances": chances})
    for item in shared.SPECIAL.buttons(image, ocr, (("subvert-ok", (180, 411, 840, 436), (488, 413, 535, 433)),)):
        if item["label"] != "OK":
            raise VisionError("Original field Probe Team offer has no OK button")
        items.append(dict(item, parent="subvert-dialog") if item["role"] == "button" else item)
    return {"cost": cost, "focus": focus, "choices": choices, "locations": shared.trance.layout(image, items)}


def map_layout(image, state, vision, phase, encrypted):
    captured = phase == "captured"
    active = SUBJECT if captured else PROBE
    if state["modal"] != 0 or state["selection"] != [1, active]:
        raise VisionError("Original field Probe Team map does not show the declared active actor")
    hud, ocr = shared.hud, vision.vision
    green = hud.GREEN_TEXT
    items = measured.surface(image, state, vision)
    if captured and encrypted:
        fields = (
            ("unit-name", (8, 636, 133, 654), "SECURE SCOUT"),
            ("unit-name-continuation", (8, 653, 133, 669), "INFANTRY"),
            ("unit-stats", (8, 667, 133, 683), "(1-1-1, SECURE)"),
            ("unit-home", (8, 695, 132, 710), "GAIA'S LANDING"),
            ("unit-movement", (8, 710, 132, 725), "MOVES: 1"),
        )
    else:
        fields = (
            ("unit-name", (8, 636, 133, 654), "SCOUT PATROL" if captured else "PROBE TEAM"),
            ("unit-stats", (8, 653, 133, 669), "(1-1-1)" if captured else "(0-1-2)"),
            ("unit-home", (8, 681, 132, 696), "GAIA'S LANDING" if captured else "INDEPENDENT"),
            ("unit-movement", (8, 695, 132, 709), "MOVES: 2" if phase == "selected-probe" else "MOVES: 1"),
        )
    for identity, box, expected in fields:
        label = text(image, box, green, ocr)
        if expected == "PROBE TEAM" and label == "PROHE TEAM":
            label = expected
        if label != expected:
            raise VisionError(f"Original field Probe Team actor expected {expected}, read {label}")
        items.append(element(identity, "text", label, bounds(image, box, {green}), "glyph-pixels", "map-unit-pane"))
    actor = state["world"]["units"][active]
    tile = (180, 673, 241, 698)
    location = text(image, tile, green, ocr, compact=True)
    if location != f"({actor['x']},{actor['y']})":
        raise VisionError(f"Original field Probe Team map coordinate differs: {location}")
    items.append(element("tile-coordinates", "text", location, bounds(image, tile, {green}), "glyph-pixels",
                         "map-tile-pane"))
    energy_region, teal = (785, 741, 901, 757), shared.battle.TEAL
    energy = text(image, energy_region, teal, ocr).replace("ENEROY:", "ENERGY:")
    if energy != f"ENERGY: {state['energy']['1']}":
        raise VisionError(f"Original field Probe Team painted treasury differs: {energy}")
    items.append(element("treasury", "text", energy, bounds(image, energy_region, {teal}), "glyph-pixels"))
    if captured:
        for i, expected in enumerate(("1-1-1", "0-1-2")):
            left = 143 + i * 66
            scope = (left + 4, 741, left + 63, 757)
            label = text(image, scope, (235, 235, 235), ocr)
            if label != expected:
                raise VisionError(f"Original field Probe Team captured stack expected {expected}, read {label}")
            items.append(element(f"stack-stat-{i}", "text", label, bounds(image, scope, {(235, 235, 235)}), "glyph-pixels"))
    return {"locations": shared.trance.layout(image, items)}


def capture(args, case, directory):
    config = case["input"]
    fixture = config["fixture"]
    variant = config["target_prototype"] == DESIGN
    if (tuple(fixture["home"]) != HOME or tuple(fixture["approach"]) != APPROACH or tuple(fixture["target"]) != TARGET
            or fixture["gaian_added_technology"] != "Algor" or fixture["starting_probe_template"] != 6):
        raise ProtocolError("Original Polymorphic Encryption source and encounter input differs")
    with ExitStack() as close:
        observer = shared.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = shared.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = shared.original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game")
        shared.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver)
        workshop, committed = author(driver, vision, directory, config["workshop_controls"])
        driver.click(295, 524)
        shared.pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / "done.png", 20, 1)
        if shared.clean.full_world(driver) != opening["world"] or shared.trance.design_state(driver, False)[0] != [committed]:
            raise ProtocolError("Original Polymorphic Encryption Workshop changed map state or lost the committed design")
        staged = stage(driver, opening, config["target_prototype"], committed)
        fund(driver, fixture["gaian_probe_treasury"])
        shared.original.seed_control(driver, fixture["reference_rng_seed"])

        trace = []

        def point(phase, expected, painter, debit=0):
            row = observe(driver, vision, directory, phase, expected, painter)
            wanted_credits = dict(opening["energy"], **{"1": fixture["gaian_probe_treasury"] - debit})
            if (row["energy"] != wanted_credits or row["native_minerals"] != opening["native_minerals"]
                    or row["editor"] != opening["editor"]):
                raise ProtocolError(f"Original field Probe Team changed another faction or city field at {phase}")
            trace.append(row)
            return row

        world = staged["world"]
        shared.original.transport.queued_tab(driver)
        shared.pointer.move(driver, [20, 20])
        point("selected-probe", world, lambda im, state: map_layout(im, state, vision, "selected-probe", False))
        shared.keys.raw_key(driver, config["approach_move"])
        shared.pointer.move(driver, [20, 20])
        approached = deepcopy(world)
        approached["units"][PROBE].update(x=APPROACH[0], y=APPROACH[1], movement_spent=3)
        point("first-contact", approached, lambda im, state: blink.contact_layout(im, state, vision, 0))
        driver.click(300, 446)
        shared.pointer.move(driver, [20, 20])
        point("close-contact-focused", approached, lambda im, state: blink.contact_layout(im, state, vision, 1))
        driver.click(510, 498)
        shared.pointer.move(driver, [20, 20])
        point("ready-to-probe", approached, lambda im, state: map_layout(im, state, vision, "ready-to-probe", False))
        shared.keys.raw_key(driver, config["field_move"])
        shared.pointer.move(driver, [20, 20])
        initial = point("field-offer", approached, lambda im, state: field_offer(im, state, vision, 0))
        cost = initial["cost"]
        if cost != (14 if variant else 7):
            raise ProtocolError("Original field Probe Team quote differs from the matched stock and Secure offers")
        shared.keys.raw_key(driver, "Return")
        shared.pointer.move(driver, [20, 20])
        point("abort-preserves-actors", approached, lambda im, state: map_layout(im, state, vision, "aborted", False))
        shared.keys.raw_key(driver, config["field_move"])
        shared.pointer.move(driver, [20, 20])
        reopened = point("reopened-offer", approached, lambda im, state: field_offer(im, state, vision, 0))
        shared.keys.raw_key(driver, "Down")
        spending = point("expend-focused", approached, lambda im, state: field_offer(im, state, vision, 1))
        if any(row["cost"] != cost or row["choices"] != initial["choices"] for row in (reopened, spending)):
            raise ProtocolError("Original field Probe Team quote changed before choosing Expend")
        shared.keys.raw_key(driver, "Return")
        shared.pointer.move(driver, [20, 20])
        resolved = deepcopy(approached)
        resolved["units"][PROBE].update(x=TARGET[0], y=TARGET[1], movement_spent=6)
        resolved["units"][SUBJECT].update(owner=1, home_base_id=0)
        point("captured-scout", resolved, lambda im, state: map_layout(im, state, vision, "captured", variant), debit=cost)

        output = {"opening": opening, "workshop": workshop, "committed": committed, "trace": trace}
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
        raise ProtocolError("Undeclared original Polymorphic Encryption reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Polymorphic Encryption runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Polymorphic Encryption source changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Polymorphic Encryption trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
