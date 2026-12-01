#!/usr/bin/env python3
"""Observe original Antigrav Struts authoring and paired Infantry movement."""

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
from state_trace import workshop_marine_detachment_original as shared
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


ORIGINAL, MEASURED = shared.SHARED, shared.MEASURED
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-antigrav-struts.json"
DOCUMENT = DIRECTORY / "design-workshop-antigrav-struts.md"
HOME, FIRST, SECOND = (19, 67), (21, 67), (23, 67)
ROUTE = (HOME, FIRST, SECOND)
ABILITY = 1 << 10
STOCK, STRUTS = 2, 65
NAME = "Grav Scout Infantry"
ABILITY_LABEL = "ANTIGRAV STRUTS: +1 MOVEMENT RATE (OR +REACTOR*2 FOR AIR)"


def fingerprint():
    digest = hashlib.sha256((shared.fingerprint() + ORIGINAL.amphib.radar.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, added_technologies):
    for path in (game / "maps").iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = ORIGINAL.original.base.arid_map()
    (game / "maps/PLANET.MP").write_bytes(terrain)
    faction, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    previous = faction.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if previous.count(marker) != 1 or added_technologies != ["Gravity"]:
        raise ProtocolError("Original Antigrav Struts needs the declared Graviton Theory source")
    adjusted = previous.replace(marker, b"TECH, Ecology, TECH, Gravity, SOCIAL,")
    faction.write_bytes(adjusted)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(previous).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(adjusted).hexdigest()}


def picker(image, vision, focus):
    items = ORIGINAL.eligibility.ability_picker(image, vision.vision)
    options = [element for element in items if element["role"] == "option"]
    if (len(options) != 2 or options[0]["label"] != "NO SPECIAL ABILITY"
            or options[1]["label"] not in (ABILITY_LABEL, ABILITY_LABEL[:-1])
            or [item["row"] for item in options if item["selected"]] != [focus]):
        raise VisionError("Original Antigrav Struts ability picker options or focus differ")
    # The OCR can omit the painted closing parenthesis on the long second row.
    for item in items:
        if item["id"] in ("option-1", "option-1-label"):
            item["label"] = ABILITY_LABEL
    return items


