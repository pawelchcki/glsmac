#!/usr/bin/env python3
"""Trace the original right-click Drop Pods range, repeated landing and ground move."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_rival_pods_original as pods, ai_production_original as units
from state_trace import original, workshop_clean_support_original as clean
from state_trace import workshop_deep_radar_original as radar, workshop_trance_psi_original as trance
from state_trace import world_locations_original as tiles
from ui import map_hud_locations_original as hud, multiplayer_setup_original as setup, spatial
from ui import unit_orders_original as keys, workshop_police_chassis_eligibility_original as eligibility
from ui import workshop_research_auto_design_original as research, workshop_tooltips_original as pointer
from ui import workshop_trace_original as stock
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-drop-pods-range.json"
DOCUMENT = DIRECTORY / "design-workshop-drop-pods-range.md"
DESIGN, DROP, ACTOR = 65, 16, 7
NAME = "Drop Scout Infantry"
RECIPE = (0, 0, 0, 1)
LIGHT = (176, 212, 235)
MENU_FILL = spatial.CONTROL_FILL | {(235, 92, 0), (232, 136, 8)}
ROWS = (
    ("cursor", "MOVE CURSOR TO HERE"), (None, None), ("move", "MOVE UNIT TO HERE"),
    ("drop", "AIRDROP HERE"), ("disband", "DISBAND/DESTRUCT"), ("destroy", "DESTROY ENHANCEMENT"),
    (None, None), ("center", "CENTER ON ACTIVE UNIT"), ("end", "END THE TURN"),
    (None, None), ("info", "INFO ON THIS SQUARE"), ("help", "HELP"),
)
NOTICE_LINES = ("OPERATIONS DIRECTOR", "AIR DROPS CANNOT EXCEED A 8 SQUARE RANGE FROM BASE BEFORE WE",
                "GAIN ORBITAL INSERTION CAPABILITY.")


def fingerprint():
    digest = hashlib.sha256(clean.fingerprint().encode("ascii") + radar.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, fixture):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    data = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if data.count(marker) != 1 or fixture["gaian_added_technology"] != "MindMac":
        raise ProtocolError("Original Drop probe requires the declared Gaian technology source")
    changed = data.replace(marker, b"TECH, Ecology, TECH, MindMac, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(data).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def author(driver, vision, directory, controls):
    trace = []
    steps = ("open-workshop", "open-ability-picker", "focus-drop", "choose-drop", "apply-design", "done")
    for step, control in zip(steps, controls, strict=True):
        if isinstance(control, str):
            keys.raw_key(driver, control)
        else:
            driver.click(*control)
        pointer.move(driver, [20, 20])
        if step == "done":
            continue
        frame = directory / f"{step}.png"

        def observe(source):
            image = source.convert("RGB")
            designs, draft = trance.design_state(driver, True)
            if step in ("open-ability-picker", "focus-drop"):
                items = eligibility.ability_picker(image, vision.vision)
                rows = [item for item in items if item["role"] == "option"]
                if ([row["label"] for row in rows] != ["NO SPECIAL ABILITY", "DROP PODS: MAKES AIR DROPS"]
                        or [row["row"] for row in rows if row["selected"]] != [int(step == "focus-drop")]):
                    raise VisionError("Original Drop Pods rows or focus have not settled")
                render = None
            else:
                items, render = research.workshop_layout(driver, frame, image, vision)
                items = [row for row in items if row["id"] not in ("draft-cost", "draft-stats")]
                items.extend((
                    element("draft-cost", "text", f"COST: {render['cost_minerals']}",
                            bounds(image, (455, 225, 569, 243), {stock.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
                    element("draft-stats", "text", "1^-1-1 DROP",
                            bounds(image, (414, 418, 613, 445), {stock.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
                ))
            if ((draft["slot"], draft["ability_flags"]) != (DESIGN, DROP)
                    or tuple(draft[name] for name in trance.COMPONENTS) != RECIPE
                    or [(row["slot"], row["name"]) for row in designs] !=
                    ([(64, "Gun Copter"), (65, NAME)] if step == "apply-design" else [(64, "Gun Copter")])):
                raise VisionError("Original Drop draft or roster has not settled")
            return {"action": step, "draft": draft, "designs": designs, "render": render,
                    "locations": trance.layout(image, items)}

        trace.append(vision.wait(driver, observe, frame, 25))
    _, committed = trace[-1]["designs"]
    if (committed["ability_flags"], tuple(committed[name] for name in trance.COMPONENTS)) != (DROP, RECIPE):
        raise ProtocolError("Original Workshop did not author the observed Drop infantry")
    return trace, committed


def drop_picker(source, vision, focused):
    image = source.convert("RGB")
    ocr = vision.vision
    outline = bounds(image, (155, 230, 869, 544), {clean.city.SPECIAL.OUTLINE})
    title = research.glyph(image, ocr, "create-title", (366, 237, 655, 258), clean.city.SPECIAL.BLUE, "create-dialog")
    if title["label"] != "SELECT TYPE OF UNIT TO CREATE":
        raise VisionError("Original Drop Scenario Editor picker is not visible")
    items = [element("create-dialog", "dialog", title["label"], outline, "painted-outline"), title]
    selected = []
    for index, expected in enumerate(("UNITY GUNSHIP", "GUN COPTER", "DROP SCOUT INFANTRY")):
        y = 269 + 19 * index
        name = f"create-option-{index}"
        label = research.glyph(image, ocr, name + "-label", (177, y + 1, 451, y + 17), clean.city.BLACK, name)
        if label["label"] != expected:
            raise VisionError(f"Original Drop unit choice differs at {expected}")
        active = image.getpixel((803, y + 7)) in eligibility.aircraft.abilities.SELECTED_FILL
        if active:
            selected.append(index)
        items.extend((element(name, "option", expected, bounds(image, (169, y, 832, y + 18), spatial.CONTROL_FILL),
                              "painted-control", "create-dialog", selected=active), label))
    if selected != ([2] if focused else []):
        raise VisionError("Original Drop creation focus has not settled")
    for index, expected in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL")):
        x = 170 + 137 * index
        name = "create-" + expected.lower()
        label = research.glyph(image, ocr, name + "-label", (x + 22, 513, x + 111, 530), clean.city.BLACK, name)
        if label["label"] != expected:
            raise VisionError("Original Drop creation footer changed")
        items.extend((element(name, "button", expected, bounds(image, (x, 508, x + 135, 533), spatial.CONTROL_FILL),
                              "painted-control", "create-dialog"), label))
    for name, search in (("scroll-up", (831, 272, 851, 290)), ("scroll-thumb", (831, 439, 851, 465)),
                         ("scroll-down", (831, 476, 851, 496))):
        items.append(element(name, "button", None, bounds(image, search, {(53, 61, 115), (17, 50, 79)}),
                             "painted-control", "create-dialog"))
    return trance.layout(image, items)


def place_at_home(driver, vision, directory, opening):
    keys.raw_key(driver, "ctrl+k")
    vision.wait(driver, lambda image: vision.require_text(image, (366, 260, 663, 280), "SCENARIO EDITOR"),
                directory / "editor-warning.png", 20)
    driver.click(229, 373)
    driver.click(510, 402)
    original.stable(driver, vision, directory / "editor-on.png", 20, 1)
    if clean.native(driver)["editor"] != {"active": True, "used": True}:
        raise ProtocolError("Original editor must be active for the Drop actor placement")
    menu = clean.open_create(driver, vision, directory, "place-drop")
    initial = vision.wait(driver, lambda im: clean.create_layout(im, vision, False),
                          directory / "create-opening.png", 20)
    driver.click(839, 465)
    driver.click(839, 465)
    scrolled = vision.wait(driver, lambda im: drop_picker(im, vision, False), directory / "create-scroll.png", 20)
    driver.click(300, 316)
    pointer.move(driver, [20, 20])
    picker = vision.wait(driver, lambda im: drop_picker(im, vision, True), directory / "create-focus.png", 20)
    driver.click(654, 520)
    pointer.move(driver, [20, 20])
    original.stable(driver, vision, directory / "editor-placed.png", 20, 1)
    state = clean.native(driver)
    placed, = state["world"]["units"][len(opening["units"]):]
    if ((placed["runtime_id"], placed["prototype_id"], placed["owner"], placed["home_base_id"],
         placed["x"], placed["y"], placed["movement_spent"]) != (ACTOR, DESIGN, 1, 0, 19, 67, 0)
            or dict(state["world"], units=state["world"]["units"][:-1]) != opening
            or state["editor"] != {"active": True, "used": True}):
        raise ProtocolError("Original editor did not append exactly the homed Drop infantry")
    with vision.Image.open(directory / "editor-placed.png") as source:
        root_open = clean.frame_is_menu(source.convert("RGB"), vision.vision)
    if root_open:
        driver.click(24, 538)
    keys.raw_key(driver, "ctrl+k")
    pointer.move(driver, [20, 20])
    original.stable(driver, vision, directory / "editor-off.png", 20, 1)
    if clean.native(driver)["editor"] != {"active": False, "used": True}:
        raise ProtocolError("Original editor did not deactivate before gameplay")
    return {"menu": menu, "initial": initial, "scrolled": scrolled, "picker": picker, "native": placed}, state["world"]


def right_click(driver, point):
    subprocess.run(["xdotool", "mousemove", "--sync", *map(str, point), "click", "3"],
                   env=driver.env, check=True, timeout=10)


def menu_layout(source, vision, target, focused, has_drop=True):
    image = source.convert("RGB")
    x, y = target
    left = x - 252 if x >= 900 else x + 1
    right = left + 253
    menu_rows = ROWS if has_drop else tuple(row for row in ROWS if row[0] != "drop")
    extent = bounds(image, (left, y - 1, right, y + 20 * len(menu_rows) + 4), MENU_FILL)
    if extent[:2] != [left, y + 1] or extent[2] != right or extent[3] - extent[1] != 242 - 20 * int(not has_drop):
        raise VisionError(f"Original right-click menu extent has not settled: {extent}")
    items = [element("context-menu", "menu", "Map orders", extent, "painted-menu")]
    for index, (name, label) in enumerate(menu_rows):
        if name is None:
            continue
        y1 = extent[1] + 20 * index
        cell = (left, y1, right, y1 + 20)
        scope = (left + 8, y1 + 3, right - 3, y1 + 19)
        focus = image.getpixel((left + 2, y1 + 4)) not in {(103, 91, 181), (28, 80, 99)}
        if focus != (name == focused):
            raise VisionError(f"Original context paint focus differs at {name}")
        ink = (53, 61, 115) if focus else LIGHT
        if name in ("drop", "cursor"):
            observed = research.glyph(image, vision.vision, name + "-verified",
                                      (left + 8, y1 + 3, left + 151, y1 + 19), ink)
            if not observed["label"].startswith(label):
                raise VisionError(f"Original context did not paint {label}: {observed['label']}")
        items.extend((element(name, "option", label, bounds(image, cell, MENU_FILL), "painted-control",
                              "context-menu", selected=focus),
                      element(name + "-label", "text", label, bounds(image, scope, {ink}), "glyph-pixels", name)))
    return trance.layout(image, items)


def refusal(source, vision):
    image = source.convert("RGB")
    ocr = vision.vision
    blue = (92, 124, 188)
    items = [
        element("dialog", "dialog", "Operations Director",
                bounds(image, (168, 250, 856, 548), {(73, 108, 61)}), "visible-painted-outline"),
        element("illustration", "image", None, bounds(image, (175, 285, 381, 410), {(30, 53, 30)}),
                "painted-illustration-frame", "dialog"),
    ]
    for i, (region, expected) in enumerate(zip(((398, 260, 625, 280), (384, 288, 843, 311),
                                              (383, 310, 665, 330)), NOTICE_LINES, strict=True)):
        label = text(image, region, blue, ocr)
        if label != expected:
            raise VisionError(f"Original Drop range notice expected {expected}, read {label}")
        items.append(element(f"notice-{i}", "text", label, bounds(image, region, {blue}), "glyph-pixels", "dialog"))
    if setup.contrasted(ocr, image, (490, 422, 532, 442), dark=True) != "OK":
        raise VisionError("Original Drop range notice has no OK")
    items.extend((
        element("ok", "button", "OK", bounds(image, (175, 417, 853, 451), spatial.CONTROL_FILL),
                "painted-control", "dialog"),
        element("ok-label", "text", "OK", bounds(image, (498, 424, 523, 440), {(0, 0, 0)}), "glyph-pixels", "ok"),
    ))
    return trance.layout(image, items)


def hud_layout(source, vision, expected_tile, actor_name=None, damage=0):
    image = source.convert("RGB")
    ocr = vision.vision
    tile = text(image, (180, 673, 240, 698), hud.GREEN_TEXT, ocr, compact=True)
    if tile != f"({expected_tile[0]},{expected_tile[1]})":
        raise VisionError(f"Original Drop map tile read {tile}, expected {expected_tile}")
    items = [
        element("tile-pane", "panel", "Tile pane", bounds(image, (138, 568, 242, 701), {hud.GREEN_OUTLINE}),
                "painted-frame"),
        element("tile-coordinates", "text", tile, bounds(image, (180, 673, 240, 698), {hud.GREEN_TEXT}),
                "glyph-pixels", "tile-pane"),
        element("turn-complete", "button", "TURN COMPLETE",
                bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT}), "painted-outline"),
    ]
    if actor_name:
        name = text(image, (8, 634, 136, 655), hud.GREEN_TEXT, ocr)
        if name != actor_name:
            raise VisionError(f"Original active unit name differs: {name}")
        items.extend((
            element("unit-pane", "panel", "Unit pane", bounds(image, (4, 568, 138, 763), {hud.GREEN_OUTLINE}),
                    "painted-frame"),
            element("unit-name", "text", name, bounds(image, (8, 634, 136, 655), {hud.GREEN_TEXT}),
                    "glyph-pixels", "unit-pane"),
        ))
        if actor_name == NAME.upper():
            for identity, region, expected in (
                ("unit-home", (8, 680, 130, 697), "GAIA'S LANDING"),
                ("unit-moves", (8, 695, 69, 709), "MOVES: 1"),
            ):
                label = text(image, region, hud.GREEN_TEXT, ocr)
                if label != expected:
                    raise VisionError(f"Original Drop HUD expected {expected}, read {label}")
                items.append(element(identity, "text", label, bounds(image, region, {hud.GREEN_TEXT}),
                                     "glyph-pixels", "unit-pane"))
            if damage:
                hue = (0, 255, 0) if damage == 2 else (255, 255, 0)
                region = (70, 709, 107, 724)
                value = text(image, region, hue, ocr, compact=True)
                if value != f"{damage * 10}%":
                    raise VisionError(f"Original Drop HUD damage differs: {value}")
                items.append(element("unit-damage", "text", f"DAMAGED: {value}",
                                     bounds(image, (12, 709, 110, 724), {hue, hud.GREEN_TEXT}),
                                     "glyph-pixels", "unit-pane"))
    return trance.layout(image, items)


def state(driver, focus_tiles):
    full = clean.native(driver)
    camera, selection, _ = radar.camera_and_selection(driver, full["world"])
    memory = original.NativeMemory(driver)
    try:
        flags = memory.image_word(units.UNIT_TABLE + ACTOR * units.UNIT_STRIDE + 4)
    finally:
        memory.close()
    cells = [row for row in tiles.tiles_at_checkpoint(driver, full["world"]["map"])["tiles"]
             if (row[1], row[2]) in focus_tiles]
    summary = [{"tile_xy": row[1:3], "visibility_mask": row[6], "territory_owner": row[7],
                "occupant": row[8], "items": row[9]} for row in cells]
    return dict(full, camera=camera, selection=selection, actor_state_word=flags, tiles=summary)


def observe(driver, vision, directory, phase, reader, focus_tiles, expected, selection, camera=None):
    frame = directory / f"{phase}.png"
    deadline = time.monotonic() + 25
    previous = None
    error = None
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            raw = state(driver, focus_tiles)
            if ((raw["world"], raw["selection"]) != (expected, selection)
                    or camera is not None and raw["camera"][1:3] != camera):
                raise VisionError("Original Drop native world, camera or selection has not settled")
            with vision.Image.open(frame) as src:
                layout = reader(src)
            point = {"phase": phase, "locations": layout, **raw}
            if point == previous:
                return point
            previous = point
        except (ProtocolError, VisionError) as exc:
            previous, error = None, exc
        time.sleep(.25)
    raise VisionError(f"Original Drop checkpoint {phase} did not settle: {error}")


def capture(args, case, directory):
    config = case["input"]
    fixture = config["fixture"]
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture)
        original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = clean.native(driver)
        workshop, committed = author(driver, vision, directory, config["workshop_controls"])
        original.stable(driver, vision, directory / "done.png", 20, 1)
        if clean.full_world(driver) != opening["world"] or trance.design_state(driver, False)[0][-1] != committed:
            raise ProtocolError("Original Workshop changed an undeclared world field or lost Drop design")
        placement, world = place_at_home(driver, vision, directory, opening["world"])
        targets = {tuple(fixture["home"])} | {tuple(config[name]["tile"])
                                             for name in ("over_range", "at_range", "repeat", "ground")}
        trace = []

        def point(phase, reader, expected=world, selection=None, camera=None):
            result = observe(driver, vision, directory, phase, reader, targets, expected,
                             [1, ACTOR] if selection is None else selection, camera)
            if result["editor"] != {"active": False, "used": True} or result["energy"] != opening["energy"]:
                raise ProtocolError("Original Drop gameplay changed a faction treasury or activated the editor")
            trace.append(result)

        home = fixture["home"]
        point("ready", lambda im: hud_layout(im, vision, home, NAME.upper()))
        for name, refusal_expected, damage in (("over_range", True, 0), ("at_range", False, 2),
                                               ("repeat", False, 4)):
            step = config[name]
            right_click(driver, step["pointer"])
            point(name + "-menu", lambda im: menu_layout(im, vision, step["pointer"], None), world)
            pointer.move(driver, step["action"])
            point(name + "-focus", lambda im: menu_layout(im, vision, step["pointer"], "drop"), world)
            driver.click(*step["action"])
            pointer.move(driver, [20, 20])
            if refusal_expected:
                point("over-range-refusal", lambda im: refusal(im, vision), world)
                driver.click(510, 432)
                pointer.move(driver, [20, 20])
            else:
                world = deepcopy(world)
                world["units"][ACTOR].update(x=step["tile"][0], y=step["tile"][1], damage=damage)
                point(name + "-landed", lambda im: hud_layout(im, vision, step["tile"], NAME.upper(), damage), world)
        step = config["ground"]
        keys.raw_key(driver, step["key"])
        world = deepcopy(world)
        world["units"][ACTOR].update(x=step["tile"][0], y=step["tile"][1], movement_spent=3)
        point("ground-moved", lambda im: hud_layout(im, vision, home, "SCOUT PATROL"), world, [1, 0])
        far = config["over_range"]
        right_click(driver, far["pointer"])
        point("stock-context", lambda im: menu_layout(im, vision, far["pointer"], None, has_drop=False), world, [1, 0])
        driver.click(760, 109)
        pointer.move(driver, [20, 20])
        point("verify-far-cursor", lambda im: hud_layout(im, vision, far["tile"]), world, [0, 0], far["tile"])
        output = {"opening": opening, "workshop": workshop, "committed_design": committed,
                  "placement": placement, "trace": trace}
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
        raise ProtocolError("Undeclared original Drop Pods request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    case, = request["cases"]
    directory = Path(tempfile.mkdtemp(prefix="workshop-drop-", dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if initial != fingerprint():
        raise ProtocolError("Original Drop inputs changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Drop Pods trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
