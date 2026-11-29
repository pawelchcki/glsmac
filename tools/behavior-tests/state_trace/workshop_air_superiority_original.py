#!/usr/bin/env python3
"""Trace original Air Superiority targeting against a Needlejet outside a base."""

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
from state_trace import workshop_comm_jammer_original as matcher
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-air-superiority.json"
DOCUMENT = DIRECTORY / "design-workshop-air-superiority.md"
PLAIN, TACTICAL, DEFENDER, ATTACKER = 64, 65, 1, 7
NAMES = ("Gun Needlejet", "Gun Tactical")
RECIPES = [(64, "Gun Needlejet", 0), (65, "Gun Tactical", 32)]
COMPONENTS = (5, 0, 0, 1)


def fingerprint():
    digest = hashlib.sha256(matcher.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, fixture):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = shared.original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    base = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if base.count(marker) != 1 or fixture["gaian_added_technologies"] != ["DocAir"]:
        raise ProtocolError("Original Air Superiority probe requires the declared Gaian technology source")
    changed = base.replace(marker, b"TECH, Ecology, TECH, DocAir, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(), "gaian_original_sha256": hashlib.sha256(base).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def author_tactical(driver, vision, directory, controls):
    trace = []
    steps = ("open-workshop", "select-gun-needlejet", "open-ability-picker", "focus-air-superiority",
             "choose-air-superiority", "apply-design")
    draft_states = ((65, 32), (64, 0), (64, 0), (64, 0), (65, 32), (65, 32))
    for action, control, expected_draft in zip(steps, controls, draft_states, strict=True):
        if isinstance(control, str):
            shared.keys.raw_key(driver, control)
        else:
            driver.click(*control)
        shared.pointer.move(driver, [20, 20])
        frame = directory / f"{action}.png"

        def read(source):
            image = source.convert("RGB")
            designs, draft = shared.trance.design_state(driver, True)
            expected_roster = RECIPES if action == "apply-design" else RECIPES[:1]
            if ((draft["slot"], draft["ability_flags"]) != expected_draft or
                    tuple(draft[key] for key in shared.trance.COMPONENTS) != COMPONENTS or
                    [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != expected_roster):
                raise VisionError("Original Air Superiority draft or committed roster has not settled")
            if action in ("open-ability-picker", "focus-air-superiority"):
                items = shared.eligibility.ability_picker(image, vision.vision)
                choices = [item for item in items if item["role"] == "option"]
                if ([row["label"] for row in choices] != ["NO SPECIAL ABILITY", "AIR SUPERIORITY: ATTACKS AIR UNITS"]
                        or [row["row"] for row in choices if row["selected"]] != [int(action == "focus-air-superiority")]):
                    raise VisionError("Original Air Superiority picker rows or focus differ")
                render = None
            else:
                items, render = shared.research.workshop_layout(driver, frame, image, vision)
            return {"phase": action, "draft": draft, "designs": designs, "render": render,
                    "locations": shared.trance.layout(image, items)}
        trace.append(vision.wait(driver, read, frame, 25))
    return trace, trace[-1]["designs"]


def place_attacker(driver, vision, directory, world, design):
    shared.keys.raw_key(driver, "ctrl+k")
    no = vision.wait(driver, lambda im: shared.editor_warning(im, vision, 0),
                     directory / "editor-warning.png", 20)
    driver.click(229, 373)
    shared.pointer.move(driver, [20, 20])
    yes = vision.wait(driver, lambda im: shared.editor_warning(im, vision, 1),
                      directory / "editor-warning-yes.png", 20)
    driver.click(510, 402)
    shared.original.stable(driver, vision, directory / "editor-on.png", 20, 1)
    if shared.clean.native(driver)["editor"] != {"active": True, "used": True}:
        raise ProtocolError("Original Air Superiority Scenario Editor did not activate")
    menu = shared.clean.open_create(driver, vision, directory, "aircraft")
    opening = vision.wait(driver, lambda im: shared.clean.create_layout(im, vision, False),
                          directory / "create-opening.png", 20)
    labels = ("UNITY GUNSHIP", "GUN NEEDLEJET", "GUN TACTICAL")
    driver.click(839, 465)
    driver.click(839, 465)
    scrolled = vision.wait(driver, lambda im: matcher.rover_picker(im, vision, labels, None),
                           directory / "create-scrolled.png", 20)
    attacker_name = NAMES[design - PLAIN]
    driver.click(300, 296 + (design - PLAIN) * 19)
    shared.pointer.move(driver, [20, 20])
    focused = vision.wait(driver, lambda im: matcher.rover_picker(im, vision, labels, attacker_name.upper()),
                          directory / "create-focused.png", 20)
    driver.click(654, 520)
    shared.pointer.move(driver, [20, 20])
    shared.original.stable(driver, vision, directory / "placed.png", 20, 1)
    updated = shared.clean.full_world(driver)
    placed, = updated["units"][len(world["units"]):]
    if ((placed["runtime_id"], placed["owner"], placed["prototype_id"], placed["home_base_id"],
         placed["x"], placed["y"], placed["movement_spent"]) != (ATTACKER, 1, design, 0, 19, 67, 0)
            or dict(updated, units=updated["units"][:-1]) != world):
        raise ProtocolError("Original Air Superiority placement changed more than one homed aircraft")
    driver.click(24, 538)
    shared.keys.raw_key(driver, "ctrl+k")
    shared.pointer.move(driver, [20, 20])
    shared.original.stable(driver, vision, directory / "editor-off.png", 20, 1)
    if shared.clean.native(driver)["editor"] != {"active": False, "used": True}:
        raise ProtocolError("Original Air Superiority Scenario Editor did not deactivate")
    return {"warning": no, "warning_yes": yes, "menu": menu, "opening": opening,
            "scrolled": scrolled, "focused": focused, "unit": placed}, updated


def defender_at_air_tile(driver, opening, fixture, committed):
    prepared = shared.amphib.prepare_defender(driver, opening, fixture)
    if (committed["slot"], committed["ability_flags"], tuple(committed[key] for key in shared.trance.COMPONENTS)
            ) != (PLAIN, 0, COMPONENTS):
        raise ProtocolError("Original Air Superiority defender recipe differs from the verified Gun Needlejet")
    memory = shared.original.NativeMemory(driver)
    try:
        address = memory.address(shared.units.UNIT_TABLE + DEFENDER * shared.units.UNIT_STRIDE + 10)
        stock, needlejet = struct.pack("<h", 2), struct.pack("<h", PLAIN)
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            if (memory.read(address, 2) != stock or os.pwrite(writable.fileno(), needlejet, address) != 2
                    or memory.read(address, 2) != needlejet):
                raise ProtocolError("Original Air Superiority fixture changed the wrong unit recipe")
    finally:
        memory.close()
    expected = deepcopy(prepared)
    expected["units"][DEFENDER].update(prototype_id=PLAIN, prototype_name=NAMES[0])
    current = shared.clean.full_world(driver)
    if expected != current:
        raise ProtocolError("Original Air Superiority fixture changed another world field")
    return current


def actor_state(driver, fixture):
    state = shared.native(driver, fixture)
    memory = shared.original.NativeMemory(driver)
    try:
        for unit in state["world"]["units"]:
            if (unit["owner"], unit["prototype_id"]) == (1, TACTICAL):
                address = memory.address(shared.units.UNIT_TABLE + unit["runtime_id"] * shared.units.UNIT_STRIDE + 36)
                state["morale"].append({"slot": unit["runtime_id"], "value": memory.read(address, 1)[0]})
    finally:
        memory.close()
    return state


def observe(driver, vision, directory, fixture, phase, reader, expected=None):
    frame = directory / f"{phase}.png"
    last_error, previous = None, None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = actor_state(driver, fixture)
            if expected is not None and state["world"] != expected:
                raise VisionError("Original Air Superiority world has not settled")
            with vision.Image.open(frame) as source:
                paint = reader(source)
            point = {"phase": phase, **state, **paint}
            if point == previous:
                return point
            previous = point
        except (ProtocolError, VisionError) as error:
            last_error, previous = error, None
        time.sleep(.25)
    raise VisionError(f"Original Air Superiority checkpoint {phase} did not settle: {last_error}")


def map_aircraft(source, vision, name, fuel):
    paint = shared.map_layout(source, vision, fuel)
    actual, = [item["label"] for item in paint["locations"]["elements"] if item["id"] == "current-unit"]
    if actual != name.upper():
        raise VisionError(f"Original Air Superiority selected {actual}, expected {name}")
    return paint


def footer(source, vision, marker, match):
    image = source.convert("RGB")
    ink = (232, 212, 140)
    for box in ((250, 506, 775, 524), (250, 524, 775, 542)):
        try:
            phrase = text(image, box, ink, vision.vision)
        except VisionError:
            continue
        if match(phrase):
            return {"locations": shared.trance.layout(image, [
                element(marker, "text", phrase, bounds(image, box, {ink}), "glyph-pixels"),
            ])}
    raise VisionError(f"Original Air Superiority checkpoint has no {marker} footer")


def no_footer(source, vision, marker, match):
    try:
        footer(source, vision, marker, match)
    except VisionError:
        return True
    raise VisionError(f"Original Air Superiority {marker} footer has not cleared")


def air_battle_cards(source, vision, selected):
    output = shared.odds_dialog(vision, source)
    if output["selected"] != selected:
        raise VisionError("Original Air Superiority Proceed focus has not settled")
    image = source.convert("RGB")
    ocr = vision.vision
    battle = shared.battle
    items = output["locations"]["elements"]
    for side, name, frame, portrait, color, labels in (
        ("left", "Gaia's Stepdaughters", (4, 569, 123, 763), (12, 578, 115, 697), battle.GAIAN,
         (("GAIA'S", (10, 694, 112, 712)), ("STEPDAUGHTERS", (10, 713, 112, 735)))),
        ("right", "Human Hive", (125, 569, 244, 763), (133, 578, 237, 697), battle.BLUE,
         (("HUMAN HIVE", (130, 694, 241, 715)),)),
    ):
        identity = f"{side}-faction"
        items.append(element(identity, "panel", name, shared.hud.frame(image, frame, shared.hud.DARK_OUTLINE),
                             "painted-frame"))
        items.append(element(identity + "-portrait", "image", name,
                             shared.spatial.measure_bounds(image, portrait, lambda px: px not in battle.PANEL_INK),
                             "painted-pixels", identity))
        for index, (label, scope) in enumerate(labels):
            glyph = shared.research.glyph(image, ocr, f"{identity}-label-{index}", scope, color, identity)
            if glyph["label"] != label:
                raise VisionError(f"Original Air Superiority faction name differs: {label}")
            items.append(glyph)
    for role, label, frame, sprite, color, left, labels in (
        ("attacker", NAMES[1], (263, 578, 512, 748), (303, 586, 375, 655), battle.GAIAN, 386,
         (("GUN TACTICAL", (270, 654, 503, 676)),)),
        ("defender", "Hive " + NAMES[0], (512, 578, 762, 748), (550, 586, 625, 655), battle.BLUE, 633,
         (("HIVE GUN", (515, 653, 632, 675)), ("NEEDLEJET", (515, 675, 632, 696)))),
    ):
        items.append(element(role, "panel", label, shared.hud.frame(image, frame, shared.hud.DARK_OUTLINE),
                             "painted-frame"))
        items.append(element(role + "-sprite", "image", label,
                             shared.spatial.measure_bounds(image, sprite, lambda px: px not in battle.PANEL_INK),
                             "painted-pixels", role))
        for index, (caption, scope) in enumerate(labels):
            glyph = shared.research.glyph(image, ocr, f"{role}-name-{index}", scope, color, role)
            if glyph["label"] != caption:
                raise VisionError(f"Original Air Superiority expected {caption}, read {glyph['label']}")
            items.append(glyph)
        for index, caption in enumerate((None, "HAND WEAPONS: 1" if role == "attacker" else "NO ARMOR: 1",
                                         "GREEN: -12%")):
            top = 586 + 14 * index
            area = (left, top, left + 125, top + 14)
            items.append(element(f"{role}-stat-{index}", "text", caption,
                                 bounds(image, area, {battle.TEAL}), "glyph-pixels", role))
        top = 628
        if role == "attacker":
            bonus = shared.research.glyph(image, ocr, "air-to-air-modifier", (left, top, left + 125, top + 14),
                                          battle.TEAL, role)
            if "AIR-TO-AIR" not in bonus["label"] or "100%" not in bonus["label"]:
                raise VisionError(f"Original Air Superiority combat bonus differs: {bonus['label']}")
            items.append(bonus)
            top += 14
        gold = {battle.GOLD, (184, 192, 96)}
        for key, y in (("strength", top), ("power", top + 14)):
            scope = (left, y, left + 125, y + 14)
            shades = {color for _, color in image.crop(scope).getcolors() or ()} & gold
            if len(shades) != 1:
                raise VisionError(f"Original Air Superiority {key} does not have a recognized paint color")
            paint, = shades
            value = text(image, scope, paint, ocr, compact=True)
            if not value.replace(".", "").isdigit():
                raise VisionError(f"Original Air Superiority expected numeric {key}, read {value}")
            items.append(element(f"{role}-{key}", "text", f"{key.upper()}: {value}",
                                 bounds(image, scope, gold | {battle.TEAL}), "glyph-pixels", role, value=value))
    return output


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    design = config["attacker_prototype"]
    if design not in (PLAIN, TACTICAL):
        raise ProtocolError("Original Air Superiority attacker recipe was not declared")
    attacker, fuel = (NAMES[0], "20/20") if design == PLAIN else (NAMES[1], "16/16")
    with ExitStack() as close:
        observer = shared.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = shared.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = shared.original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture)
        shared.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = shared.clean.native(driver)
        workshop, designs = author_tactical(driver, vision, directory, config["workshop_controls"])
        driver.click(*config["done"])
        shared.pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / "done.png", 20, 1)
        if shared.clean.full_world(driver) != opening["world"] or shared.trance.design_state(driver, False)[0] != designs:
            raise ProtocolError("Original Air Superiority Workshop altered a world field or lost one of the designs")
        placement, world = place_attacker(driver, vision, directory, opening["world"], design)
        settings = directory / "confirm-odds.png"
        shared.empath.preferences(driver, vision, settings)
        with vision.Image.open(settings) as source:
            preferences = shared.preference_layout(source, vision)
        if not any(item["role"] == "checkbox" and item["label"] == "CONFIRM ODDS BEFORE ATTACKING." and item["selected"]
                   for item in preferences["elements"]):
            raise ProtocolError("Original Air Superiority confirm-odds preference is absent")

        world = defender_at_air_tile(driver, world, fixture, designs[0])
        shared.original.seed_control(driver, fixture["seed_before_encounter"])
        trace = []

        def point(phase, reader, expected=None):
            result = observe(driver, vision, directory, fixture, phase, reader, expected)
            if result["editor"] != {"active": False, "used": True} or result["energy"] != opening["energy"]:
                raise ProtocolError("Original Air Superiority changed the editor or a faction treasury")
            trace.append(result)
            return result

        prepared = point("prepared", lambda im: map_aircraft(im, vision, attacker, fuel), world)
        if prepared["selection"] != [1, ATTACKER]:
            raise ProtocolError("Original Air Superiority attacker did not remain selected")
        shared.keys.raw_key(driver, config["attack_key"])

        def spotted(phrase):
            return "HIVE GUN NEEDLEJET UNIT SPOTTED" in phrase

        point("spotted", lambda im: footer(im, vision, "spotted", spotted), world)
        vision.wait(driver, lambda im: no_footer(im, vision, "spotted", spotted),
                    directory / "spotting-cleared.png", 20)
        shared.keys.raw_key(driver, config["attack_key"])
        if design == PLAIN:
            def refusal(phrase):
                return "AIR SUPERIORITY" in phrase and "ATTACK" in phrase

            denied = point("refused", lambda im: footer(im, vision, "refusal", refusal), world)
            if denied["battle_view"]["hud_mode"] or denied["selection"] != [1, ATTACKER]:
                raise ProtocolError("Original Air Superiority refusal unexpectedly entered battle")
            vision.wait(driver, lambda im: no_footer(im, vision, "refusal", refusal),
                        directory / "refusal-clearing.png", 20)
            point("refusal-cleared", lambda im: map_aircraft(im, vision, attacker, fuel), world)
        else:
            expected = deepcopy(world)
            expected["units"][ATTACKER]["movement_spent"] = 3
            odds = point("odds", lambda im: air_battle_cards(im, vision, 0), expected)
            shared.keys.raw_key(driver, "Down")
            commit = point("proceed-selected", lambda im: air_battle_cards(im, vision, 1), expected)
            if (odds["odds"], commit["odds"]) != ([28, 7], [28, 7]):
                raise ProtocolError("Original Air Superiority committed branch has a different air-to-air quote")
            shared.keys.raw_key(driver, "Return")
            point("promotion", lambda im: matcher.promotion(im, vision, attacker))
            driver.click(510, 432)
            shared.pointer.move(driver, [20, 20])
            for stage in ("milestone", "gallery"):
                point(stage, lambda im: {"locations": shared.trance.milestone_layout(im.convert("RGB"), vision, stage)})
                driver.click(925, 759)
                shared.pointer.move(driver, [20, 20])
            expected["units"].pop(DEFENDER)
            for row in expected["units"]:
                if row["runtime_id"] == ATTACKER:
                    row.update(movement_spent=24, damage=2)
                if row["runtime_id"] > DEFENDER:
                    row["runtime_id"] -= 1
            settled = point("resolved", lambda im: shared.map_layout(im, vision), expected)
            if settled["battle_view"]["hud_mode"] or settled["selection"] != [1, 0]:
                raise ProtocolError("Original Air Superiority attack did not settle on the starting Gaian Scout")
        output = {"opening": opening, "workshop": workshop, "designs": designs,
                  "placement": placement, "odds_preferences": preferences, "trace": trace}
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
        raise ProtocolError("Undeclared original Air Superiority request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, result = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Air Superiority runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": result})
    if initial != fingerprint():
        raise ProtocolError("Original Air Superiority inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Air Superiority trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