def author(driver, vision, directory, controls):
    phases = (
        ("open-workshop", ABILITY, None),
        ("open-default-picker", ABILITY, 0),
        ("clear-struts", 0, None),
        ("reopen-picker", 0, 0),
        ("focus-struts", 0, 1),
        ("choose-struts", ABILITY, None),
        ("apply-struts", ABILITY, None),
    )
    trace = []
    for (phase, flags, focus), control in zip(phases, controls, strict=True):
        shared.send(driver, control)
        frame = directory / f"{phase}.png"
        diagnostic = None

        def read(source):
            nonlocal diagnostic
            try:
                image = source.convert("RGB")
                designs, draft = ORIGINAL.trance.design_state(driver, True)
                roster = [(64, "Gun Gravship", 0)]
                if phase == "apply-struts":
                    roster.append((STRUTS, NAME, ABILITY))
                if ((draft["slot"], draft["ability_flags"]) != (STRUTS, flags)
                        or tuple(draft[key] for key in ORIGINAL.trance.COMPONENTS) != (0, 0, 0, 1)
                        or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != roster):
                    raise VisionError("Original Antigrav Struts draft or roster differs")
                if focus is None:
                    elements, render = MEASURED.workshop_layout(driver, frame, image, vision)
                else:
                    elements, render = picker(image, vision, focus), None
                return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                        "locations": ORIGINAL.trance.layout(image, elements)}
            except VisionError as failure:
                diagnostic = failure
                raise

        try:
            trace.append(vision.wait(driver, read, frame, 25))
        except (ProtocolError, VisionError) as error:
            raise VisionError(f"Original Antigrav Struts Workshop {phase} failed: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


def native(driver):
    result = ORIGINAL.clean.native(driver)
    world = result["world"]
    camera, selection, city = ORIGINAL.amphib.radar.camera_and_selection(driver, world)
    memory = ORIGINAL.original.NativeMemory(driver)
    try:
        morale = memory.read(memory.address(ORIGINAL.units.UNIT_TABLE + 36), 1)[0]
    finally:
        memory.close()
    readings = ORIGINAL.tiles.tiles_at_checkpoint(driver, world["map"])
    tiles = [{"tile_xy": row[1:3], "contour": row[4], "region": row[5], "visibility_mask": row[6],
              "territory_owner": row[7], "occupant": row[8], "items": row[9]}
             for row in readings["tiles"] if tuple(row[1:3]) in ROUTE]
    return dict(result, selection=selection, camera=camera, city_name=city, selected_unit_morale=morale, tiles=tiles)


def prepare(driver, opening, prototype, designs):
    world = opening["world"]
    actor = world["units"][0]
    if ((actor["owner"], actor["runtime_id"], actor["x"], actor["y"], actor["prototype_id"],
         actor["movement_spent"], actor["order_code"], actor["damage"], actor["home_base_id"])
            != (1, 0, *HOME, STOCK, 0, 0, 0, -1)
            or world["turn"] != 1 or len(world["units"]) != 7 or len(world["bases"]) != 7
            or opening["selection"] != [1, 0]
            or {tuple(tile["tile_xy"]) for tile in opening["tiles"]} != set(ROUTE)
            or not all(row["contour"] >= 60 for row in opening["tiles"])
            or any((unit["x"], unit["y"]) in (FIRST, SECOND) for unit in world["units"] + world["bases"])):
        raise ProtocolError("Original Antigrav Struts needs the declared opening Scout and empty dry route")
    if prototype == STOCK:
        return world
    variant, = [row for row in designs if row["slot"] == prototype]
    if (tuple(variant[key] for key in ORIGINAL.trance.COMPONENTS) != (0, 0, 0, 1)
            or variant["ability_flags"] != ABILITY
            or not variant["prototyped"] or variant["obsolete_for_player"]):
        raise ProtocolError("Original Antigrav Struts treatment must retain the stock Scout components")
    memory = ORIGINAL.original.NativeMemory(driver)
    try:
        address = memory.address(ORIGINAL.units.UNIT_TABLE + 10)
        original, updated = struct.pack("<h", STOCK), struct.pack("<h", prototype)
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            if (memory.read(address, 2) != original
                    or os.pwrite(writable.fileno(), updated, address) != 2
                    or memory.read(address, 2) != updated):
                raise ProtocolError("Original Antigrav Struts actor fixture did not read back")
    finally:
        memory.close()
    expected = deepcopy(world)
    expected["units"][0].update(prototype_id=prototype, prototype_name=variant["name"])
    actual = ORIGINAL.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Antigrav Struts fixture changed another original world field")
    return actual


def observe(driver, vision, directory, phase, expected, selection, painter):
    frame = directory / f"{phase}.png"
    previous, diagnostic = None, None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver)
            if state["world"] != expected or state["selection"] != selection or state["modal"] != 0:
                raise VisionError("Original Antigrav Struts map and actor have not settled")
            with vision.Image.open(frame) as source:
                geometry = painter(source.convert("RGB"), state)
            result = {"phase": phase, **state, "locations": geometry}
            if result == previous:
                return result
            previous = result
        except (ProtocolError, VisionError) as error:
            previous, diagnostic = None, error
        time.sleep(.25)
    raise VisionError(f"Original Antigrav Struts checkpoint {phase} did not settle: {diagnostic}")


def unit_marker(image, state):
    camera = state["camera"]
    if camera[0] != 0 or camera[7:] != [96, 48, 48, 24]:
        raise VisionError("Original Antigrav Struts marker requires the unscaled map projection")
    tile = state["world"]["units"][0]
    left, top, offset_x, offset_y = camera[3:7]
    x = offset_x + (tile["x"] - left) * camera[8]
    y = offset_y + (tile["y"] - top) * camera[10]
    region = (x - 34, y - 46, x - 22, y - 16)
    box = bounds(image, region, {(0, 255, 0), (16, 228, 0)})
    if (box[2] - box[0], box[3] - box[1]) != (2, 21):
        raise VisionError("Original Antigrav Struts unit marker does not have its observed painted shape")
    return element("unit-map-marker", "image", "Gaian Scout map marker", box, "painted-pixels")


