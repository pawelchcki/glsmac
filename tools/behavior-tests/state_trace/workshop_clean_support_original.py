#!/usr/bin/env python3
"""Observe an original Clean Reactor design in the city's paid support comparison."""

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
from state_trace import ai_city_growth_contract as growth, ai_production_original as units
from state_trace import ai_rival_pods_original as pods, original, workshop_trance_psi_original as trance
from ui import base_resource_hud_original as resources, map_hud_locations_original as hud
from ui import social_engineering_original as social, spatial, unit_orders_original as keys
from ui import workshop_police_chassis_eligibility_original as eligibility
from ui import workshop_police_city_effect_original as city, workshop_research_auto_design_original as research
from ui import workshop_tooltips_original as pointer, workshop_trace_original as stock
from ui.save_load_locations_original import bounds, element
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-clean-support.json"
DOCUMENT = DIRECTORY / "design-workshop-clean-support.md"
DESIGN = 64
CLEAN = 65536
NAME = "Clean Scout Infantry"
RECIPE = (0, 0, 0, 1)
TITLE_COLOR = (92, 124, 188)
MENU_INK = (176, 212, 235)
EARLY_ROWS = ("COLONY POD", "FORMERS", "SCOUT PATROL", "TRANSPORT FOIL", "*SEA FORMERS", "SUPPLY CRAWLER",
              "PROBE TEAM", "ALIEN ARTIFACT", "MIND WORMS", "ISLE OF THE DEEP", "LOCUSTS OF CHIRON", "UNITY ROVER")
LATE_ROWS = ("UNITY GUNSHIP", "CLEAN SCOUT INFANTRY")
SCENARIO = city.world_reader.EDITOR_FLAGS


