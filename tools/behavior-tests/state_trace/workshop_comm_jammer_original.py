#!/usr/bin/env python3
"""Trace original Comm Jammer defense against two ground chassis."""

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
from ui import workshop_tooltips_original as pointer
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-comm-jammer.json"
DOCUMENT = DIRECTORY / "design-workshop-comm-jammer.md"
DEFENDER, SCOUT, ROVER, DESIGN, ECM = 1, 7, 8, 65, 512
NAME = "ECM Scout Infantry"
RECIPE = (0, 0, 0, 1)
TECHNOLOGIES = ["Mobile", "Subat"]


def fingerprint():
    digest = hashlib.sha256(shared.fingerprint().encode("ascii"))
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
    data = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if data.count(marker) != 1 or fixture["gaian_added_technologies"] != TECHNOLOGIES:
        raise ProtocolError("Original Comm Jammer probe requires its declared Gaian technology source")
    changed = data.replace(marker, b"TECH, Ecology, TECH, Mobile, TECH, Subat, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(data).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def author(driver, vision, directory, controls):
    trace = []
    actions = ("open-workshop", "open-ability-picker", "clear-draft", "reopen-ability-picker",
               "focus-comm-jammer", "choose-comm-jammer", "apply-design")
    for action, control in zip(actions, controls, strict=True):
        if isinstance(control, str):
            shared.keys.raw_key(driver, control)
        else:
            driver.click(*control)
        pointer.move(driver, [20, 20])
        frame = directory / f"{action}.png"

        def read(source):
            image = source.convert("RGB")
            designs, draft = shared.trance.design_state(driver, True)
            owns_jammer = action not in ("clear-draft", "reopen-ability-picker", "focus-comm-jammer")
            committed = action == "apply-design"
            if (draft["slot"] != DESIGN or draft["ability_flags"] != (ECM if owns_jammer else 0)
                    or tuple(draft[key] for key in shared.trance.COMPONENTS) != RECIPE
                    or [(row["slot"], row["name"]) for row in designs] !=
                    ([(64, "Scout Rover"), (DESIGN, NAME)] if committed else [(64, "Scout Rover")])):
                raise VisionError("Original Comm Jammer draft or roster has not settled")
            if action in ("open-ability-picker", "reopen-ability-picker", "focus-comm-jammer"):
                items = shared.eligibility.ability_picker(image, vision.vision)
                choices = [item for item in items if item["role"] == "option"]
                focused = action == "focus-comm-jammer"
                if len(choices) != 2 or [row["selected"] for row in choices] != [not focused, focused]:
                    raise VisionError("Original Comm Jammer ability picker or selected row differs")
                label, cost = "COMM JAMMER: +50% VS. FAST UNITS", "COST: 1 (ATTACK/DEFENSE)"
                top, bottom = choices[1]["bounds"][1::2]
                glyph = shared.research.glyph(image, vision.vision, "option-1-label",
                                              (214, top + 1, 520, bottom), shared.SPECIAL.BLACK, "option-1")
                price = shared.research.glyph(image, vision.vision, "option-1-cost",
                                              (628, top + 1, 810, bottom), shared.SPECIAL.BLACK, "option-1")
                if glyph["label"] != label or price["label"] != cost:
                    raise VisionError("Original Comm Jammer ability description or price differs")
                choices[1]["label"] = label
                items = [item for item in items if item["id"] not in ("option-1-label", "option-1-cost")]
                items.extend((glyph, price))
                render = None
            else:
                items, render = shared.research.workshop_layout(driver, frame, image, vision)
            return {"action": action, "draft": draft, "designs": designs, "render": render,
                    "locations": shared.trance.layout(image, items)}
        trace.append(vision.wait(driver, read, frame, 25))
    return trace, trace[-1]["designs"]


def rover_picker(source, vision, labels, selected):
    image = source.convert("RGB")
    ocr = vision.vision
    special = shared.SPECIAL
    title = shared.research.glyph(image, ocr, "title", (366, 237, 655, 258), special.BLUE, "create-dialog")
    if title["label"] != "SELECT TYPE OF UNIT TO CREATE":
        raise VisionError("Original Comm Jammer Scenario unit chooser is absent")
    items = [
        element("create-dialog", "dialog", title["label"],
                bounds(image, (155, 230, 869, 544), {special.OUTLINE}), "painted-outline"), title,
        element("create-list", "list", "Unit types", bounds(image, (164, 264, 854, 501), {special.OUTLINE}),
                "painted-frame", "create-dialog"),
    ]
    for index, expected in enumerate(labels):
        y = 269 + index * 19
        identity = f"create-option-{index}"
        glyph = shared.research.glyph(image, ocr, identity + "-label", (177, y + 1, 451, y + 17), special.BLACK,
                                      identity)
        selected_here = image.getpixel((803, y + 7)) in shared.eligibility.aircraft.abilities.SELECTED_FILL
        if glyph["label"] != expected or selected_here != (expected == selected):
            raise VisionError(f"Original Comm Jammer unit chooser does not match {expected}: {glyph['label']}")
        items.extend((element(identity, "option", expected,
                              bounds(image, (169, y, 832, y + 18), shared.spatial.CONTROL_FILL),
                              "painted-control", "create-list", selected=selected_here), glyph))
    for index, expected in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL")):
        x = 170 + index * 137
        identity = "create-" + expected.lower()
        glyph = shared.research.glyph(image, ocr, identity + "-label", (x + 22, 513, x + 111, 530), special.BLACK,
                                      identity)
        if glyph["label"] != expected:
            raise VisionError(f"Original Comm Jammer scenario chooser button differs: {expected}")
        items.extend((element(identity, "button", expected,
                              bounds(image, (x, 508, x + 135, 533), shared.spatial.CONTROL_FILL),
                              "painted-control", "create-dialog"), glyph))
    scroll_colors = {(53, 61, 115), (17, 50, 79)}
    for identity, label, role, scope in (
        ("scroll-up", "Scroll up", "button", (831, 270, 851, 291)),
        ("scroll-thumb", "Scroll thumb", "scrollbar", (831, 438, 851, 465)),
        ("scroll-down", "Scroll down", "button", (831, 475, 851, 495)),
    ):
        items.append(element(identity, role, label, bounds(image, scope, scroll_colors), "painted-control",
                             "create-list"))
    return shared.trance.layout(image, items)


def install_defender(driver, world, fixture, design, committed):
    prepared = shared.amphib.prepare_defender(driver, world, fixture)
    if design == 2:
        return prepared
    if design != committed["slot"] or committed["ability_flags"] != ECM:
        raise ProtocolError("Original Comm Jammer fixture requires the Workshop-authored defender")
    memory = shared.original.NativeMemory(driver)
    try:
        address = memory.address(shared.units.UNIT_TABLE + DEFENDER * shared.units.UNIT_STRIDE + 10)
        before, wanted = struct.pack("<h", 2), struct.pack("<h", design)
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            if (memory.read(address, 2) != before or os.pwrite(writable.fileno(), wanted, address) != 2
                    or memory.read(address, 2) != wanted):
                raise ProtocolError("Original Comm Jammer defender design pointer failed its readback")
    finally:
        memory.close()
    expected = deepcopy(prepared)
    expected["units"][DEFENDER].update(prototype_id=design, prototype_name=committed["name"])
    actual = shared.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Comm Jammer fixture changed another world field")
    return actual


def native(driver, fixture):
    result = shared.native(driver, fixture)
    memory = shared.original.NativeMemory(driver)
    try:
        for row in result["world"]["units"]:
            if (row["owner"], row["prototype_id"]) == (1, 2):
                address = memory.address(shared.units.UNIT_TABLE + row["runtime_id"] * shared.units.UNIT_STRIDE + 36)
                result["morale"].append({"slot": row["runtime_id"], "value": memory.read(address, 1)[0]})
        result["morale"].sort(key=lambda row: row["slot"])
    finally:
        memory.close()
    return result


def place_attackers(driver, vision, directory, opening):
    shared.keys.raw_key(driver, "ctrl+k")
    warning = vision.wait(driver, lambda im: shared.editor_warning(im, vision, 0),
                          directory / "editor-warning.png", 20)
    driver.click(229, 373)
    pointer.move(driver, [20, 20])
    warning_yes = vision.wait(driver, lambda im: shared.editor_warning(im, vision, 1),
                              directory / "editor-warning-yes.png", 20)
    driver.click(510, 402)
    shared.original.stable(driver, vision, directory / "editor-on.png", 20, 1)
    if shared.clean.native(driver)["editor"] != {"active": True, "used": True}:
        raise ProtocolError("Original Comm Jammer Scenario Editor did not activate")

    world = opening
    placement = []
    for slot, prototype, type_name, choice in ((SCOUT, 2, "SCOUT PATROL", (300, 316)),
                                                (ROVER, 64, "SCOUT ROVER", (300, 296))):
        token = type_name.lower().replace(" ", "-")
        menu = shared.clean.open_create(driver, vision, directory, token)
        chooser = vision.wait(driver, lambda im: shared.clean.create_layout(im, vision, False),
                              directory / f"{token}-chooser.png", 20)
        labels = ("UNITY GUNSHIP", "SCOUT ROVER", "ECM SCOUT INFANTRY")
        if slot == ROVER:
            driver.click(839, 465)
            driver.click(839, 465)
            chooser_scrolled = vision.wait(driver, lambda im: rover_picker(im, vision, labels, None),
                                           directory / f"{token}-scrolled.png", 20)
        else:
            chooser_scrolled = None
        driver.click(*choice)
        pointer.move(driver, [20, 20])
        reader = (lambda im: rover_picker(im, vision, labels, type_name)) if slot == ROVER else (
            lambda im: shared.clean.create_layout(im, vision, False, type_name))
        focused = vision.wait(driver, reader, directory / f"{token}-focused.png", 20)
        driver.click(654, 520)
        pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / f"{token}-placed.png", 20, 1)
        updated = shared.clean.full_world(driver)
        placed, = updated["units"][len(world["units"]):]
        if ((placed["runtime_id"], placed["owner"], placed["prototype_id"], placed["home_base_id"],
             placed["x"], placed["y"], placed["movement_spent"]) != (slot, 1, prototype, 0, 19, 67, 0)
                or dict(updated, units=updated["units"][:-1]) != world):
            raise ProtocolError("Original Comm Jammer placement changed more than one homed unit")
        world = updated
        placement.append({"menu": menu, "chooser": chooser, "scrolled": chooser_scrolled,
                          "focused": focused, "unit": placed})
    driver.click(24, 538)
    shared.keys.raw_key(driver, "ctrl+k")
    pointer.move(driver, [20, 20])
    shared.original.stable(driver, vision, directory / "editor-off.png", 20, 1)
    if shared.clean.native(driver)["editor"] != {"active": False, "used": True}:
        raise ProtocolError("Original Comm Jammer Scenario Editor did not deactivate")
    return {"warning": warning, "warning_yes": warning_yes, "actions": placement}, world