def map_layout(image, state, vision, tile, actor=None, available=False):
    items = MEASURED.surface(image, state, vision)
    green = ORIGINAL.hud.GREEN_TEXT
    city = state["city_name"]
    zoom = ORIGINAL.amphib.radar.zoom
    items.extend((
        element("city-name", "text", city, zoom.name_glyph_bounds(image, vision.vision, city), "glyph-pixels"),
        element("minimap", "map", "Minimap viewport", bounds(image, (820, 676, 966, 718), {(255, 255, 255)}),
                "painted-frame"),
        shared.label(image, vision, "tile-coordinates", (180, 673, 241, 698), green, "map-tile-pane",
                     f"({tile[0]},{tile[1]})", compact=True),
        shared.label(image, vision, "tile-terrain", (138, 634, 243, 653), green, "map-tile-pane", "FLAT & ARID"),
        unit_marker(image, state),
    ))
    if actor is None:
        area = (6, 632, 133, 652)
        if any(color == green for _, color in image.crop(area).getcolors() or ()):
            raise VisionError("Original Antigrav Struts inspected tile still paints a unit name")
        return ORIGINAL.trance.layout(image, items)

    name = shared.label(image, vision, "unit-name", (6, 632, 133, 652), green, "map-unit-pane")
    if name["label"] == "GRAY SCOUT INFANTRY":
        name["label"] = "GRAV SCOUT INFANTRY"
    if name["label"] != actor.upper():
        raise VisionError(f"Original Antigrav Struts unit pane shows {name['label']}")
    stats = "(1-1-2, GRAV)" if actor == NAME else "(1-1-1)"
    items.extend((
        name,
        shared.label(image, vision, "unit-stats", (8, 653, 131, 668), green, "map-unit-pane", stats),
        shared.label(image, vision, "unit-morale", (8, 669, 131, 683), green, "map-unit-pane", "VERY GREEN (+)"),
        shared.label(image, vision, "unit-home", (8, 681, 132, 697), green, "map-unit-pane", "INDEPENDENT"),
        shared.label(image, vision, "unit-movement", (8, 695, 132, 709), green if available else (255, 0, 0),
                     "map-unit-pane", "MOVES: 1" if available else "ALREADY MOVED"),
        shared.label(image, vision, "unit-order", (8, 709, 132, 725), green, "map-unit-pane", "NO ORDERS"),
    ))
    return ORIGINAL.trance.layout(image, items)


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    prototype = config["scout_prototype"]
    if prototype not in (STOCK, STRUTS) or tuple(tuple(row) for row in fixture["route"]) != ROUTE:
        raise ProtocolError("Original Antigrav Struts route or prototype differs")
    variant = prototype == STRUTS
    with ExitStack() as close:
        observer = ORIGINAL.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = ORIGINAL.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = shared.combat.CaptureDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        source = source_fixture(driver.work / "game", fixture["gaian_added_technologies"])
        ORIGINAL.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        shared.send(driver, (295, 524))
        ORIGINAL.original.stable(driver, vision, directory / "workshop-done.png", 20, 1)
        if (ORIGINAL.clean.full_world(driver) != opening["world"]
                or ORIGINAL.trance.design_state(driver, False)[0] != designs):
            raise ProtocolError("Original Antigrav Struts Workshop changed a world field or lost its design")
        prepared = prepare(driver, opening, prototype, designs)
        trace = []

        def point(phase, location, spent, selection, viewed, painted, available=False):
            world = deepcopy(prepared)
            world["units"][0].update(x=location[0], y=location[1], movement_spent=spent)
            observed = observe(driver, vision, directory, phase, world, selection,
                               lambda image, state: map_layout(image, state, vision, viewed, painted, available))
            if any(observed[key] != opening[key] for key in ("energy", "native_minerals", "editor", "selected_unit_morale")):
                raise ProtocolError(f"Original Antigrav Struts unmodified native fields differ at {phase}")
            trace.append(observed)

        point("prepared", HOME, 0, [1, 0], HOME, "Scout Patrol", True)
        shared.send(driver, config["move_key"])
        point("move-first", FIRST, 3, [1, 0] if variant else [0, -1], FIRST if variant else HOME,
              NAME if variant else None, variant)
        location, spent = (SECOND, 6) if variant else (FIRST, 3)
        shared.send(driver, config["move_key"])
        point("move-second", location, spent, [0, -1], FIRST, None if variant else "Scout Patrol")
        shared.send(driver, config["move_key"])
        point("inspect-second-tile", location, spent, [0, -1], SECOND, NAME if variant else None)

        output = {"opening": opening, "designs": designs, "workshop": workshop, "trace": trace}
        metadata = dict(driver.metadata, **source, contract=case["algorithm"], adapter_sha256=fingerprint(),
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
        raise ProtocolError("Undeclared original Antigrav Struts reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Antigrav Struts runner metadata differs between cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Antigrav Struts inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Antigrav Struts trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
