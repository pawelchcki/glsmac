#!/usr/bin/env python3
"""Observe the original Workshop Nerve Gas Pods and its in-game attack choice."""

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
from state_trace import workshop_marine_detachment_original as controls
from state_trace import workshop_soporific_gas_original as reference
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


ORIGINAL, MEASURED = reference.shared, reference.measured
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-nerve-gas.json"
DOCUMENT = DIRECTORY / "design-workshop-nerve-gas.md"
HOME, TARGET = (19, 67), (20, 68)
ATTACKER, DEFENDER = 0, 1
STOCK, ABILITY = 2, 1 << 20
RECIPE = (0, 0, 0, 1)


def fingerprint():
    digest = hashlib.sha256((reference.fingerprint() + controls.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, technologies):
    if technologies != ["Chemist"]:
        raise ProtocolError("Original Nerve Gas Pods require the declared High Energy Chemistry fixture")
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = ORIGINAL.original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    faction, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    initial = faction.read_bytes()
    mark = b"TECH, Ecology, SOCIAL,"
    if initial.count(mark) != 1:
        raise ProtocolError("Original Nerve Gas Pods Gaian text does not match the declared fixture anchor")
    changed = initial.replace(mark, b"TECH, Ecology, TECH, Chemist, SOCIAL,")
    copy = faction.with_name(".nerve-gas-gaians-fixture")
    copy.write_bytes(changed)
    copy.replace(faction)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(initial).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def stage(driver, world, fixture, prototype, roster):
    actor = world["units"][ATTACKER]
    if (actor["runtime_id"], actor["owner"], actor["prototype_id"], actor["x"], actor["y"],
            actor["movement_spent"], actor["damage"]) != (ATTACKER, 1, STOCK, *HOME, 0, 0):
        raise ProtocolError("Original Nerve Gas Pods need the unspent opening Scout")
    prepared = ORIGINAL.amphib.prepare_defender(driver, world, fixture)
    if prototype == STOCK:
        return prepared
    matching = [row for row in roster if row["slot"] == prototype and row["ability_flags"] == ABILITY]
    if len(matching) != 1 or tuple(matching[0][key] for key in ORIGINAL.trance.COMPONENTS) != RECIPE:
        raise ProtocolError("Original Nerve Gas Pods fixture requires a matching Workshop recipe")
    design, = matching
    memory = ORIGINAL.original.NativeMemory(driver)
    try:
        address = memory.address(ORIGINAL.units.UNIT_TABLE + ATTACKER * ORIGINAL.units.UNIT_STRIDE + 10)
        value = struct.pack("<h", prototype)
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            if (memory.read(address, 2) != struct.pack("<h", STOCK)
                    or os.pwrite(writable.fileno(), value, address) != 2 or memory.read(address, 2) != value):
                raise ProtocolError("Original Nerve Gas Pods fixture failed exact prototype readback")
    finally:
        memory.close()
    expected = deepcopy(prepared)
    expected["units"][ATTACKER].update(prototype_id=prototype, prototype_name=design["name"])
    actual = ORIGINAL.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Nerve Gas Pods preparation changed an undeclared sampled field")
    return actual


def native(driver, fixture):
    result = ORIGINAL.native(driver, fixture)
    world = result["world"]
    camera, selection, city = ORIGINAL.amphib.radar.camera_and_selection(driver, world)
    memory = ORIGINAL.original.NativeMemory(driver)
    try:
        relations = ORIGINAL.combat.relations(memory)
        morale = []
        for unit in world["units"]:
            if unit["owner"] in (1, 2):
                offset = (ORIGINAL.units.UNIT_TABLE + unit["runtime_id"] * ORIGINAL.units.UNIT_STRIDE + 36)
                morale.append({"slot": unit["runtime_id"], "owner": unit["owner"],
                               "value": memory.read(memory.address(offset), 1)[0]})
    finally:
        memory.close()
    standings = {str(owner): {str(peer): relations[owner, peer] for peer in range(1, 8) if peer != owner}
                 for owner in range(1, 8)}
    return dict(result, selection=selection, camera=camera, city_name=city, morale=morale, standings=standings)


def observe(driver, vision, directory, fixture, phase, guard, painter):
    frame = directory / f"{phase}.png"
    deadline = time.monotonic() + 32
    previous, issue = None, None
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            current = native(driver, fixture)
            if not guard(current):
                raise VisionError("Original Nerve Gas Pods world or modal state differs")
            with vision.Image.open(frame) as source:
                read = painter(source.convert("RGB"), current)
            row = {"phase": phase, **current, **read}
            if previous == row:
                return row
            previous = row
        except (ProtocolError, VisionError) as error:
            previous, issue = None, error
        time.sleep(.25)
    raise VisionError(f"Original Nerve Gas Pods {phase} did not settle: {issue}")


DESIGN = 65
NAME = "X Scout Infantry"
ABILITY_LABEL = "NERVE GAS PODS: CAN +50% OFFENSE (ATROCITY)"


def author(driver, vision, directory, controls_to_apply):
    steps = (
        ("open-workshop", 0, None), ("open-ability-picker", 0, 0), ("focus-nerve-gas", 0, 1),
        ("choose-nerve-gas", ABILITY, None), ("apply-nerve-gas", ABILITY, None),
    )
    trace = []
    for (phase, flags, focus), action in zip(steps, controls_to_apply, strict=True):
        controls.send(driver, action)
        frame = directory / f"{phase}.png"
        diagnostic = None

        def read(source):
            nonlocal diagnostic
            try:
                image = source.convert("RGB")
                designs, draft = ORIGINAL.trance.design_state(driver, True)
                roster = [(64, "Plasma Sentinels", 0)]
                if phase == "apply-nerve-gas":
                    roster.append((DESIGN, NAME, ABILITY))
                if ((draft["slot"], draft["ability_flags"]) != (DESIGN, flags)
                        or tuple(draft[key] for key in ORIGINAL.trance.COMPONENTS) != RECIPE
                        or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != roster):
                    raise VisionError("Original Nerve Gas Pods Workshop draft or committed roster differs")
                if focus is None:
                    items, render = MEASURED.workshop_layout(driver, frame, image, vision)
                    label = NAME.upper() if flags else "SCOUT INFANTRY"
                    if (render["preview_name"], render["cost_minerals"]) != (label, 8):
                        raise VisionError("Original Nerve Gas Pods preview or mineral quote differs")
                else:
                    items = ORIGINAL.eligibility.ability_picker(image, vision.vision)
                    choices = [item for item in items if item["role"] == "option"]
                    if ([row["label"] for row in choices] != ["NO SPECIAL ABILITY", ABILITY_LABEL]
                            or [row["row"] for row in choices if row["selected"]] != [focus]):
                        raise VisionError("Original Nerve Gas Pods picker availability or focus differs")
                    render = None
                return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                        "locations": ORIGINAL.trance.layout(image, items)}
            except (ProtocolError, VisionError) as error:
                diagnostic = error
                raise

        try:
            trace.append(vision.wait(driver, read, frame, 25))
        except (ProtocolError, VisionError) as error:
            raise VisionError(f"Original Nerve Gas Pods Workshop {phase} did not settle: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


GAS_OPTIONS = ("NEGATIVE. CONVENTIONAL ATTACK ONLY.", "YES! ARM CHEMICAL WEAPONS!")


def gas_prompt(image, state, vision, focus):
    if state["modal"] != 1 or state["battle_view"]["hud_mode"] != 0:
        raise VisionError("Original Nerve Gas Pods confirmation is not on the map")
    skin = ORIGINAL.SPECIAL
    ocr = vision.vision
    lines = (
        ("gas-caption", "OPERATIONS DIRECTOR", (396, 260, 625, 282)),
        ("gas-introduction", "OUR X SCOUT INFANTRY UNIT IS EQUIPPED WITH NERVE GAS PODS.", (387, 289, 840, 311)),
        ("gas-question", "COMMIT ATROCITY?", (387, 311, 842, 331)),
    )
    entries, selected, choices = ORIGINAL.empath.live.read_choices(vision, image, (430, 452), 480)
    if tuple(entries) != GAS_OPTIONS or selected != focus:
        raise VisionError("Original Nerve Gas Pods choices or active selection differ")
    ink = (73, 108, 61)
    left, top, right, _ = bounds(image, (173, 252, 850, 256), {ink})
    left, right = left - 1, right + 1
    length = []
    for x in (left, right - 1):
        bottom = top + 1
        while bottom < 550 and image.getpixel((x, bottom)) == ink:
            bottom += 1
        length.append(bottom)
    if length[0] != length[1] or length[0] - top < 280:
        raise VisionError("Original Nerve Gas Pods popup lacks the expected continuous painted side strokes")
    items = MEASURED.surface(image, state, vision)
    items.extend((
        element("gas-dialog", "dialog", lines[0][1], [left, top, right, length[0]], "painted-frame"),
        element("gas-dialog-illustration", "image", "Attack illustration",
                bounds(image, (177, 286, 379, 409), {(30, 53, 30)}), "painted-frame", "gas-dialog"),
    ))
    for identity, label, box in lines:
        items.append(controls.label(image, vision, identity, box, skin.BLUE, "gas-dialog", label))
    for choice, box in zip(choices, ((184, 421, 590, 440), (184, 443, 590, 462), (491, 472, 533, 492)), strict=True):
        identity = f"gas-{choice['id']}"
        items.append(dict(choice, id=identity, parent="gas-dialog"))
        items.append(element(identity + "-label", "text", choice["label"], bounds(image, box, {skin.BLACK}),
                             "glyph-pixels", identity))
    return {"locations": ORIGINAL.trance.layout(image, items), "gas_selection": selected}


def forecast(image, state, vision, prototype):
    if state["modal"] != 1 or state["battle_view"]["hud_mode"] != 10:
        raise VisionError("Original Nerve Gas Pods attack forecast is not visible")
    quote = ORIGINAL.odds_dialog(vision, image)
    if quote["selected"] != 0:
        raise VisionError("Original Nerve Gas Pods forecast did not default to calling off the attack")
    battle = ORIGINAL.battle
    ocr = vision.vision
    items = quote["locations"]["elements"]
    for key, name, panel, portrait, color, labels in (
        ("gaian-faction", "Gaia's Stepdaughters", (4, 569, 123, 763), (12, 578, 115, 697), battle.GAIAN,
         (((10, 694, 112, 712), "GAIA'S"), ((10, 713, 112, 735), "STEPDAUGHTERS"))),
        ("hive-faction", "Human Hive", (125, 569, 244, 763), (133, 578, 237, 697), battle.BLUE,
         (((130, 694, 241, 715), "HUMAN HIVE"),)),
    ):
        items.extend((
            element(key, "panel", name, ORIGINAL.hud.frame(image, panel, ORIGINAL.hud.DARK_OUTLINE), "painted-frame"),
            element(key + "-portrait", "image", name, ORIGINAL.spatial.measure_bounds(
                image, portrait, lambda pixel: pixel not in battle.PANEL_INK), "painted-pixels", key),
        ))
        for index, (box, actual) in enumerate(labels):
            items.append(controls.label(image, vision, f"{key}-label-{index}", box, color, key, actual))

    values = {}
    for key, name, panel, sprite, color, name_left, name_right, value_left, equipment, morale in (
        ("attacker", "SCOUT PATROL" if prototype == STOCK else NAME.upper(), (263, 578, 512, 748),
         (303, 586, 375, 653), battle.GAIAN, 267, 383, 386, "HAND WEAPONS: 1", "VERY GREEN (+): -25%"),
        ("defender", "HIVE SCOUT PATROL", (512, 578, 762, 748), (552, 586, 613, 655), battle.BLUE,
         515, 638, 633, "NO ARMOR: 1", "GREEN: -12%"),
    ):
        items.extend((
            element(key, "panel", name, ORIGINAL.hud.frame(image, panel, ORIGINAL.hud.DARK_OUTLINE), "painted-frame"),
            element(key + "-sprite", "image", name,
                    ORIGINAL.spatial.measure_bounds(image, sprite, lambda pixel: pixel not in battle.PANEL_INK),
                    "painted-pixels", key),
        ))
        printed = []
        for index, (top, bottom) in enumerate(((653, 675), (676, 697))):
            box = (name_left, top, name_right, bottom)
            if any(pixel == color for pixel in image.crop(box).getdata()):
                label = text(image, box, color, ocr)
                printed.append(label)
                items.append(element(f"{key}-name-{index}", "text", label, bounds(image, box, {color}), "glyph-pixels", key))
        if " ".join(printed) != name:
            raise VisionError(f"Original Nerve Gas Pods forecast has an unexpected {key} name {printed}")
        stats_box = (value_left, 586, value_left + 124, 600)
        stats = text(image, stats_box, battle.TEAL, ocr)
        permitted = {"1-1-1", "1X-1-1"} if key == "attacker" and prototype == DESIGN else {"1-1-1"}
        if stats not in permitted:
            raise VisionError(f"Original Nerve Gas Pods forecast has unexpected {key} stats {stats}")
        items.append(element(key + "-stats", "text", stats, bounds(image, stats_box, {battle.TEAL}), "glyph-pixels", key))
        for identity, top, label in (("equipment", 600, equipment), ("morale", 614, morale)):
            box = (value_left, top, value_left + 124, top + 14)
            items.append(controls.label(image, vision, f"{key}-{identity}", box, battle.TEAL, key, label))
        modifier, numbers = [], []
        for top in range(628, 685, 14):
            box = (value_left, top, value_left + 124, top + 14)
            colors = {color for _, color in image.crop(box).getcolors() or ()}
            palette = colors & {battle.GOLD, (184, 192, 96)}
            if len(palette) == 1:
                number, = palette
                data = text(image, box, number, ocr, compact=True)
                identity = "strength" if not numbers else "power"
                numbers.append(data)
                items.append(element(f"{key}-{identity}", "text", f"{identity.upper()}: {data}",
                                     bounds(image, box, {battle.TEAL, number}), "glyph-pixels", key))
            elif battle.TEAL in colors:
                measured = bounds(image, box, {battle.TEAL})
                if measured[3] - measured[1] >= 6:
                    content = text(image, box, battle.TEAL, ocr)
                    modifier.append(content)
                    items.append(element(f"{key}-modifier-{len(modifier)}", "text", content,
                                         measured, "glyph-pixels", key))
            if len(numbers) == 2:
                break
        if len(numbers) != 2 or numbers[1] != "10":
            raise VisionError(f"Original Nerve Gas Pods forecast lacks two {key} strength and power values")
        values[key] = {"strength": numbers[0], "power": numbers[1], "modifiers": modifier}
    return dict(quote, combat_values=values)


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    prototype, answer = config["attacker_prototype"], config["pods_choice"]
    if (tuple(fixture["home"]) != HOME or tuple(fixture["defender_tile"]) != TARGET
            or fixture["added_relationship_flags"] != 24 or (prototype, answer) not in
            {(STOCK, None), (DESIGN, "conventional"), (DESIGN, "arm")}):
        raise ProtocolError("Original Nerve Gas Pods needs a declared matched encounter and input")
    with ExitStack() as close:
        observer = ORIGINAL.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = ORIGINAL.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = reference.CaptureDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture["gaian_added_technologies"])
        ORIGINAL.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver, fixture)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        controls.send(driver, (295, 524))
        ORIGINAL.original.stable(driver, vision, directory / "workshop-done.png", 20, 1)
        if (ORIGINAL.clean.full_world(driver) != opening["world"]
                or ORIGINAL.trance.design_state(driver, False)[0] != designs):
            raise ProtocolError("Original Nerve Gas Pods Workshop lost the design or changed a sampled world field")
        prefs = directory / "confirm-odds-preference.png"
        ORIGINAL.empath.preferences(driver, vision, prefs)
        with vision.Image.open(prefs) as image:
            preferences = ORIGINAL.preference_layout(image, vision)
        if not any(row["role"] == "checkbox" and row["label"] == "CONFIRM ODDS BEFORE ATTACKING." and row["selected"]
                   for row in preferences["elements"]):
            raise ProtocolError("Original Nerve Gas Pods expected the confirmed attack-odds preference")
        prepared = stage(driver, opening["world"], fixture, prototype, designs)
        ORIGINAL.original.seed_control(driver, fixture["reference_rng_seed"])
        trace = []

        def point(phase, expected, painter):
            def exact(state):
                return (state["world"] == expected and state["selection"] == [1, ATTACKER]
                        and all(state[field] == opening[field] for field in ("energy", "native_minerals", "editor")))

            row = observe(driver, vision, directory, fixture, phase, exact, painter)
            trace.append(row)
            return row

        point("prepared", prepared, lambda im, st: reference.map_layout(im, st, vision, "prepared"))
        controls.send(driver, config["attack_key"])
        point("spotted", prepared, lambda im, st: reference.map_layout(im, st, vision, "spotted"))

        def clear(image):
            try:
                ORIGINAL.spotted(image, vision, "Scout Patrol")
            except VisionError:
                return True
            raise VisionError("Original Nerve Gas Pods spotting footer is still visible")

        vision.wait(driver, clear, directory / "spotting-cleared.png", 25)
        time.sleep(.6)
        controls.send(driver, config["attack_key"])
        if answer is not None:
            point("pods-choice", prepared, lambda im, st: gas_prompt(im, st, vision, 0))
            if answer == "arm":
                controls.send(driver, "Down")
                point("arm-focused", prepared, lambda im, st: gas_prompt(im, st, vision, 1))
            controls.send(driver, "Return")
        expected = deepcopy(prepared)
        expected["units"][ATTACKER]["movement_spent"] = 3
        point("attack-forecast", expected, lambda im, st: forecast(im, st, vision, prototype))
        controls.send(driver, "Return")
        point("attack-called-off", prepared, lambda im, st: controls.contact.contact_layout(im, st, vision, 0))
        output = {"opening": opening, "designs": designs, "workshop": workshop,
                  "preferences": preferences, "trace": trace}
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
        raise ProtocolError("Undeclared original Nerve Gas Pods reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference_metadata, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference_metadata is not None and reference_metadata != metadata:
            raise ProtocolError("Original Nerve Gas Pods runtime or sources changed between cases")
        reference_metadata = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Nerve Gas Pods recorder changed during recording")
    write_response(reference_metadata, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Nerve Gas Pods observation failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