def observe(driver, vision, directory, fixture, phase, reader, expected=None):
    frame = directory / f"{phase}.png"
    last_error, previous = None, None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            result = native(driver, fixture)
            if expected is not None and result["world"] != expected:
                raise VisionError("Original Comm Jammer world has not settled")
            with vision.Image.open(frame) as source:
                paint = reader(source)
            result = {"phase": phase, **result, **paint}
            if previous == result:
                return result
            previous = result
        except (ProtocolError, VisionError) as error:
            last_error, previous = error, None
        time.sleep(.25)
    raise VisionError(f"Original Comm Jammer checkpoint {phase} did not settle: {last_error}")


def battle_cards(source, vision, selected, attacker_name, defender_name, jammed):
    output = shared.odds_dialog(vision, source)
    if output["selected"] != selected:
        raise VisionError("Original Comm Jammer Proceed focus has not settled")
    image = source.convert("RGB")
    ocr = vision.vision
    battle = shared.battle
    items = output["locations"]["elements"]
    for identity, name, panel, portrait, color, labels in (
        ("left-faction", "Gaia's Stepdaughters", (4, 569, 123, 763), (12, 578, 115, 697), battle.GAIAN,
         (("GAIA'S", (10, 694, 112, 712)), ("STEPDAUGHTERS", (10, 713, 112, 735)))),
        ("right-faction", "Human Hive", (125, 569, 244, 763), (133, 578, 237, 697), battle.BLUE,
         (("HUMAN HIVE", (130, 694, 241, 715)),)),
    ):
        items.append(element(identity, "panel", name, shared.hud.frame(image, panel, shared.hud.DARK_OUTLINE),
                             "painted-frame"))
        items.append(element(identity + "-portrait", "image", name,
                             shared.spatial.measure_bounds(image, portrait, lambda pixel: pixel not in battle.PANEL_INK),
                             "painted-pixels", identity))
        for index, (label, scope) in enumerate(labels):
            glyph = shared.research.glyph(image, ocr, f"{identity}-label-{index}", scope, color, identity)
            if glyph["label"] != label:
                raise VisionError(f"Original Comm Jammer faction name differs: {label}")
            items.append(glyph)
    for role, label, panel, sprite, color, left, lines in (
        ("attacker", attacker_name, (263, 578, 512, 748), (303, 586, 375, 655), battle.GAIAN, 386,
         ((attacker_name.upper(), (276, 654, 498, 676)),)),
        ("defender", defender_name, (512, 578, 762, 748), (552, 586, 613, 655), battle.BLUE, 633,
         (("HIVE ECM SCOUT", (515, 653, 632, 675)), ("INFANTRY", (541, 675, 609, 695)))
         if defender_name == NAME else (("HIVE SCOUT PATROL", (515, 653, 714, 675)),)),
    ):
        items.append(element(role, "panel", label, shared.hud.frame(image, panel, shared.hud.DARK_OUTLINE),
                             "painted-frame"))
        items.append(element(role + "-sprite", "image", label,
                             shared.spatial.measure_bounds(image, sprite, lambda pixel: pixel not in battle.PANEL_INK),
                             "painted-pixels", role))
        for index, (phrase, scope) in enumerate(lines):
            glyph = shared.research.glyph(image, ocr, f"{role}-name-{index}", scope, color, role)
            if glyph["label"] != phrase:
                raise VisionError(f"Original Comm Jammer expected {phrase}, read {glyph['label']}")
            items.append(glyph)
        for index, caption in enumerate((None, "HAND WEAPONS: 1" if role == "attacker" else "NO ARMOR: 1", None)):
            top = 586 + 14 * index
            area = (left, top, left + 125, top + 14)
            items.append(element(f"{role}-stat-{index}", "text", caption,
                                 bounds(image, area, {battle.TEAL}), "glyph-pixels", role))
        top = 628
        modifier_spec = None
        if role == "attacker" and attacker_name == "Scout Rover":
            modifier_spec = ("mobile-modifier", "MOBILE IN OPEN", "25%")
        if role == "defender" and jammed:
            modifier_spec = ("jammer-modifier", "JAMMER", "50%")
        if modifier_spec is not None:
            identity, description, value = modifier_spec
            scope = (left, top, left + 125, top + 14)
            modifier = shared.research.glyph(image, ocr, identity, scope, battle.TEAL, role)
            if description not in modifier["label"] or value not in modifier["label"]:
                raise VisionError(f"Original Comm Jammer modifier differs: {modifier['label']}")
            items.append(modifier)
            top += 14
        gold = {battle.GOLD, (184, 192, 96)}
        for field, y in (("strength", top), ("power", top + 14)):
            scope = (left, y, left + 125, y + 14)
            shades = {color for _, color in image.crop(scope).getcolors() or ()} & gold
            if len(shades) != 1:
                raise VisionError(f"Original Comm Jammer {field} does not have a recognized paint color")
            active, = shades
            reading = text(image, scope, active, ocr, compact=True)
            if not reading.replace(".", "").isdigit():
                raise VisionError(f"Original Comm Jammer expected numeric {field}, read {reading}")
            items.append(element(f"{role}-{field}", "text", f"{field.upper()}: {reading}",
                                 bounds(image, scope, gold | {battle.TEAL}), "glyph-pixels", role, value=reading))
    return output


