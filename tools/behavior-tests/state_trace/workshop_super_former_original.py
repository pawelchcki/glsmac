#!/usr/bin/env python3
"""Trace original stock and Super Former farm construction on the same tile."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import workshop_aaa_tracking_original as shared
from state_trace import workshop_comm_jammer_original as chooser
from ui import ingame_menu_locations_original as menu_locations, ingame_menu_vision as menus
from ui import workshop_production_original as production
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-super-former.json"
DOCUMENT = DIRECTORY / "design-workshop-super-former.md"
STOCK, SUPER, FORMER = 1, 127, 7
HOME, WORK = (19, 67), (20, 68)
RECIPE = (0, 18, 0, 1)
NAMES = {STOCK: "Formers", SUPER: "Super Formers"}
FARM = 0x8000


def fingerprint():
    digest = hashlib.sha256((chooser.fingerprint() + production.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT, Path(menu_locations.__file__), Path(menus.__file__)):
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
    if base.count(marker) != 1 or fixture["gaian_added_technologies"] != ["EcoEng2"]:
        raise ProtocolError("Original Super Former probe requires the declared Gaian technology source")
    updated = base.replace(marker, b"TECH, Ecology, TECH, EcoEng2, SOCIAL,")
    gaia.write_bytes(updated)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(), "gaian_original_sha256": hashlib.sha256(base).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(updated).hexdigest()}


def author(driver, vision, directory, controls):
    stages = ("open-workshop", "select-stock-former", "open-ability-picker", "focus-super-former",
              "choose-super-former", "apply-design")
    trace = []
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
            expected_slot = 64 if phase == "open-workshop" else SUPER if phase == "apply-design" else STOCK
            expected_flag = int(phase in ("choose-super-former", "apply-design"))
            recipe = (0, 0, 0, 1) if phase == "open-workshop" else RECIPE
            roster = [(SUPER, NAMES[SUPER], 1)] if phase == "apply-design" else []
            if ((draft["slot"], draft["ability_flags"]) != (expected_slot, expected_flag)
                    or tuple(draft[field] for field in shared.trance.COMPONENTS) != recipe
                    or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != roster):
                raise VisionError("Original Super Former draft or roster has not settled")
            if phase in ("open-ability-picker", "focus-super-former"):
                items = shared.eligibility.ability_picker(image, vision.vision)
                rows = [item for item in items if item["role"] == "option"]
                if ([row["label"] for row in rows] != ["NO SPECIAL ABILITY", "SUPER FORMER: TERRAFORM RATE DOUBLED"]
                        or [row["row"] for row in rows if row["selected"]] != [int(phase == "focus-super-former")]):
                    raise VisionError("Original Super Former ability rows or focus differ")
                render = None
            else:
                items, render = shared.research.workshop_layout(driver, frame, image, vision)
            return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": shared.trance.layout(image, items)}
        trace.append(vision.wait(driver, read, frame, 25))
    return trace, trace[-1]["designs"]


def place(driver, vision, directory, before, prototype):
    shared.keys.raw_key(driver, "ctrl+k")
    no = vision.wait(driver, lambda im: shared.editor_warning(im, vision, 0), directory / "editor-warning.png", 20)
    driver.click(229, 373)
    shared.pointer.move(driver, [20, 20])
    yes = vision.wait(driver, lambda im: shared.editor_warning(im, vision, 1),
                      directory / "editor-warning-yes.png", 20)
    driver.click(510, 402)
    shared.original.stable(driver, vision, directory / "editor-on.png", 20, 1)
    if shared.clean.native(driver)["editor"] != {"active": True, "used": True}:
        raise ProtocolError("Original Super Former Scenario Editor did not activate")
    menu = shared.clean.open_create(driver, vision, directory, "former")
    initial = vision.wait(driver, lambda im: shared.clean.create_layout(im, vision, False),
                          directory / "create-opening.png", 20)
    if prototype == SUPER:
        labels = ("UNITY GUNSHIP", "SUPER FORMERS")
        driver.click(839, 465)
        driver.click(839, 465)
        def read_scrolled(source, selected):
            paint = chooser.rover_picker(source, vision, labels, selected)
            image = source.convert("RGB")
            thumb = next(item for item in paint["elements"] if item["id"] == "scroll-thumb")
            thumb["bounds"] = bounds(image, (831, 418, 851, 471), {(53, 61, 115), (17, 50, 79)})
            return paint

        scrolled = vision.wait(driver, lambda im: read_scrolled(im, None),
                               directory / "create-scrolled.png", 20)
        driver.click(300, 296)
        read_choice = lambda im: read_scrolled(im, NAMES[SUPER].upper())
    else:
        scrolled = None
        driver.click(300, 296)
        read_choice = lambda im: shared.clean.create_layout(im, vision, False, NAMES[STOCK].upper())
    shared.pointer.move(driver, [20, 20])
    focused = vision.wait(driver, read_choice, directory / "create-focused.png", 20)
    driver.click(654, 520)
    shared.pointer.move(driver, [20, 20])
    shared.original.stable(driver, vision, directory / "placed.png", 20, 1)
    world = shared.clean.full_world(driver)
    placed, = world["units"][len(before["units"]):]
    if ((placed["runtime_id"], placed["owner"], placed["prototype_id"], placed["home_base_id"],
         (placed["x"], placed["y"]), placed["movement_spent"]) != (FORMER, 1, prototype, 0, HOME, 0)
            or dict(world, units=world["units"][:-1]) != before):
        raise ProtocolError("Original Super Former editor changed more than one homed Former")
    driver.click(24, 538)
    shared.keys.raw_key(driver, "ctrl+k")
    shared.pointer.move(driver, [20, 20])
    shared.original.stable(driver, vision, directory / "editor-off.png", 20, 1)
    if shared.clean.native(driver)["editor"] != {"active": False, "used": True}:
        raise ProtocolError("Original Super Former Scenario Editor did not deactivate")
    return {"warning": no, "warning_yes": yes, "menu": menu, "opening": initial, "scrolled": scrolled,
            "focused": focused, "unit": placed}, world


def native(driver):
    state = shared.clean.native(driver)
    memory = shared.original.NativeMemory(driver)
    try:
        state["selection"] = [memory.image_word(field, signed=True) for field in
                              (production.MAP_MODE, production.MAP_SELECTION)]
    finally:
        memory.close()
    census = shared.tiles.tiles_at_checkpoint(driver, state["world"]["map"])
    points = []
    for row in census["tiles"]:
        if tuple(row[1:3]) in (HOME, WORK):
            tile = dict(zip(census["tile_columns"], row, strict=True))
            tile["farm"] = bool(tile["items"] & FARM)
            points.append(tile)
    state["tiles"] = points
    return state


def observe(driver, vision, directory, phase, turn, painter, expected=None):
    deadline = time.monotonic() + 32
    previous, failure = None, None
    frame = directory / f"{phase}.png"
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver)
            if state["world"]["turn"] != turn or expected is not None and state["world"] != expected:
                raise VisionError("Original Super Former world has not settled")
            with vision.Image.open(frame) as source:
                paint = painter(source.convert("RGB"), state)
            point = {"phase": phase, **state, **paint}
            if point == previous:
                return point
            previous = point
        except (ProtocolError, VisionError) as error:
            previous, failure = None, error
        time.sleep(.25)
    raise VisionError(f"Original Super Former checkpoint {phase} did not settle: {failure}")


def terraform_menu(image, reader, expects_child):
    menu = menu_locations.observe(image, reader)
    if len(menu["headers"]) != 9 or bool(menu["child"]) != expects_child:
        raise VisionError("Original Super Former menu has not reached the requested layer")
    items = [element("main-menu", "menu", "Main menu", menu["menu_bounds"], "painted-menu")]
    for index, header in enumerate(menu["headers"]):
        identity = f"header-{index}"
        items.extend((element(identity, "option", header["label"], header["bounds"],
                              "painted-control", "main-menu", selected=header["active"]),
                      element(identity + "-label", "text", header["label"], header["glyph_bounds"],
                              "glyph-pixels", identity)))
    if expects_child:
        child = menu["child"]
        if child["parent_index"] != 5:
            raise VisionError("Original Super Former menu opened a different category")
        items.append(element("terraform", "menu", "Terraform", child["bounds"], "painted-menu", "header-5"))
        for index, row in enumerate(child["rows"]):
            if not row.get("label"):
                continue
            identity = f"terraform-row-{index}"
            items.extend((element(identity, "option", row["label"], row["bounds"], "painted-control", "terraform",
                                  tone=row["tone"]),
                          element(identity + "-label", "text", row["label"], row["glyph_bounds"],
                                  "glyph-pixels", identity)))
            if row["right_glyph_bounds"] is not None:
                shortcut = None
                if row["label"].startswith("CULTIVATE FARM"):
                    color = next(color for color, tone in menus.IngameMenuVision.FONTS.items() if tone == row["tone"])
                    shortcut = text(image, tuple(row["right_glyph_bounds"]), color, reader.vision, compact=True)
                    if shortcut != "F":
                        raise VisionError("Original Cultivate Farm shortcut differs from its paint")
                items.append(element(identity + "-shortcut", "text", shortcut, row["right_glyph_bounds"],
                                     "glyph-pixels", identity))
    return {"locations": shared.trance.layout(image, items), "menu": menu}


def map_layout(image, state, vision, prototype, worker_visible):
    green, orange = shared.hud.GREEN_TEXT, shared.hud.ORANGE_TEXT
    ink = shared.battle.TEAL
    ocr = vision.vision
    items = [
        element("tile-pane", "panel", "Tile pane", bounds(image, (138, 568, 242, 701), {shared.hud.GREEN_OUTLINE}),
                "painted-frame"),
        element("unit-pane", "panel", "Unit pane", bounds(image, (2, 568, 137, 760), {shared.hud.GREEN_OUTLINE}),
                "painted-frame"),
        element("turn-complete", "button", "TURN COMPLETE", bounds(image, (780, 569, 1019, 598), {orange}),
                "painted-outline"),
        shared.research.glyph(image, ocr, "turn-label", (810, 573, 977, 594), orange, "turn-complete"),
        shared.research.glyph(image, ocr, "mission-year", (784, 726, 901, 741), ink),
    ]
    if worker_visible:
        actor = state["world"]["units"][FORMER]
        tile = next(row for row in state["tiles"] if (row["x"], row["y"]) == (actor["x"], actor["y"]))
        statuses = (
            ("unit-name", (8, 634, 136, 653), "unit-pane", green),
            ("unit-stats", (8, 653, 136, 667), "unit-pane", green),
            ("home-base", (8, 667, 113, 682), "unit-pane", green),
            ("unit-moves", (8, 681, 116, 695), "unit-pane", (255, 0, 0) if actor["movement_spent"] else green),
            ("orders", (8, 695, 136, 709), "unit-pane", green),
            ("tile-height", (142, 620, 239, 635), "tile-pane", green),
            ("tile-terrain", (142, 634, 239, 651), "tile-pane", green),
        )
        for identity, box, parent, color in statuses:
            items.append(shared.research.glyph(image, ocr, identity, box, color, parent))
        unit = next(row for row in items if row["id"] == "unit-name")
        if unit["label"] != NAMES[prototype].upper():
            raise VisionError(f"Original Super Former selected {unit['label']}")
        coords = (180, 673, 241, 698)
        position = text(image, coords, green, ocr, compact=True)
        if position != f"({actor['x']},{actor['y']})":
            raise VisionError("Original Super Former tile pane does not identify the worker tile")
        items.extend((
            element("tile-coordinates", "text", position, bounds(image, coords, {green}), "glyph-pixels", "tile-pane"),
            element("tile-thumbnail", "image", "Terrain thumbnail", shared.spatial.measure_bounds(
                image, (144, 575, 237, 623), lambda pixel: pixel not in shared.battle.PANEL_INK and
                pixel not in {shared.hud.GREEN_OUTLINE, (21, 41, 24), (49, 78, 44)}),
                "painted-pixels", "tile-pane"),
        ))
        if actor["order_code"] == 4:
            items.append(shared.research.glyph(image, ocr, "turns-to-go", (10, 709, 124, 725),
                                                (255, 255, 0), "unit-pane"))
        if tile["farm"]:
            farm = shared.research.glyph(image, ocr, "farm-improvement", (144, 651, 239, 668), green, "tile-pane")
            if farm["label"] != "FARM":
                raise VisionError("Original Super Former tile pane does not paint its native Farm improvement")
            items.append(farm)
    return {"locations": shared.trance.layout(image, items)}


def work_site(state):
    return next(row for row in state["tiles"] if (row["x"], row["y"]) == WORK)


def capture(args, case, directory):
    config = case["input"]
    prototype = config["prototype"]
    if prototype not in NAMES:
        raise ProtocolError("Original Super Former worker was not declared")
    with ExitStack() as close:
        observer = shared.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = shared.pods.ColonyVision()
        close.callback(vision.vision.close)
        menu_reader = menus.IngameMenuVision()
        close.callback(menu_reader.vision.close)
        driver = shared.original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", config["fixture"])
        shared.original.setup(driver, observer, vision, directory, config["fixture"]["reference_rng_seed"])
        opening = native(driver)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        driver.click(295, 524)
        shared.pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / "done.png", 20, 1)
        if (shared.clean.full_world(driver) != opening["world"] or
                shared.trance.design_state(driver, False)[0] != designs):
            raise ProtocolError("Original Super Former Workshop changed the world or lost its recipe")
        placement, world = place(driver, vision, directory, opening["world"], prototype)
        trace = []

        def point(phase, turn, visible=True, expected=None, paint=None):
            painter = paint or (lambda image, state: map_layout(image, state, vision, prototype, visible))
            observed = observe(driver, vision, directory, phase, turn, painter, expected)
            if observed["editor"] != {"active": False, "used": True}:
                raise ProtocolError("Original Super Former terrain input occurred inside the Scenario Editor")
            actor = observed["world"]["units"][FORMER]
            if ((actor["runtime_id"], actor["owner"], actor["home_base_id"], actor["prototype_id"], actor["damage"])
                    != (FORMER, 1, 0, prototype, 0)):
                raise ProtocolError("Original Super Former worker identity or home changed")
            trace.append(observed)
            return observed

        placed = point("placed-at-home", 1, expected=world)
        if placed["selection"] != [1, FORMER] or work_site(placed)["items"] & (FARM | 3):
            raise ProtocolError("Original Super Former fixture did not start with an empty neighboring work tile")
        shared.keys.raw_key(driver, config["move_key"])
        moved = deepcopy(world)
        moved["units"][FORMER].update(x=WORK[0], y=WORK[1], movement_spent=3)
        point("moved-to-site", 1, False, moved)
        shared.original.timing.hold_units(driver)
        held = deepcopy(moved)
        held["units"][0]["order_code"] = 2
        point("scout-held", 1, False, held)
        production.opening.next_turn(driver, vision, directory, "ready-work-turn", 2)
        ready = point("ready-to-work", 2)
        worker = ready["world"]["units"][FORMER]
        if ((worker["x"], worker["y"], worker["movement_spent"], worker["order_code"], worker["work"])
                != (*WORK, 0, 0, 0) or work_site(ready)["farm"] or ready["selection"] != [1, FORMER]):
            raise ProtocolError("Original Super Former was not ready on the declared bare work tile")
        driver.click(60, 539)
        point("open-main-menu", 2, expected=ready["world"], paint=lambda im, state: terraform_menu(im, menu_reader, False))
        driver.click(27, 447)
        opened = point("terraform-menu", 2, expected=ready["world"],
                       paint=lambda im, state: terraform_menu(im, menu_reader, True))
        row, = [row for row in opened["menu"]["child"]["rows"] if row.get("label", "").startswith("CULTIVATE FARM")]
        estimate = re.fullmatch(r"CULTIVATE FARM \((\d+) TURNS?\)", row["label"])
        if row["tone"] != "light" or estimate is None:
            raise ProtocolError("Original Terraform menu did not expose an enabled Farm duration")
        duration = int(estimate[1])
        left, top, right, bottom = row["bounds"]
        driver.click((left + right) // 2, (top + bottom) // 2)
        shared.pointer.move(driver, [20, 20])
        assigned = point("farm-assigned", 2)
        expected = deepcopy(ready["world"])
        worker_work = assigned["world"]["units"][FORMER]["work"]
        expected["units"][FORMER].update(order_code=4, movement_spent=3, work=worker_work)
        if not worker_work or assigned["world"] != expected or work_site(assigned)["farm"]:
            raise ProtocolError("Original Farm order changed an additional world field")
        completed = None
        for turn in range(3, 6):
            phase = f"work-turn-{2100 + turn}"
            production.opening.next_turn(driver, vision, directory, phase + "-advance", turn)
            checkpoint = point(phase, turn)
            current = checkpoint["world"]["units"][FORMER]
            if (current["x"], current["y"]) != WORK:
                raise ProtocolError("Original Former left its declared work tile")
            if work_site(checkpoint)["farm"]:
                if (current["order_code"], current["work"]) != (0, 0) or turn != duration + 1:
                    raise ProtocolError("Original Farm completion does not match the quoted duration")
                completed = turn
                break
            if current["order_code"] != 4 or current["work"] <= worker_work:
                raise ProtocolError("Original Former did not accrue work while the Farm remained unfinished")
            worker_work = current["work"]
        if completed is None:
            raise ProtocolError("Original Former did not complete the Farm by the declared turn limit")
        result = {"opening": opening, "workshop": workshop, "designs": designs, "placement": placement,
                  "farm_menu_duration": duration, "farm_completed_mission_year": 2100 + completed, "trace": trace}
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
        raise ProtocolError("Undeclared original Super Former request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Super Former runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Super Former inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Super Former trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
