#!/usr/bin/env python3
"""Trace original Fungicide Tanks and ordinary fungus removal on a shared tile."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import workshop_super_former_original as work
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-fungicide-tanks.json"
DOCUMENT = DIRECTORY / "design-workshop-fungicide-tanks.md"
SHARED = work.shared
STOCK, FUNGICIDAL, ACTOR = 1, 65, 7
HOME, SITE = (19, 67), (20, 68)
NAME = {STOCK: "Formers", FUNGICIDAL: "Fungicidal Formers"}
FLAGS, FUNGUS, ROW_BYTES = 1 << 13, 0x20, 44
RECIPE = (0, 18, 0, 1)
REMOVE_ORDER = 14


def fingerprint():
    digest = hashlib.sha256(work.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def fungal_map():
    data = bytearray(SHARED.original.base.arid_map())
    x, y = SITE
    fields = 15 + 0xaa4 + ROW_BYTES * (y * 20 + x // 2) + 8
    if struct.unpack_from("<I", data, fields)[0]:
        raise ProtocolError("Original fungus source requires an empty tile record")
    struct.pack_into("<I", data, fields, FUNGUS)
    return bytes(data)


def source_fixture(game, fixture):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = fungal_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    initial = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if initial.count(marker) != 1 or fixture["gaian_added_technologies"] != ["Fossil"]:
        raise ProtocolError("Original Fungicide Tanks probe requires the declared Gaian technology source")
    updated = initial.replace(marker, b"TECH, Ecology, TECH, Fossil, SOCIAL,")
    gaia.write_bytes(updated)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(initial).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(updated).hexdigest()}


def author(driver, vision, directory, controls):
    stages = ("open-workshop", "select-stock-former", "open-ability-picker", "focus-fungicide",
              "choose-fungicide", "apply-existing")
    expected = ((66, FLAGS), (STOCK, 0), (STOCK, 0), (STOCK, 0), (STOCK, FLAGS), (FUNGICIDAL, FLAGS))
    roster = [(64, "Missile Squad", 0), (FUNGICIDAL, NAME[FUNGICIDAL], FLAGS)]
    trace = []
    for phase, control, native_draft in zip(stages, controls, expected, strict=True):
        if isinstance(control, str):
            SHARED.keys.raw_key(driver, control)
        else:
            driver.click(*control)
        SHARED.pointer.move(driver, [20, 20])
        frame = directory / f"{phase}.png"

        def read(source):
            image = source.convert("RGB")
            designs, draft = SHARED.trance.design_state(driver, True)
            if ((draft["slot"], draft["ability_flags"]) != native_draft
                    or tuple(draft[field] for field in SHARED.trance.COMPONENTS) != RECIPE
                    or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != roster):
                raise VisionError("Original Fungicide Tanks draft or reused design roster differs")
            if phase in ("open-ability-picker", "focus-fungicide"):
                items = SHARED.eligibility.ability_picker(image, vision.vision)
                rows = [item for item in items if item["role"] == "option"]
                if ([row["label"] for row in rows] != ["NO SPECIAL ABILITY", "FUNGICIDE TANKS: CLEAR FUNGUS AT DOUBLE SPEED"]
                        or [row["row"] for row in rows if row["selected"]] != [int(phase == "focus-fungicide")]):
                    raise VisionError("Original Fungicide Tanks ability rows or focus differ")
                render = None
            else:
                items, render = SHARED.research.workshop_layout(driver, frame, image, vision)
            return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": SHARED.trance.layout(image, items)}
        trace.append(vision.wait(driver, read, frame, 25))
    return trace, trace[-1]["designs"]


def place(driver, vision, directory, before, prototype):
    if prototype == STOCK:
        return work.place(driver, vision, directory, before, prototype)
    SHARED.keys.raw_key(driver, "ctrl+k")
    no = vision.wait(driver, lambda im: SHARED.editor_warning(im, vision, 0), directory / "editor-warning.png", 20)
    driver.click(229, 373)
    SHARED.pointer.move(driver, [20, 20])
    yes = vision.wait(driver, lambda im: SHARED.editor_warning(im, vision, 1),
                      directory / "editor-warning-yes.png", 20)
    driver.click(510, 402)
    SHARED.original.stable(driver, vision, directory / "editor-on.png", 20, 1)
    if SHARED.clean.native(driver)["editor"] != {"active": True, "used": True}:
        raise ProtocolError("Original Fungicide Tanks Scenario Editor did not activate")
    menu = SHARED.clean.open_create(driver, vision, directory, "former")
    initial = vision.wait(driver, lambda im: SHARED.clean.create_layout(im, vision, False),
                          directory / "create-opening.png", 20)
    labels = ("UNITY GUNSHIP", "MISSILE SQUAD", "FUNGICIDAL FORMERS")
    driver.click(839, 465)
    driver.click(839, 465)
    read = work.chooser.rover_picker
    scrolled = vision.wait(driver, lambda im: read(im, vision, labels, None),
                           directory / "create-scrolled.png", 20)
    driver.click(300, 316)
    SHARED.pointer.move(driver, [20, 20])
    focused = vision.wait(driver, lambda im: read(im, vision, labels, NAME[FUNGICIDAL].upper()),
                          directory / "create-focused.png", 20)
    driver.click(654, 520)
    SHARED.pointer.move(driver, [20, 20])
    SHARED.original.stable(driver, vision, directory / "placed.png", 20, 1)
    world = SHARED.clean.full_world(driver)
    placed, = world["units"][len(before["units"]):]
    if ((placed["runtime_id"], placed["owner"], placed["prototype_id"], placed["home_base_id"],
         (placed["x"], placed["y"]), placed["movement_spent"]) != (ACTOR, 1, prototype, 0, HOME, 0)
            or dict(world, units=world["units"][:-1]) != before):
        raise ProtocolError("Original Fungicide Tanks editor changed more than one homed Former")
    driver.click(24, 538)
    SHARED.keys.raw_key(driver, "ctrl+k")
    SHARED.pointer.move(driver, [20, 20])
    SHARED.original.stable(driver, vision, directory / "editor-off.png", 20, 1)
    if SHARED.clean.native(driver)["editor"] != {"active": False, "used": True}:
        raise ProtocolError("Original Fungicide Tanks Scenario Editor did not deactivate")
    return {"warning": no, "warning_yes": yes, "menu": menu, "opening": initial, "scrolled": scrolled,
            "focused": focused, "unit": placed}, world


def fungus(tile):
    return bool(tile["items"] & FUNGUS)


def menu_layout(image, reader, child):
    state = work.terraform_menu(image, reader, child)
    if child:
        choices = [(index, row) for index, row in enumerate(state["menu"]["child"]["rows"])
                   if row.get("label", "").startswith("REMOVE FUNGUS")]
        if len(choices) != 1:
            raise VisionError("Original Terraform menu lacks one Remove Fungus row")
        index, row = choices[0]
        if row["tone"] != "light" or row["right_glyph_bounds"] is None:
            raise VisionError("Original Remove Fungus is unavailable")
        color = next(ink for ink, tone in work.menus.IngameMenuVision.FONTS.items() if tone == row["tone"])
        shortcut = text(image, tuple(row["right_glyph_bounds"]), color, reader.vision, compact=True)
        if shortcut != "F":
            raise VisionError("Original Remove Fungus shortcut does not match the original paint")
        original = next(item for item in state["locations"]["elements"]
                        if item["id"] == f"terraform-row-{index}-shortcut")
        original["label"] = shortcut
        state["remove_fungus"] = {"row": index, **row}
    return state


def map_layout(image, state, vision, prototype, visible):
    output = work.map_layout(image, state, vision, STOCK, False)
    if not visible:
        return output
    actor = state["world"]["units"][ACTOR]
    tile = next(row for row in state["tiles"] if (row["x"], row["y"]) == (actor["x"], actor["y"]))
    green = SHARED.hud.GREEN_TEXT
    ocr = vision.vision
    items = output["locations"]["elements"]
    for identity, scope, parent, color in (
        ("unit-name", (8, 634, 136, 653), "unit-pane", green),
        ("unit-stats", (8, 653, 136, 667), "unit-pane", green),
        ("home-base", (8, 667, 113, 682), "unit-pane", green),
        ("unit-moves", (8, 681, 116, 695), "unit-pane", (255, 0, 0) if actor["movement_spent"] else green),
        ("orders", (8, 695, 136, 709), "unit-pane", green),
        ("tile-height", (142, 620, 239, 635), "tile-pane", green),
        ("tile-terrain", (142, 634, 239, 651), "tile-pane", green),
    ):
        items.append(SHARED.research.glyph(image, ocr, identity, scope, color, parent))
    unit = next(item for item in items if item["id"] == "unit-name")
    if unit["label"] != NAME[prototype].upper():
        raise VisionError(f"Original Fungicide Tanks HUD shows a different unit: {unit['label']}")
    coords = (180, 673, 241, 698)
    position = text(image, coords, green, ocr, compact=True)
    if position != f"({actor['x']},{actor['y']})":
        raise VisionError("Original Fungicide Tanks tile pane differs from the tracked unit")
    items.extend((
        element("tile-coordinates", "text", position, bounds(image, coords, {green}), "glyph-pixels", "tile-pane"),
        element("tile-thumbnail", "image", "Terrain thumbnail", SHARED.spatial.measure_bounds(
            image, (144, 575, 237, 623), lambda pixel: pixel not in SHARED.battle.PANEL_INK
            and pixel not in {SHARED.hud.GREEN_OUTLINE, (21, 41, 24), (49, 78, 44)}), "painted-pixels", "tile-pane"),
    ))
    plant_box = (144, 651, 239, 668)
    has_ink = green in {color for _, color in image.crop(plant_box).getcolors() or ()}
    if fungus(tile):
        plant = SHARED.research.glyph(image, ocr, "xenofungus", plant_box, green, "tile-pane")
        if plant["label"] != "XENOFUNGUS":
            raise VisionError("Original Fungicide Tanks terrain pane lacks the native Xenofungus label")
        items.append(plant)
    elif has_ink:
        raise VisionError("Original Fungicide Tanks site retained a painted tile improvement")
    if actor["order_code"] == REMOVE_ORDER:
        items.append(SHARED.research.glyph(image, ocr, "turns-to-go", (10, 709, 124, 725), (255, 255, 0), "unit-pane"))
    return output


def capture(args, case, directory):
    config = case["input"]
    prototype = config["prototype"]
    if prototype not in NAME:
        raise ProtocolError("Original Fungicide Tanks worker was not declared")
    with ExitStack() as close:
        observer = SHARED.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = SHARED.pods.ColonyVision()
        close.callback(vision.vision.close)
        menu_reader = work.menus.IngameMenuVision()
        close.callback(menu_reader.vision.close)
        driver = SHARED.original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", config["fixture"])
        SHARED.original.setup(driver, observer, vision, directory, config["fixture"]["reference_rng_seed"])
        opening = work.native(driver)
        if not fungus(work.work_site(opening)):
            raise ProtocolError("Original map loader did not retain the declared fungus at the work site")
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        driver.click(295, 524)
        SHARED.pointer.move(driver, [20, 20])
        SHARED.original.stable(driver, vision, directory / "done.png", 20, 1)
        if SHARED.clean.full_world(driver) != opening["world"] or SHARED.trance.design_state(driver, False)[0] != designs:
            raise ProtocolError("Original Fungicide Tanks Workshop changed the world or lost a design")
        placement, world = place(driver, vision, directory, opening["world"], prototype)
        trace = []

        def point(phase, turn, visible=True, expected=None, paint=None):
            renderer = paint or (lambda image, state: map_layout(image, state, vision, prototype, visible))
            observed = work.observe(driver, vision, directory, phase, turn, renderer, expected)
            if observed["editor"] != {"active": False, "used": True}:
                raise ProtocolError("Original Fungicide Tanks control occurred inside the Scenario Editor")
            actor = observed["world"]["units"][ACTOR]
            if ((actor["runtime_id"], actor["owner"], actor["home_base_id"], actor["prototype_id"], actor["damage"])
                    != (ACTOR, 1, 0, prototype, 0)):
                raise ProtocolError("Original Fungicide Tanks worker identity or home changed")
            observed["fungus_at_site"] = fungus(work.work_site(observed))
            trace.append(observed)
            return observed

        home = point("placed-at-home", 1, expected=world)
        if home["selection"] != [1, ACTOR] or not home["fungus_at_site"] or work.work_site(home)["items"] & 3:
            raise ProtocolError("Original Fungicide Tanks fixture needs its declared unoccupied patch")
        SHARED.keys.raw_key(driver, config["move_key"])
        moved = deepcopy(world)
        moved["units"][ACTOR].update(x=SITE[0], y=SITE[1], movement_spent=3)
        point("moved-to-fungus", 1, False, moved)
        SHARED.original.timing.hold_units(driver)
        held = deepcopy(moved)
        held["units"][0]["order_code"] = 2
        point("scout-held", 1, False, held)
        work.production.opening.next_turn(driver, vision, directory, "ready-work-turn", 2)
        ready = point("ready-to-work", 2)
        worker = ready["world"]["units"][ACTOR]
        if ((worker["x"], worker["y"], worker["movement_spent"], worker["order_code"], worker["work"])
                != (*SITE, 0, 0, 0) or not ready["fungus_at_site"] or ready["selection"] != [1, ACTOR]):
            raise ProtocolError("Original Fungicide Tanks worker was not ready on the declared Xenofungus")
        driver.click(60, 539)
        point("open-main-menu", 2, expected=ready["world"], paint=lambda im, state: menu_layout(im, menu_reader, False))
        driver.click(27, 447)
        menu = point("terraform-menu", 2, expected=ready["world"], paint=lambda im, state: menu_layout(im, menu_reader, True))
        row = menu["remove_fungus"]
        estimate = re.fullmatch(r"REMOVE FUNGUS \((\d+) TURNS?\)", row["label"])
        if estimate is None:
            raise ProtocolError("Original Remove Fungus did not expose its duration")
        duration = int(estimate[1])
        left, top, right, bottom = row["bounds"]
        driver.click((left + right) // 2, (top + bottom) // 2)
        SHARED.pointer.move(driver, [20, 20])
        assigned = point("removal-assigned", 2)
        expected = deepcopy(ready["world"])
        progress = assigned["world"]["units"][ACTOR]["work"]
        expected["units"][ACTOR].update(order_code=REMOVE_ORDER, movement_spent=3, work=progress)
        if progress <= 0 or assigned["world"] != expected or not assigned["fungus_at_site"]:
            raise ProtocolError("Original Remove Fungus assignment changed an unexpected world field")
        completed = None
        for turn in range(3, 8):
            phase = f"work-turn-{2100 + turn}"
            work.production.opening.next_turn(driver, vision, directory, phase + "-advance", turn)
            checkpoint = point(phase, turn)
            current = checkpoint["world"]["units"][ACTOR]
            if (current["x"], current["y"]) != SITE:
                raise ProtocolError("Original Former left the declared Xenofungus patch")
            if not checkpoint["fungus_at_site"]:
                if ((current["order_code"], current["work"]) != (0, 0) or turn != duration + 1
                        or work.work_site(assigned)["items"] ^ work.work_site(checkpoint)["items"] != FUNGUS):
                    raise ProtocolError("Original clearing did not match the observed duration and terrain mask")
                completed = turn
                break
            if current["order_code"] != REMOVE_ORDER or current["work"] <= progress:
                raise ProtocolError("Original Former did not accrue work while Xenofungus remained")
            progress = current["work"]
        if completed is None:
            raise ProtocolError("Original Former did not remove the Xenofungus by the declared turn limit")
        result = {"opening": opening, "workshop": workshop, "designs": designs, "placement": placement,
                  "quoted_duration": duration, "cleared_mission_year": 2100 + completed, "trace": trace}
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
        raise ProtocolError("Undeclared original Fungicide Tanks request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        private = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, private)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Fungicide Tanks runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Fungicide Tanks inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Fungicide Tanks trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