def map_actor(source, vision, expected_name=None):
    output = shared.map_layout(source, vision)
    if expected_name is not None:
        unit, = [row["label"] for row in output["locations"]["elements"] if row["id"] == "current-unit"]
        if unit != expected_name.upper():
            raise VisionError(f"Original Comm Jammer selected {unit}, expected {expected_name}")
    return output


def promotion(source, vision, attacker):
    image = source.convert("RGB")
    ocr = vision.vision
    ink = (92, 124, 188)
    boxes = ((399, 260, 621, 281), (383, 288, 843, 311), (383, 311, 843, 332))
    labels = [text(image, box, ink, ocr) for box in boxes]
    if (labels[0] != "SECURITY CHIEF" or f"OUR {attacker.upper()}" not in labels[1]
            or "ACHIEVED DISCIPLINED STATUS" not in labels[2]
            or shared.setup.contrasted(ocr, image, (490, 422, 532, 442), dark=True) != "OK"):
        raise VisionError(f"Original Comm Jammer victory notice differs: {labels}")
    items = [
        element("dialog", "dialog", labels[0], bounds(image, (168, 250, 856, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        element("illustration", "image", None, bounds(image, (175, 285, 381, 410), {(30, 53, 30)}),
                "painted-illustration-frame", "dialog"),
        element("ok", "button", "OK", bounds(image, (175, 417, 853, 451), shared.spatial.CONTROL_FILL),
                "painted-control", "dialog"),
        element("ok-label", "text", "OK", bounds(image, (490, 422, 532, 442), {shared.SPECIAL.BLACK}),
                "glyph-pixels", "ok"),
    ]
    for index, (caption, scope) in enumerate(zip(labels, boxes, strict=True)):
        items.append(element(f"line-{index}", "text", caption, bounds(image, scope, {ink}), "glyph-pixels", "dialog"))
    return {"locations": shared.trance.layout(image, items)}


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    slot, design = config["attacker_slot"], config["defender_prototype"]
    if slot not in (SCOUT, ROVER) or design not in (2, DESIGN):
        raise ProtocolError("Original Comm Jammer fixture requires a declared Scout or Rover and defender")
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
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        driver.click(725, 524)
        pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / "done.png", 20, 1)
        if shared.clean.full_world(driver) != opening["world"] or shared.trance.design_state(driver, False)[0] != designs:
            raise ProtocolError("Original Comm Jammer Workshop changed a world field or lost its design")
        placement, world = place_attackers(driver, vision, directory, opening["world"])
        preference_frame = directory / "confirm-odds.png"
        shared.empath.preferences(driver, vision, preference_frame)
        with vision.Image.open(preference_frame) as source:
            preferences = shared.preference_layout(source, vision)
        if not any(row["role"] == "checkbox" and row["label"] == "CONFIRM ODDS BEFORE ATTACKING." and row["selected"]
                   for row in preferences["elements"]):
            raise ProtocolError("Original Comm Jammer confirmation preference is not set")

        trace = []

        def point(phase, reader, expected=None):
            row = observe(driver, vision, directory, fixture, phase, reader, expected)
            if row["editor"] != {"active": False, "used": True} or row["energy"] != opening["energy"]:
                raise ProtocolError("Original Comm Jammer attack changed editor state or a faction treasury")
            trace.append(row)
            return row

        roster = point("units-at-home", lambda im: map_actor(im, vision, "Scout Rover"), world)
        if roster["selection"] != [1, ROVER]:
            raise ProtocolError("Original Comm Jammer fixture placed the wrong active Rover")
        if slot == SCOUT:
            driver.click(*config["scout_selection"])
            pointer.move(driver, [20, 20])
        world = install_defender(driver, world, fixture, design, designs[-1])
        shared.original.seed_control(driver, fixture["seed_before_encounter"])
        attacker_name = world["units"][slot]["prototype_name"]
        defender_name = world["units"][DEFENDER]["prototype_name"]
        prepared = point("prepared", lambda im: map_actor(im, vision, attacker_name), world)
        if prepared["selection"] != [1, slot]:
            raise ProtocolError("Original Comm Jammer selected a different ground unit")
        shared.keys.raw_key(driver, config["attack_key"])
        point("spotted", lambda im: shared.spotted(im, vision, defender_name), world)

        def clear(im):
            try:
                shared.spotted(im, vision, defender_name)
            except VisionError:
                return True
            raise VisionError("Original Comm Jammer spotting footer has not cleared")

        vision.wait(driver, clear, directory / "spotting-cleared.png", 20)
        shared.keys.raw_key(driver, config["attack_key"])
        expected = deepcopy(world)
        expected["units"][slot]["movement_spent"] = 3
        jammed = slot == ROVER and design == DESIGN
        quote = point("odds", lambda im: battle_cards(im, vision, 0, attacker_name, defender_name, jammed), expected)
        shared.keys.raw_key(driver, "Down")
        selected = point("proceed-selected", lambda im: battle_cards(im, vision, 1, attacker_name, defender_name,
                                                                    jammed), expected)
        if selected["odds"] != quote["odds"]:
            raise ProtocolError("Original Comm Jammer Proceed selection changed its odds")
        shared.keys.raw_key(driver, "Return")
        point("promotion", lambda im: promotion(im, vision, attacker_name))
        driver.click(510, 432)
        pointer.move(driver, [20, 20])
        for stage in ("milestone", "gallery"):
            point(stage, lambda im: {"locations": shared.trance.milestone_layout(im.convert("RGB"), vision, stage)})
            driver.click(925, 759)
            pointer.move(driver, [20, 20])
        settled = point("resolved", lambda im: map_actor(im, vision))
        resolved = settled["world"]
        expected["units"].pop(DEFENDER)
        if len(expected["units"]) != len(resolved["units"]) or settled["battle_view"]["hud_mode"]:
            raise ProtocolError("Original Comm Jammer battle did not end with exactly one removed defender")
        for row, actual in zip(expected["units"], resolved["units"], strict=True):
            previous_slot = row["runtime_id"]
            if previous_slot > DEFENDER:
                row["runtime_id"] -= 1
            if previous_slot == slot:
                row.update({key: actual[key] for key in ("x", "y", "damage", "movement_spent")})
        if expected != resolved:
            raise ProtocolError("Original Comm Jammer battle changed an additional observed world field")
        result = {"opening": opening, "workshop": workshop, "designs": designs, "placement": placement,
                  "odds_preferences": preferences, "trace": trace}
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
        raise ProtocolError("Undeclared original Workshop Comm Jammer request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, result = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Comm Jammer runtime differs across independent cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": result})
    if initial != fingerprint():
        raise ProtocolError("Original Comm Jammer inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Comm Jammer trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
