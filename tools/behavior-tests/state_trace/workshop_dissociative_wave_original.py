#!/usr/bin/env python3
"""Trace an original Wave Rover against the same Comm Jammer Scout."""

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
from state_trace import workshop_aaa_tracking_original as shared
from state_trace import workshop_comm_jammer_original as jammer
from state_trace import workshop_blink_displacer_original as blink
from state_trace import workshop_carrier_deck_original as measured
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-dissociative-wave.json"
DOCUMENT = DIRECTORY / "design-workshop-dissociative-wave.md"
HOME, TARGET = (19, 67), (20, 68)
STOCK, JAMMER_DESIGN, WAVE_DESIGN = 64, 65, 66
ATTACKER, DEFENDER = 0, 1
WAVE, ECM = 1 << 25, 1 << 9
TECHNOLOGIES = ["Mobile", "Subat", "CentPsi"]
STOCK_NAME, JAMMER_NAME, WAVE_NAME = "Scout Rover", "ECM Scout Infantry", "Wave Scout Rover"
CHOICES = ("NO SPECIAL ABILITY", "COMM JAMMER: +50% VS. FAST UNITS", "DISSOCIATIVE WAVE: FIZZLES SPECIAL ABILITIES")


def fingerprint():
    digest = hashlib.sha256((jammer.fingerprint() + blink.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, technologies):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = shared.original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    original = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if original.count(marker) != 1 or technologies != TECHNOLOGIES:
        raise ProtocolError("Original Wave fixture needs its declared Gaian starting technology source")
    changed = original.replace(marker, b"TECH, Ecology, TECH, Mobile, TECH, Subat, TECH, CentPsi, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(original).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def stage(driver, world, fixture, attacker_design, roster):
    by_slot = {row["slot"]: row for row in roster}
    attacker = by_slot.get(attacker_design)
    defenders = [row for row in roster if row["ability_flags"] == ECM]
    fields = shared.trance.COMPONENTS
    start = world["units"][ATTACKER]
    if (not attacker or len(defenders) != 1 or (start["owner"], start["prototype_id"], start["x"], start["y"],
                                               start["movement_spent"]) != (1, STOCK, *HOME, 0)
            or tuple(attacker[key] for key in fields) != (1, 0, 0, 1)
            or tuple(defenders[0][key] for key in fields) != (0, 0, 0, 1)
            or attacker["ability_flags"] != (0 if attacker_design == STOCK else WAVE)):
        raise ProtocolError("Original Wave fixture requires matched Rover designs and one authored Comm Jammer Scout")
    defender, = defenders
    prepared = shared.amphib.prepare_defender(driver, world, fixture)
    expected = deepcopy(prepared)
    memory = shared.original.NativeMemory(driver)
    try:
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            for actor, design in ((ATTACKER, attacker), (DEFENDER, defender)):
                at = memory.address(shared.units.UNIT_TABLE + actor * shared.units.UNIT_STRIDE + 10)
                before = struct.pack("<h", expected["units"][actor]["prototype_id"])
                value = struct.pack("<h", design["slot"])
                if memory.read(at, 2) != before:
                    raise ProtocolError("Original Wave fixture active prototype pointer differs")
                if before != value:
                    if os.pwrite(writable.fileno(), value, at) != 2 or memory.read(at, 2) != value:
                        raise ProtocolError("Original Wave fixture prototype binding failed exact readback")
                    expected["units"][actor].update(prototype_id=design["slot"], prototype_name=design["name"])
    finally:
        memory.close()
    actual = shared.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Wave fixture changed another observed world field")
    return actual


def workshop_picker(image, vision, focus):
    ocr = vision.vision
    skin = shared.SPECIAL
    items = shared.eligibility.ability_picker(image, ocr)
    rows = [item for item in items if item["role"] == "option"]
    if len(rows) != 3 or [row["row"] for row in rows if row["selected"]] != [focus]:
        raise VisionError("Original Wave Workshop ability picker row count or focus differs")
    top, bottom = rows[1]["bounds"][1::2]
    glyph = shared.research.glyph(image, ocr, "option-1-label", (214, top + 1, 520, bottom),
                                  skin.BLACK, "option-1")
    price = shared.research.glyph(image, ocr, "option-1-cost", (628, top + 1, 810, bottom),
                                  skin.BLACK, "option-1")
    if glyph["label"] != CHOICES[1] or price["label"] != "COST: 1 (ATTACK/DEFENSE)":
        raise VisionError("Original Wave Workshop Comm Jammer label or price differs")
    rows[1]["label"] = glyph["label"]
    if [row["label"] for row in rows] != list(CHOICES):
        raise VisionError("Original Wave Workshop ability descriptions differ")
    items = [item for item in items if item["id"] not in ("option-1-label", "option-1-cost")]
    return items + [glyph, price]


def author(driver, vision, directory, controls):
    steps = (
        ("open-workshop", JAMMER_DESIGN, 0, ECM, 1, None),
        ("open-ecm-picker", JAMMER_DESIGN, 0, ECM, 1, 0),
        ("clear-ecm", JAMMER_DESIGN, 0, 0, 1, None),
        ("reopen-ecm-picker", JAMMER_DESIGN, 0, 0, 1, 0),
        ("focus-ecm", JAMMER_DESIGN, 0, 0, 1, 1),
        ("choose-ecm", JAMMER_DESIGN, 0, ECM, 1, None),
        ("apply-ecm", JAMMER_DESIGN, 0, ECM, 2, None),
        ("select-stock-rover", STOCK, 1, 0, 2, None),
        ("open-wave-picker", STOCK, 1, 0, 2, 0),
        ("focus-ecm-for-rover", STOCK, 1, 0, 2, 1),
        ("focus-wave", STOCK, 1, 0, 2, 2),
        ("choose-wave", WAVE_DESIGN, 1, WAVE, 2, None),
        ("apply-wave", WAVE_DESIGN, 1, WAVE, 3, None),
    )
    expected_roster = [(STOCK, STOCK_NAME, 0), (JAMMER_DESIGN, JAMMER_NAME, ECM), (WAVE_DESIGN, WAVE_NAME, WAVE)]
    trace = []
    for step, control in zip(steps, controls, strict=True):
        phase, slot, chassis, flags, count, focus = step
        if isinstance(control, str):
            shared.keys.raw_key(driver, control)
        else:
            driver.click(*control)
        shared.pointer.move(driver, [20, 20])
        frame = directory / f"{phase}.png"
        diagnostic = None

        def read(source):
            nonlocal diagnostic
            image = source.convert("RGB")
            try:
                designs, draft = shared.trance.design_state(driver, True)
                if ((draft["slot"], draft["ability_flags"]) != (slot, flags)
                        or tuple(draft[key] for key in shared.trance.COMPONENTS) != (chassis, 0, 0, 1)
                        or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != expected_roster[:count]):
                    raise VisionError("Original Wave Workshop draft or retained roster differs")
                if focus is None:
                    items, render = measured.workshop_layout(driver, frame, image, vision)
                else:
                    items, render = workshop_picker(image, vision, focus), None
                return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                        "locations": shared.trance.layout(image, items)}
            except VisionError as error:
                diagnostic = error
                raise

        try:
            trace.append(vision.wait(driver, read, frame, 25))
        except (VisionError, ProtocolError) as error:
            raise VisionError(f"Original Wave Workshop phase {phase} failed: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


def native(driver, fixture):
    result = shared.native(driver, fixture)
    memory = shared.original.NativeMemory(driver)
    try:
        attacker_morale = memory.read(memory.address(shared.units.UNIT_TABLE + ATTACKER * shared.units.UNIT_STRIDE + 36), 1)[0]
    finally:
        memory.close()
    result["morale"] = [row for row in result["morale"] if row["slot"] != ATTACKER]
    result["morale"].append({"slot": ATTACKER, "value": attacker_morale})
    result["morale"].sort(key=lambda role: role["slot"])
    return result


def observe(driver, vision, directory, fixture, phase, expected, painter):
    frame = directory / f"{phase}.png"
    previous, error = None, None
    deadline = time.monotonic() + 32
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver, fixture)
            if state["world"] != expected or state["selection"] != [1, ATTACKER]:
                raise VisionError("Original Wave expected all-player state has not settled")
            with vision.Image.open(frame) as source:
                rendered = painter(source.convert("RGB"), state)
            result = {"phase": phase, **state, **rendered}
            if result == previous:
                return result
            previous = result
        except (ProtocolError, VisionError) as failure:
            previous, error = None, failure
        time.sleep(.25)
    raise VisionError(f"Original Wave checkpoint {phase} did not settle: {error}")


def battle_layout(image, state, vision, focus, wave):
    seen = shared.odds_dialog(vision, image)
    if seen["selected"] != focus or state["battle_view"]["hud_mode"] != 10 or state["modal"] != 1:
        raise VisionError("Original Wave combat preview or choice focus has not settled")
    ocr, battle = vision.vision, shared.battle
    items = seen["locations"]["elements"]
    for identity, name, panel, portrait, ink, labels in (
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
        for i, (label, scope) in enumerate(labels):
            glyph = shared.research.glyph(image, ocr, f"{identity}-label-{i}", scope, ink, identity)
            if glyph["label"] != label:
                raise VisionError(f"Original Wave combat faction differs: {glyph['label']}")
            items.append(glyph)
    left_names = ((("WAVE SCOUT", (277, 653, 383, 674)), ("ROVER", (276, 676, 383, 697))) if wave
                  else (("SCOUT ROVER", (277, 653, 383, 674)),))
    values = {}
    for role, name, panel, sprite, ink, labels, x, stats, weapon, modifier in (
        ("attacker", WAVE_NAME if wave else STOCK_NAME, (263, 578, 512, 748), (303, 586, 375, 653),
         battle.GAIAN, left_names, 386, "1-1-2", "HAND WEAPONS: 1", "MOBILE IN OPEN +25%"),
        ("defender", JAMMER_NAME, (512, 578, 762, 748), (552, 586, 613, 655), battle.BLUE,
         (("HIVE ECM SCOUT", (515, 653, 632, 675)), ("INFANTRY", (541, 675, 609, 695))),
         633, "1-1+-1", "NO ARMOR: 1", None if wave else "JAMMER +50%"),
    ):
        items.extend((
            element(role, "panel", name, shared.hud.frame(image, panel, shared.hud.DARK_OUTLINE), "painted-frame"),
            element(role + "-sprite", "image", name,
                    shared.spatial.measure_bounds(image, sprite, lambda px: px not in battle.PANEL_INK),
                    "painted-pixels", role),
        ))
        for i, (label, scope) in enumerate(labels):
            name_text = text(image, scope, ink, ocr)
            if name_text != label:
                raise VisionError(f"Original Wave combat name differs: {name_text}")
            items.append(element(f"{role}-name-{i}", "text", label, bounds(image, scope, {ink}), "glyph-pixels", role))
        for y, label in ((586, stats), (600, weapon),
                         (614, "VERY GREEN (+): -25%" if role == "attacker" else "GREEN: -12%")):
            scope = (x, y, x + 124, y + 14)
            read = text(image, scope, battle.TEAL, ocr)
            if read != label:
                raise VisionError(f"Original Wave expected {label}, read {read}")
            items.append(element(f"{role}-line-{y}", "text", read, bounds(image, scope, {battle.TEAL}),
                                 "glyph-pixels", role))
        if modifier:
            scope = (x, 642, x + 124, 656) if role == "attacker" else (x, 628, x + 124, 642)
            read = text(image, scope, battle.TEAL, ocr)
            if read != modifier:
                raise VisionError(f"Original Wave combat modifier differs: {read}")
            items.append(element(f"{role}-modifier", "text", read, bounds(image, scope, {battle.TEAL}),
                                 "glyph-pixels", role))
        values[role] = {}
        top = 656 if role == "attacker" else 628 if wave else 642
        for field, y in (("strength", top), ("power", top + 14)):
            scope = (x, y, x + 124, y + 14)
            palette = {battle.GOLD, (184, 192, 96)}
            inks = {color for _, color in image.crop(scope).getcolors() or ()} & palette
            if len(inks) != 1:
                raise VisionError(f"Original Wave combat {role} {field} ink differs")
            gold, = inks
            value = text(image, scope, gold, ocr, compact=True)
            values[role][field] = value
            items.append(element(f"{role}-{field}", "text", f"{field.upper()}: {value}",
                                 bounds(image, scope, inks | {battle.TEAL}), "glyph-pixels", role))
    expected = {"attacker": {"strength": "1.87", "power": "10"},
                "defender": {"strength": "0.87" if wave else "1.31", "power": "10"}}
    if values != expected or seen["odds"] != ([15, 7] if wave else [10, 7]):
        raise VisionError(f"Original Wave combat values differ: {values}, {seen['odds']}")
    return dict(seen, combat_values=values)


def map_layout(image, state, vision, phase, wave):
    if state["modal"] != 0 or state["battle_view"]["hud_mode"] != 0:
        raise VisionError("Original Wave map is still modal")
    items = measured.surface(image, state, vision)
    ocr, green = vision.vision, shared.hud.GREEN_TEXT
    display_wave = wave and phase != "prepared"
    fields = (
        ("unit-name", (8, 636, 133, 653), WAVE_NAME.upper() if display_wave else STOCK_NAME.upper()),
        ("unit-stats", (8, 653, 133, 668), "(1-1-2, WAVE)" if display_wave else "(1-1-2)"),
        ("unit-movement", (8, 694, 132, 709), "MOVES: 2"),
        ("unit-order", (8, 709, 132, 724), "NO ORDERS"),
    )
    for identity, scope, expected in fields if phase != "prepared" else ():
        read = text(image, scope, green, ocr)
        if read != expected:
            raise VisionError(f"Original Wave map actor expected {expected}, read {read}")
        items.append(element(identity, "text", read, bounds(image, scope, {green}), "glyph-pixels", "map-unit-pane"))
    tile = (180, 673, 241, 698)
    xy = text(image, tile, green, ocr, compact=True)
    if xy != "(19,67)":
        raise VisionError("Original Wave map actor is outside the declared home square")
    items.append(element("tile-coordinates", "text", xy, bounds(image, tile, {green}), "glyph-pixels", "map-tile-pane"))
    if phase == "spotted":
        items.extend(shared.spotted(image, vision, JAMMER_NAME)["locations"]["elements"])
    if phase in ("spotted", "settled"):
        items.append(element("rival-badge", "image", "Hive Scout badge",
                             bounds(image, (541, 285, 570, 323), {(0, 0, 255)}), "painted-pixels"))
    return {"locations": shared.trance.layout(image, items)}


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    variant = config["attacker_prototype"] == WAVE_DESIGN
    with ExitStack() as close:
        observer = shared.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = shared.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = shared.original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture["gaian_added_technologies"])
        shared.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver, fixture)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        driver.click(295, 524)
        shared.pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / "done.png", 20, 1)
        if shared.clean.full_world(driver) != opening["world"] or shared.trance.design_state(driver, False)[0] != designs:
            raise ProtocolError("Original Wave Workshop changed a world field or lost an authored design")
        prefs = directory / "confirm-odds.png"
        shared.empath.preferences(driver, vision, prefs)
        with vision.Image.open(prefs) as frame:
            preferences = shared.preference_layout(frame, vision)
        if not any(row["role"] == "checkbox" and row["label"] == "CONFIRM ODDS BEFORE ATTACKING." and row["selected"]
                   for row in preferences["elements"]):
            raise ProtocolError("Original Wave combat confirmation checkbox is not set")
        world = stage(driver, opening["world"], fixture, config["attacker_prototype"], designs)
        shared.original.seed_control(driver, fixture["reference_rng_seed"])
        trace = []

        def point(phase, expected, painter):
            row = observe(driver, vision, directory, fixture, phase, expected, painter)
            if (row["energy"] != opening["energy"] or row["native_minerals"] != opening["native_minerals"]
                    or row["editor"] != opening["editor"]):
                raise ProtocolError(f"Original Wave changed another faction or city field at {phase}")
            trace.append(row)

        point("prepared", world, lambda im, state: map_layout(im, state, vision, "prepared", variant))
        shared.keys.raw_key(driver, config["attack_key"])
        shared.pointer.move(driver, [20, 20])
        point("spotted", world, lambda im, state: map_layout(im, state, vision, "spotted", variant))

        def cleared(image):
            try:
                shared.spotted(image, vision, JAMMER_NAME)
            except VisionError:
                return True
            raise VisionError("Original Wave spotting footer is still visible")

        vision.wait(driver, cleared, directory / "spotting-cleared.png", 25)
        shared.keys.raw_key(driver, config["attack_key"])
        shared.pointer.move(driver, [20, 20])
        charging = deepcopy(world)
        charging["units"][ATTACKER]["movement_spent"] = 3
        point("odds-open", charging, lambda im, state: battle_layout(im, state, vision, 0, variant))
        shared.keys.raw_key(driver, "Down")
        point("proceed-focused", charging, lambda im, state: battle_layout(im, state, vision, 1, variant))
        shared.keys.raw_key(driver, "Up")
        point("cancel-focused", charging, lambda im, state: battle_layout(im, state, vision, 0, variant))
        shared.keys.raw_key(driver, "Return")
        shared.pointer.move(driver, [20, 20])
        point("cancelled-contact", world, lambda im, state: blink.contact_layout(im, state, vision, 0))
        driver.click(300, 446)
        shared.pointer.move(driver, [20, 20])
        point("close-contact-focused", world, lambda im, state: blink.contact_layout(im, state, vision, 1))
        driver.click(510, 498)
        shared.pointer.move(driver, [20, 20])
        point("settled-map", world, lambda im, state: map_layout(im, state, vision, "settled", variant))
        output = {"opening": opening, "designs": designs, "workshop": workshop, "preferences": preferences,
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
        raise ProtocolError("Undeclared original Wave reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Wave runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Wave inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Wave trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