def fingerprint():
    digest = hashlib.sha256(trance.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT, Path(city.__file__), Path(growth.__file__), Path(resources.__file__)):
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
    if data.count(marker) != 1 or fixture["gaian_added_technology"] != "BioEng":
        raise ProtocolError("Original Clean probe requires the declared Gaian technology source")
    changed = data.replace(marker, b"TECH, Ecology, TECH, BioEng, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(data).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def author(driver, vision, directory, controls):
    trace = []
    steps = ("open-workshop", "open-ability-picker", "focus-clean", "choose-clean", "apply-design", "done")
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
            if step in ("open-ability-picker", "focus-clean"):
                items = eligibility.ability_picker(image, vision.vision)
                rows = [item for item in items if item["role"] == "option"]
                if ([row["label"] for row in rows] != ["NO SPECIAL ABILITY", "CLEAN REACTOR: REQUIRES NO SUPPORT"]
                        or [row["row"] for row in rows if row["selected"]] != [int(step == "focus-clean")]):
                    raise VisionError("Original Clean Reactor picker rows or focus have not settled")
                render = None
            else:
                items, render = research.workshop_layout(driver, frame, image, vision)
                items = [row for row in items if row["id"] not in ("draft-cost", "draft-stats")]
                items.extend((
                    element("draft-cost", "text", f"COST: {render['cost_minerals']}",
                            bounds(image, (455, 225, 569, 243), {stock.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
                    research.glyph(image, vision.vision, "draft-stats", (415, 418, 610, 445),
                                   stock.WORKSHOP_TEXT, "workshop"),
                ))
            expected = CLEAN if step in ("choose-clean", "apply-design") else 0
            if ((draft["slot"], draft["ability_flags"]) != (DESIGN, expected)
                    or tuple(draft[name] for name in trance.COMPONENTS) != RECIPE
                    or len(designs) != int(step == "apply-design")):
                raise VisionError("Original Clean draft or roster has not settled")
            return {"action": step, "draft": draft, "designs": designs, "render": render,
                    "locations": trance.layout(image, items)}

        trace.append(vision.wait(driver, observe, frame, 25))
    committed, = trace[-1]["designs"]
    if (committed["slot"], committed["name"], committed["ability_flags"],
            tuple(committed[name] for name in trance.COMPONENTS)) != (DESIGN, NAME, CLEAN, RECIPE):
        raise ProtocolError("Original Workshop did not create the observed Clean infantry")
    return trace, committed


def full_world(driver):
    world = original.native(driver)
    units.read_home_bases(driver, world["units"])
    return world


def native(driver):
    world = full_world(driver)
    memory = original.NativeMemory(driver)
    try:
        flags = memory.image_word(SCENARIO)
        pin = memory.image_word(stock.MODAL_STATE)
        name = growth.RESOURCE_FIELDS
        address = units.BASE_TABLE + units.BASE_STRIDE * world["bases"][0]["runtime_id"]
        minerals = {field: memory.image_word(address + name[field], signed=True)
                    for field in ("mineral_intake", "mineral_intake_2", "mineral_surplus", "minerals_stored")}
        energy = {str(pid): memory.image_word(social.FACTION_ENERGY + social.FACTION_STRIDE * pid, signed=True)
                  for pid in range(1, 8)}
    finally:
        memory.close()
    return {"world": world, "editor": {"active": bool(flags & 0x40), "used": bool(flags & 0x20)},
            "modal": pin, "native_minerals": minerals, "energy": energy}


def frame_is_menu(image, ocr):
    try:
        label = research.glyph(image, ocr, "scenario", (5, 456, 128, 475), MENU_INK)
        return label["label"] == "SCENARIO"
    except VisionError:
        return False


def open_create(driver, vision, directory, name):
    frame = directory / f"{name}-menu.png"
    driver.snapshot(frame)
    with vision.Image.open(frame) as source:
        already_open = frame_is_menu(source.convert("RGB"), vision.vision)
    if not already_open:
        driver.click(24, 538)

    def root(source):
        if not frame_is_menu(source.convert("RGB"), vision.vision):
            raise VisionError("Original map menu has no Scenario command")
        return True

    vision.wait(driver, root, frame, 20)
    driver.click(26, 466)

    def create(source):
        image = source.convert("RGB")
        label = research.glyph(image, vision.vision, "create-unit-label", (148, 62, 260, 81),
                               MENU_INK, "create-unit")
        if not label["label"].startswith("CREATE UNIT"):
            raise VisionError("Original Scenario Create Unit option is not open")
        row = element("create-unit", "button", "Create Unit", bounds(image, (140, 61, 427, 81),
                                                                   spatial.CONTROL_FILL), "painted-control")
        return trance.layout(image, [row, label])

    menu = vision.wait(driver, create, directory / f"{name}-scenario.png", 20)
    driver.click(192, 70)
    return menu


def create_layout(source, vision, late, selected=None):
    image = source.convert("RGB")
    ocr = vision.vision
    outline = bounds(image, (155, 230, 869, 544), {city.SPECIAL.OUTLINE})
    title = research.glyph(image, ocr, "create-title", (366, 237, 655, 258), city.SPECIAL.BLUE, "create-dialog")
    if title["label"] != "SELECT TYPE OF UNIT TO CREATE":
        raise VisionError("Original Scenario Editor unit list is not visible")
    labels = LATE_ROWS if late else EARLY_ROWS
    items = [element("create-dialog", "dialog", title["label"], outline, "painted-outline"), title]
    focus = []
    for index, label in enumerate(labels):
        top = 269 + 19 * index
        name = f"create-option-{index}"
        scope = (177, top + 1, 451, top + 17)
        if label in ("SCOUT PATROL", "CLEAN SCOUT INFANTRY"):
            measured = research.glyph(image, ocr, name + "-label", scope, city.BLACK, name)
            if measured["label"] != label:
                raise VisionError(f"Original Create Unit choice differs at {label}")
        else:
            measured = element(name + "-label", "text", label, bounds(image, scope, {city.BLACK}),
                               "glyph-pixels", name)
        active = image.getpixel((803, top + 7)) in eligibility.aircraft.abilities.SELECTED_FILL
        if active:
            focus.append(label)
        items.extend((element(name, "option", label, bounds(image, (169, top, 832, top + 18), spatial.CONTROL_FILL),
                              "painted-control", "create-dialog", selected=active), measured))
    if selected is not None and focus != [selected]:
        raise VisionError("Original Create Unit focus has not settled on the declared design")
    for index, expected in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL")):
        x = 170 + index * 137
        name = f"create-{expected.lower()}"
        label = research.glyph(image, ocr, name + "-label", (x + 22, 513, x + 111, 530), city.BLACK, name)
        if label["label"] != expected:
            raise VisionError("Original Create Unit footer has changed")
        items.extend((element(name, "button", expected, bounds(image, (x, 508, x + 135, 533), spatial.CONTROL_FILL),
                              "painted-control", "create-dialog"), label))
    for name, search in (("scroll-up", (831, 272, 851, 290)), ("scroll-down", (831, 476, 851, 496))):
        items.append(element(name, "button", None, bounds(image, search, {(53, 61, 115), (17, 50, 79)}),
                             "painted-control", "create-dialog"))
    return trance.layout(image, items)


def place_unit(driver, vision, directory, index, prototype, fixture, before):
    step = f"place-unit-{index}"
    menu = open_create(driver, vision, directory, step)
    frame = directory / f"{step}-initial.png"
    opening = vision.wait(driver, lambda image: create_layout(image, vision, False), frame, 20)
    late = prototype == DESIGN
    name, click = ("CLEAN SCOUT INFANTRY", [300, 296]) if late else ("SCOUT PATROL", [300, 316])
    if late:
        driver.click(839, 465)
        driver.click(839, 465)
        vision.wait(driver, lambda image: create_layout(image, vision, True), directory / f"{step}-scrolled.png", 20)
    driver.click(*click)
    pointer.move(driver, [20, 20])
    picker = vision.wait(driver, lambda image: create_layout(image, vision, late, name),
                         directory / f"{step}-focused.png", 20)
    driver.click(654, 520)
    pointer.move(driver, [20, 20])
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        actual = native(driver)
        world = actual["world"]
        if len(world["units"]) == len(before["units"]) + 1 and actual["modal"] == 0:
            unit = world["units"][-1]
            if ((unit["runtime_id"], unit["owner"], unit["prototype_id"], unit["home_base_id"])
                    != (len(before["units"]), 1, prototype, 0) or [unit["x"], unit["y"]] != fixture["home"]):
                raise ProtocolError("Original Scenario Editor appended an unexpected unit or home base")
            if dict(world, units=world["units"][:-1]) != before or not actual["editor"]["active"]:
                raise ProtocolError("Original Scenario Editor placed a unit and changed another observed world field")
            if not pointer_at_ready_map(driver, vision, directory / f"{step}-map.png"):
                raise ProtocolError("Original Create Unit did not return to the measured city map")
            return {"phase": step, "menu": menu, "opening": opening, "picker": picker, "placed": unit, **actual}
        time.sleep(.25)
    raise ProtocolError("Original Scenario Editor did not append the homed unit")


def pointer_at_ready_map(driver, vision, path):
    driver.snapshot(path)
    with vision.Image.open(path) as source:
        image = source.convert("RGB")
    return bool(bounds(image, (782, 572, 1017, 595), {hud.ORANGE_TEXT}))


def city_layout(source, vision, tab):
    image = source.convert("RGB")
    items = city.city_controls(image, vision.vision, tab)
    ocr = vision.vision
    blue, bright = (144, 184, 228), (176, 212, 235)
    caption = research.glyph(image, ocr, "minerals-caption", (317, 349, 448, 369), blue)
    left = research.glyph(image, ocr, "minerals-arithmetic", (453, 351, 513, 369), blue)
    right = research.glyph(image, ocr, "minerals-surplus", (709, 351, 789, 369), bright)
    operands = re.fullmatch(r"(\d{3})\s*-\s*(\d{3})", left["label"])
    surplus = re.fullmatch(r"=\s*([+-]?\d{3})", right["label"])
    if caption["label"] != "MINERALS" or operands is None or surplus is None:
        raise VisionError(f"Original Clean support mineral arithmetic is not visible: {left['label']}, {right['label']}")
    intake, consumed = [int(value) for value in operands.groups()]
    figures = {"intake": intake, "consumption": consumed, "surplus": int(surplus[1])}
    left["label"] = f"{intake:03} - {consumed:03}"
    items.extend((caption, left, right))
    support_title = research.glyph(image, ocr, "support-title", (802, 573, 993, 594),
                                   (53, 61, 115), "forces-supported")
    if support_title["label"] != "FORCES SUPPORTED":
        raise VisionError("Original city Forces Supported panel is missing")
    items.extend((element("forces-supported", "panel", support_title["label"],
                          bounds(image, (782, 568, 1018, 764), {city.CITY.OUTLINE}),
                          "painted-frame"), support_title))
    for i, center in enumerate((834, 896, 958), 1):
        art = spatial.measure_bounds(image, (center - 15, 648, center + 16, 688),
                                     lambda rgb: max(rgb) >= 100)
        items.append(element(f"supported-{i}", "unit-icon", None, art, "painted-unit-art", "forces-supported"))
    badge_scope = (806, 687, 989, 705)
    badge = [(x, y) for y in range(badge_scope[1], badge_scope[3])
             for x in range(badge_scope[0], badge_scope[2])
             if (rgb := image.getpixel((x, y)))[0] > 130 and rgb[1] < 100 and rgb[2] < 110]
    if badge:
        items.append(element("paid-support-badge", "marker", None,
                             [min(x for x, _ in badge), min(y for _, y in badge),
                              max(x for x, _ in badge) + 1, max(y for _, y in badge) + 1],
                             "painted-support-marker", "forces-supported"))
    if tab == "support":
        marker = bounds(image, (485, 207, 542, 249), {(0, 235, 0), (16, 228, 0)})
        items.append(element("support-map-home", "marker", "Home location", marker, "painted-location-marker"))
    ok = research.glyph(image, ocr, "city-ok-label", (628, 515, 674, 533), city.BLACK, "city-ok")
    if ok["label"] != "OK":
        raise VisionError("Original city OK control is missing")
    items.extend((element("city-ok", "button", "OK", bounds(image, (526, 510, 774, 537), spatial.CONTROL_FILL),
                          "painted-control"), ok))
    return trance.layout(image, items), figures


def measure_city(driver, vision, directory, tab, expected_world):
    frame = directory / f"city-{tab}.png"
    layout, figures = vision.wait(driver, lambda image: city_layout(image, vision, tab), frame, 25)
    current = native(driver)
    if current["world"] != expected_world or current["modal"] or current["editor"] != {"active": False, "used": True}:
        raise ProtocolError("Original city comparison changed the roster or kept the Scenario Editor active")
    if (figures["surplus"] != current["native_minerals"]["mineral_surplus"]
            or figures["intake"] != current["native_minerals"]["mineral_intake_2"]):
        raise ProtocolError("Original painted and native mineral readbacks disagree")
    return {"phase": tab, "locations": layout, "painted_minerals": figures, **current}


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
        opening = native(driver)
        workshop, committed = author(driver, vision, directory, config["workshop_controls"])
        original.stable(driver, vision, directory / "done.png", 25, 1)
        if full_world(driver) != opening["world"] or trance.design_state(driver, False)[0] != [committed]:
            raise ProtocolError("Original Workshop did not preserve the all-player world and persist Clean")
        keys.raw_key(driver, "ctrl+k")
        warning = directory / "editor-warning.png"
        vision.wait(driver, lambda image: vision.require_text(image, (366, 260, 663, 280), "SCENARIO EDITOR"),
                    warning, 20)
        driver.click(229, 373)
        driver.click(510, 402)
        original.stable(driver, vision, directory / "editor-on.png", 20, 1)
        if native(driver)["editor"] != {"active": True, "used": True}:
            raise ProtocolError("Original Scenario Editor is not active for actual placement")
        placed = []
        world = opening["world"]
        for index, prototype in enumerate(config["placed_prototypes"], start=1):
            point = place_unit(driver, vision, directory, index, prototype, fixture, world)
            placed.append(point)
            world = point["world"]
        path = directory / "pre-exit.png"
        driver.snapshot(path)
        with vision.Image.open(path) as source:
            root_open = frame_is_menu(source.convert("RGB"), vision.vision)
        if root_open:
            driver.click(24, 538)
        keys.raw_key(driver, "ctrl+k")
        original.stable(driver, vision, directory / "editor-off.png", 20, 1)
        if native(driver)["editor"] != {"active": False, "used": True}:
            raise ProtocolError("Original Scenario Editor did not deactivate before the resource comparison")
        keys.raw_key(driver, "v")
        driver.click(528, 302)
        driver.click(380, 309)
        pointer.move(driver, [20, 20])
        resource = measure_city(driver, vision, directory, "resource", world)
        driver.click(510, 309)
        pointer.move(driver, [20, 20])
        support = measure_city(driver, vision, directory, "support", world)
        if resource["energy"] != support["energy"] or resource["energy"] != opening["energy"]:
            raise ProtocolError("Original city resource comparison changed a faction treasury")
        output = {"opening": opening, "workshop": workshop, "committed_design": committed,
                  "placement": placed, "city": [resource, support]}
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
        raise ProtocolError("Undeclared original Workshop Clean support request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results = []
    reference = None
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Clean runtime differs across independent city comparisons")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Clean inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Clean support trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
