#!/usr/bin/env python3
"""Trace original Soporific Gas Pods against the same fielded stock Scout."""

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
from state_trace import workshop_carrier_deck_original as measured
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-soporific-gas.json"
DOCUMENT = DIRECTORY / "design-workshop-soporific-gas.md"
HOME, TARGET = (19, 67), (20, 68)
ATTACKER, DEFENDER, GAS = 0, 1, 1 << 24
TECHNOLOGIES = ["Bioadap"]
DESIGN, NAME = 65, "Gas Scout Infantry"
ABILITY_LABEL = "SOPORIFIC GAS PODS: -2 ENEMY MORALE VS. NON-NATIVE"


def fingerprint():
    digest = hashlib.sha256(measured.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class CaptureDriver(shared.original.transport.base.ContextDriver):
    def snapshot(self, path):
        try:
            super().snapshot(path)
        except subprocess.TimeoutExpired:
            # Read a new frame after a stalled display read. The original input
            # was already sent and is never repeated here.
            super().snapshot(path)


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
        raise ProtocolError("Original Soporific Gas fixture needs its declared starting technology")
    changed = original.replace(marker, b"TECH, Ecology, TECH, Bioadap, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(original).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def stage(driver, world, fixture, prototype, roster):
    actor = world["units"][ATTACKER]
    if (actor["owner"], actor["x"], actor["y"], actor["movement_spent"], actor["damage"]) != (1, *HOME, 0, 0):
        raise ProtocolError("Original Soporific Gas fixture needs the opening attacker")
    if prototype != 2:
        design, = [row for row in roster if row["slot"] == prototype and row["ability_flags"] == GAS]
        if tuple(design[field] for field in shared.trance.COMPONENTS) != (0, 0, 0, 1):
            raise ProtocolError("Original Soporific Gas design must match the stock Scout recipe")
    else:
        design = {"slot": 2, "name": "Scout Patrol"}
    prepared = shared.amphib.prepare_defender(driver, world, fixture)
    expected = deepcopy(prepared)
    if actor["prototype_id"] != prototype:
        memory = shared.original.NativeMemory(driver)
        try:
            location = memory.address(shared.units.UNIT_TABLE + ATTACKER * shared.units.UNIT_STRIDE + 10)
            previous = struct.pack("<h", actor["prototype_id"])
            wanted = struct.pack("<h", prototype)
            with Path(memory.file.name).open("r+b", buffering=0) as writable:
                if (memory.read(location, 2) != previous or os.pwrite(writable.fileno(), wanted, location) != 2
                        or memory.read(location, 2) != wanted):
                    raise ProtocolError("Original Soporific Gas attacker design failed exact readback")
        finally:
            memory.close()
        expected["units"][ATTACKER].update(prototype_id=design["slot"], prototype_name=design["name"])
    actual = shared.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Soporific Gas preparation changed another all-player field")
    return actual


def stage_training(driver, morale):
    memory = shared.original.NativeMemory(driver)
    try:
        location = memory.address(shared.units.UNIT_TABLE + DEFENDER * shared.units.UNIT_STRIDE + 36)
        if morale != 2 or memory.read(location, 1) != b"\x01":
            raise ProtocolError("Original Soporific Gas target morale fixture differs")
        expected = bytes((morale,))
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            if os.pwrite(writable.fileno(), expected, location) != 1 or memory.read(location, 1) != expected:
                raise ProtocolError("Original Soporific Gas morale fixture failed exact readback")
    finally:
        memory.close()


def author(driver, vision, directory, controls):
    trace = []
    stages = ("open-workshop", "open-ability-picker", "focus-soporific", "choose-soporific", "apply")
    for phase, control in zip(stages, controls, strict=True):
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
                names = ["R-Laser Squad", NAME] if phase == "apply" else ["R-Laser Squad"]
                flags = GAS if phase in ("choose-soporific", "apply") else 0
                if ((draft["slot"], draft["ability_flags"]) != (DESIGN, flags)
                        or tuple(draft[key] for key in shared.trance.COMPONENTS) != (0, 0, 0, 1)
                        or [row["name"] for row in designs] != names):
                    raise VisionError("Original Soporific Gas Workshop draft or retained designs differ")
                if phase in ("open-ability-picker", "focus-soporific"):
                    items = shared.eligibility.ability_picker(image, vision.vision)
                    options = [row for row in items if row["role"] == "option"]
                    if ([row["label"] for row in options] != ["NO SPECIAL ABILITY", ABILITY_LABEL]
                            or [row["row"] for row in options if row["selected"]] != [int(phase == "focus-soporific")]):
                        raise VisionError("Original Soporific Gas Workshop options or focus differ")
                    render = None
                else:
                    items, render = measured.workshop_layout(driver, frame, image, vision)
                return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                        "locations": shared.trance.layout(image, items)}
            except VisionError as error:
                diagnostic = error
                raise

        try:
            trace.append(vision.wait(driver, read, frame, 25))
        except (VisionError, ProtocolError) as error:
            raise VisionError(f"Original Soporific Gas Workshop phase {phase} failed: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


def native(driver, fixture):
    result = shared.native(driver, fixture)
    memory = shared.original.NativeMemory(driver)
    try:
        attacker_morale = memory.read(memory.address(shared.units.UNIT_TABLE + ATTACKER * shared.units.UNIT_STRIDE + 36), 1)[0]
    finally:
        memory.close()
    result["morale"] = [row for row in result["morale"] if row["slot"] != ATTACKER]
    result["morale"].insert(0, {"slot": ATTACKER, "value": attacker_morale})
    return result


def observe(driver, vision, directory, fixture, phase, expected, painter):
    frame = directory / f"{phase}.png"
    previous, error = None, None
    deadline = time.monotonic() + 32
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver, fixture)
            if state["world"] != expected:
                raise VisionError("Original Soporific Gas expected all-player state has not settled")
            with vision.Image.open(frame) as source:
                rendered = painter(source.convert("RGB"), state)
            result = {"phase": phase, **state, **rendered}
            if result == previous:
                return result
            previous = result
        except (ProtocolError, VisionError) as failure:
            previous, error = None, failure
        time.sleep(.25)
    raise VisionError(f"Original Soporific Gas checkpoint {phase} did not settle: {error}")


def combat_layout(image, state, vision, focus, gas):
    observation = shared.odds_dialog(vision, image)
    if (observation["selected"] != focus or state["selection"] != [1, ATTACKER]
            or state["battle_view"]["hud_mode"] != 10 or state["modal"] != 1):
        raise VisionError("Original Soporific Gas preview or selection has not settled")
    ocr, battle = vision.vision, shared.battle
    items = observation["locations"]["elements"]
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
                raise VisionError(f"Original Soporific Gas combat faction label differs: {glyph['label']}")
            items.append(glyph)
    names = ((("GAS SCOUT", (277, 653, 383, 674)), ("INFANTRY", (276, 676, 383, 697))) if gas
             else (("SCOUT PATROL", (277, 653, 383, 674)),))
    values = {}
    for role, panel, sprite, ink, role_names, x, weapon, morale, strength_y in (
        ("attacker", (263, 578, 512, 748), (303, 586, 375, 653),
         battle.GAIAN, names, 386, "HAND WEAPONS: 1", "VERY GREEN (+): -25%", 642),
        ("defender", (512, 578, 762, 748), (552, 586, 613, 655),
         battle.BLUE, (("HIVE SCOUT PATROL", (515, 653, 638, 674)),), 633, "NO ARMOR: 1",
         "DISCIPLINED: -12%" if gas else "DISCIPLINED: +0%", 628),
    ):
        name = " ".join(label for label, _ in role_names)
        items.extend((
            element(role, "panel", name, shared.hud.frame(image, panel, shared.hud.DARK_OUTLINE), "painted-frame"),
            element(role + "-sprite", "image", name,
                    shared.spatial.measure_bounds(image, sprite, lambda px: px not in battle.PANEL_INK),
                    "painted-pixels", role),
        ))
        for i, (label, scope) in enumerate(role_names):
            if text(image, scope, ink, ocr) != label:
                raise VisionError(f"Original Soporific Gas expected the painted name {label}")
            items.append(element(f"{role}-name-{i}", "text", label, bounds(image, scope, {ink}), "glyph-pixels", role))
        for field, y, expected in (("stats", 586, "1-1-1"), ("equipment", 600, weapon), ("morale", 614, morale)):
            scope = (x, y, x + 124, y + 14)
            label = text(image, scope, battle.TEAL, ocr)
            if label != expected:
                raise VisionError(f"Original Soporific Gas {role} expected {expected}, read {label}")
            items.append(element(f"{role}-{field}", "text", label, bounds(image, scope, {battle.TEAL}),
                                 "glyph-pixels", role))
        values[role] = {"morale": morale}
        for field, y in (("strength", strength_y), ("power", strength_y + 14)):
            scope = (x, y, x + 124, y + 14)
            palette = {battle.GOLD, (184, 192, 96)}
            shades = {color for _, color in image.crop(scope).getcolors() or ()} & palette
            if len(shades) != 1:
                raise VisionError(f"Original Soporific Gas {role} {field} ink differs")
            gold, = shades
            value = text(image, scope, gold, ocr, compact=True)
            values[role][field] = value
            items.append(element(f"{role}-{field}", "text", f"{field.upper()}: {value}",
                                 bounds(image, scope, shades | {battle.TEAL}), "glyph-pixels", role))
    if (values["attacker"]["strength"] != "1.50" or values["defender"]["strength"] != ("0.87" if gas else "1.00")
            or [value["power"] for value in values.values()] != ["10", "10"]
            or observation["odds"] != ([12, 7] if gas else [3, 2])):
        raise VisionError(f"Original Soporific Gas strength or odds differ: {values}, {observation['odds']}")
    return dict(observation, combat_values=values)


def promotion_layout(image, state, vision, gas):
    if state["modal"] != 1 or state["battle_view"]["hud_mode"] != 0:
        raise VisionError("Original Soporific Gas promotion window has not settled")
    layout = shared.empath.promotion(vision, image)
    items = layout["elements"]
    attacker = NAME if gas else "Scout Patrol"
    notice = next(row for row in items if row["id"] == "report-1")
    if attacker.upper() not in notice["label"]:
        raise VisionError("Original Soporific Gas promotion mentioned another design")
    ocr = vision.vision
    green = shared.hud.GREEN_TEXT
    for identity, label, scope, ink in (
        ("defender-rank-on-map", "DISCIPLINED", (8, 679, 132, 698), green),
        ("defender-damage-on-map", "100%", (65, 696, 129, 710), (255, 0, 0)),
        ("defender-tile-on-map", "(20,68)", (180, 673, 241, 698), green),
    ):
        label_seen = text(image, scope, ink, ocr, compact=identity == "defender-tile-on-map")
        if label_seen != label:
            raise VisionError(f"Original Soporific Gas promotion expected {label}, read {label_seen}")
        items.append(element(identity, "text", label, bounds(image, scope, {ink}), "glyph-pixels"))
    return {"locations": layout}


def map_layout(image, state, vision, phase):
    if state["modal"] != 0 or state["battle_view"]["hud_mode"] != 0:
        raise VisionError("Original Soporific Gas map is still modal")
    items = measured.surface(image, state, vision)
    ocr, green = vision.vision, shared.hud.GREEN_TEXT
    tile = (180, 673, 241, 698)
    xy = text(image, tile, green, ocr, compact=True)
    if xy != ("(20,68)" if phase == "resolved" else "(19,67)"):
        raise VisionError(f"Original Soporific Gas map tile pane differs: {xy}")
    items.append(element("tile-coordinates", "text", xy, bounds(image, tile, {green}), "glyph-pixels", "map-tile-pane"))
    if phase == "spotted":
        items.extend(shared.spotted(image, vision, "Scout Patrol")["locations"]["elements"])
        items.append(element("rival-badge", "image", "Hive Scout badge",
                             bounds(image, (541, 285, 570, 323), {(0, 0, 255)}), "painted-pixels"))
    return {"locations": shared.trance.layout(image, items)}


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    gas = config["attacker_prototype"] == DESIGN
    if (tuple(fixture["home"]) != HOME or tuple(fixture["defender_tile"]) != TARGET
            or fixture["defender_morale"] != 2 or fixture["added_relationship_flags"] != 24):
        raise ProtocolError("Original Soporific Gas encounter input differs")
    with ExitStack() as close:
        observer = shared.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = shared.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = CaptureDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture["gaian_added_technologies"])
        shared.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver, fixture)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        driver.click(295, 524)
        shared.pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / "done.png", 20, 1)
        if shared.clean.full_world(driver) != opening["world"] or shared.trance.design_state(driver, False)[0] != designs:
            raise ProtocolError("Original Soporific Gas Workshop changed a world field or lost the authored design")
        prefs = directory / "confirm-odds.png"
        shared.empath.preferences(driver, vision, prefs)
        with vision.Image.open(prefs) as frame:
            preferences = shared.preference_layout(frame, vision)
        if not any(row["role"] == "checkbox" and row["label"] == "CONFIRM ODDS BEFORE ATTACKING." and row["selected"]
                   for row in preferences["elements"]):
            raise ProtocolError("Original Soporific Gas combat confirmation checkbox is not set")
        world = stage(driver, opening["world"], fixture, config["attacker_prototype"], designs)
        stage_training(driver, fixture["defender_morale"])
        shared.original.seed_control(driver, fixture["reference_rng_seed"])
        trace = []

        def point(phase, expected, painter, morale, selection=(1, ATTACKER)):
            row = observe(driver, vision, directory, fixture, phase, expected, painter)
            if (row["energy"] != opening["energy"] or row["native_minerals"] != opening["native_minerals"]
                    or row["editor"] != opening["editor"] or row["selection"] != list(selection)
                    or [actor["value"] for actor in row["morale"]] != list(morale)):
                raise ProtocolError(f"Original Soporific Gas native guard differs at {phase}")
            trace.append(row)

        point("prepared", world, lambda im, state: map_layout(im, state, vision, "prepared"), (1, 2))
        shared.keys.raw_key(driver, config["attack_key"])
        shared.pointer.move(driver, [20, 20])
        point("spotted", world, lambda im, state: map_layout(im, state, vision, "spotted"), (1, 2))

        def clear(image):
            try:
                shared.spotted(image, vision, "Scout Patrol")
            except VisionError:
                return True
            raise VisionError("Original Soporific Gas spotting footer is still visible")

        vision.wait(driver, clear, directory / "spotting-cleared.png", 25)
        shared.keys.raw_key(driver, config["attack_key"])
        shared.pointer.move(driver, [20, 20])
        quoting = deepcopy(world)
        quoting["units"][ATTACKER]["movement_spent"] = 3
        point("odds-open", quoting, lambda im, state: combat_layout(im, state, vision, 0, gas), (1, 2))
        shared.keys.raw_key(driver, "Down")
        point("proceed-focused", quoting, lambda im, state: combat_layout(im, state, vision, 1, gas), (1, 2))
        shared.keys.raw_key(driver, "Return")
        shared.pointer.move(driver, [20, 20])
        after = deepcopy(quoting)
        after["units"][ATTACKER]["damage"] = 1
        after["units"][DEFENDER]["damage"] = 10
        point("promotion", after, lambda im, state: promotion_layout(im, state, vision, gas), (2, 2))
        driver.click(510, 432)
        shared.pointer.move(driver, [20, 20])
        resolved = deepcopy(after)
        resolved["units"].pop(DEFENDER)
        for row in resolved["units"][DEFENDER:]:
            row["runtime_id"] -= 1
        for phase in ("milestone", "gallery"):
            point(phase, resolved, lambda im, state: {"locations": shared.trance.milestone_layout(im, vision, phase)},
                  (2,))
            driver.click(925, 759)
            shared.pointer.move(driver, [20, 20])
        point("resolved", resolved, lambda im, state: map_layout(im, state, vision, "resolved"), (2,), (0, -1))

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
        raise ProtocolError("Undeclared original Soporific Gas reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Soporific Gas runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Soporific Gas inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Soporific Gas trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
