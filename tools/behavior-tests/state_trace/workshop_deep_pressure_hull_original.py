#!/usr/bin/env python3
"""Observe original Deep Pressure Hull authoring and a matched sea approach."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import workshop_marine_detachment_original as shared
from ui.save_load_locations_original import bounds, element
from ui.vision import VisionError


ORIGINAL, MEASURED = shared.SHARED, shared.MEASURED
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-deep-pressure-hull.json"
DOCUMENT = DIRECTORY / "design-workshop-deep-pressure-hull.md"
HOME, HIVE_HOME = (19, 67), (1, 3)
WATER, APPROACH, TARGET = (20, 66), (22, 66), (24, 66)
SITES = (HOME, HIVE_HOME, WATER, APPROACH, TARGET)
OBSERVER, STOCK, SUB = 64, 3, 127
ABILITY = 1 << 6
NAME = "Sub Transport"
HULL = "DEEP PRESSURE HULL: OPERATES UNDERWATER"
BAY = "REPAIR BAY: REPAIRS GROUND UNITS ON BOARD"
LAND_OPTIONS = ["NO SPECIAL ABILITY", BAY]
SEA_OPTIONS = ["NO SPECIAL ABILITY", HULL, "CARRIER DECK: MOBILE AIRBASE", BAY]
STARTING_ROSTER = [(64, "Gun Foil", 0), (65, "Sea Formers", 0), (66, "Sea Colony Pod", 0)]


def fingerprint():
    digest = hashlib.sha256((shared.fingerprint() + ORIGINAL.amphib.radar.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT, Path(ORIGINAL.eligibility.aircraft.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, technologies):
    for path in (game / "maps").iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = ORIGINAL.amphib.coast.coastal_map()
    (game / "maps/PLANET.MP").write_bytes(terrain)
    faction, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    previous = faction.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if previous.count(marker) != 1 or technologies != ["DocFlex", "Metal"]:
        raise ProtocolError("Original Deep Pressure Hull requires the declared Gaian starting technologies")
    updated = previous.replace(marker, b"TECH, Ecology, TECH, DocFlex, TECH, Metal, SOCIAL,")
    faction.write_bytes(updated)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(previous).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(updated).hexdigest()}


def author(driver, vision, directory, controls):
    phases = (
        ("open-workshop", 67, 3, 17, 0, "workshop", None),
        ("surface-transport", STOCK, 3, 19, 0, "workshop", None),
        ("open-chassis", STOCK, 3, 19, 0, "chassis", None),
        ("infantry-transport", STOCK, 0, 19, 0, "workshop", None),
        ("infantry-picker", STOCK, 0, 19, 0, "ability", 0),
        ("cancel-infantry", STOCK, 0, 19, 0, "workshop", None),
        ("reselect-transport", STOCK, 3, 19, 0, "workshop", None),
        ("naval-picker", STOCK, 3, 19, 0, "ability", 0),
        ("focus-hull", STOCK, 3, 19, 0, "ability", 1),
        ("choose-hull", STOCK, 3, 19, ABILITY, "workshop", None),
        ("apply-sub", SUB, 3, 19, ABILITY, "workshop", None),
    )
    trace = []
    for (phase, slot, chassis, weapon, flags, view, focus), control in zip(phases, controls, strict=True):
        shared.send(driver, control)
        frame = directory / f"{phase}.png"
        diagnostic = None

        def read(source):
            nonlocal diagnostic
            try:
                image = source.convert("RGB")
                designs, draft = ORIGINAL.trance.design_state(driver, True)
                wanted = STARTING_ROSTER + [(SUB, NAME, ABILITY)] if phase == "apply-sub" else STARTING_ROSTER
                if ((draft["slot"], draft["ability_flags"]) != (slot, flags)
                        or tuple(draft[key] for key in ORIGINAL.trance.COMPONENTS) != (chassis, weapon, 0, 1)
                        or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != wanted):
                    raise VisionError("Original Deep Pressure Hull draft or roster differs")
                render = None
                if view == "ability":
                    items = ORIGINAL.eligibility.ability_picker(image, vision.vision)
                    choices = [item for item in items if item["role"] == "option"]
                    if ([item["label"] for item in choices] != (LAND_OPTIONS if chassis == 0 else SEA_OPTIONS)
                            or [item["row"] for item in choices if item["selected"]] != [focus]):
                        raise VisionError("Original Deep Pressure Hull picker eligibility or focus differs")
                elif view == "chassis":
                    items = ORIGINAL.eligibility.aircraft.chassis_picker(image, vision.vision, draft)
                else:
                    items, render = MEASURED.workshop_layout(driver, frame, image, vision)
                return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                        "locations": ORIGINAL.trance.layout(image, items)}
            except VisionError as error:
                diagnostic = error
                raise

        try:
            trace.append(vision.wait(driver, read, frame, 25))
        except (ProtocolError, VisionError) as error:
            raise VisionError(f"Original Deep Pressure Hull Workshop {phase} failed: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


def stage(driver, world, prototype, designs):
    expected = deepcopy(world)
    observer, target = expected["units"][:2]
    if (world["turn"] != 1 or len(world["units"]) != 7 or len(world["bases"]) != 7
            or tuple(world["map"][key] for key in ("width", "height")) != (40, 80)
            or any((row["x"], row["y"]) in (WATER, APPROACH, TARGET) for row in world["units"] + world["bases"])):
        raise ProtocolError("Original Deep Pressure Hull requires the declared opening coast and roster")
    for row, index, owner, xy in ((observer, 0, 1, HOME), (target, 1, 2, HIVE_HOME)):
        if ((row["runtime_id"], row["owner"], row["prototype_id"], row["x"], row["y"], row["damage"],
             row["order_code"], row["movement_spent"], row["home_base_id"])
                != (index, owner, 2, *xy, 0, 0, 0, -1)):
            raise ProtocolError("Original Deep Pressure Hull requires the two original opening Scouts")
    foil, = [row for row in designs if row["slot"] == OBSERVER]
    sub, = [row for row in designs if row["slot"] == SUB]
    if (tuple(foil[key] for key in ORIGINAL.trance.COMPONENTS) != (3, 0, 0, 1)
            or tuple(sub[key] for key in ORIGINAL.trance.COMPONENTS) != (3, 19, 0, 1)
            or (foil["ability_flags"], sub["ability_flags"]) != (0, ABILITY)):
        raise ProtocolError("Original Deep Pressure Hull requires the verified stock observer and Sub Transport recipes")

    memory = ORIGINAL.original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        grid = memory.image_word(ORIGINAL.tiles.MAP_TILE_POINTER)

        def tile(xy):
            x, y = xy
            return grid + ORIGINAL.tiles.MAP_RECORD_BYTES * (y * 20 + x // 2)

        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            def put(address, value):
                if (os.pwrite(writable.fileno(), value, address) != len(value)
                        or memory.read(address, len(value)) != value):
                    raise ProtocolError("Original Deep Pressure Hull fixture field failed readback")

            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    status = next(line for line in (process / "status").read_text().splitlines()
                                  if line.startswith("State:"))
                    if status.split()[1] == "T":
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError("Original Deep Pressure Hull fixture could not suspend the game")

                source, destination = map(tile, (HIVE_HOME, TARGET))
                terrain = memory.read(destination, 12)
                items = memory.word(destination + 8)
                scout = memory.address(ORIGINAL.units.UNIT_TABLE)
                enemy = scout + ORIGINAL.units.UNIT_STRIDE
                if (memory.word(source + 8) & 3 != 3 or items & 3
                        or any(memory.read(tile(xy) + 1, 1) != b"\x32" for xy in (WATER, APPROACH, TARGET))
                        or memory.read(enemy + 48, 4) != b"\xff" * 4):
                    raise ProtocolError("Original Deep Pressure Hull requires unstacked and empty shallow fixture sites")
                put(source + 8, struct.pack("<I", memory.word(source + 8) & ~ORIGINAL.tiles.VEHICLE_PRESENT))
                put(destination + 8, struct.pack("<I", items | ORIGINAL.tiles.VEHICLE_PRESENT))
                put(destination + 2, bytes([(terrain[2] & 0xF0) | 2]))
                put(scout + 10, struct.pack("<h", OBSERVER))
                put(enemy, struct.pack("<hh", *TARGET))
                put(enemy + 10, struct.pack("<h", prototype))
                relationships = ORIGINAL.combat.relations(memory)
                for owner, peer in ((1, 2), (2, 1)):
                    relationships[owner, peer] |= 24
                    put(ORIGINAL.combat.relation_address(memory, owner, peer),
                        struct.pack("<I", relationships[owner, peer]))
                if ORIGINAL.combat.relations(memory) != relationships:
                    raise ProtocolError("Original Deep Pressure Hull fixture changed another relationship")
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()

    observer.update(prototype_id=OBSERVER, prototype_name=foil["name"])
    target.update(x=TARGET[0], y=TARGET[1], prototype_id=prototype,
                  prototype_name=NAME if prototype == SUB else "Transport Foil")
    actual = ORIGINAL.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Deep Pressure Hull fixture changed another native world field")
    return actual


def native(driver):
    result = ORIGINAL.clean.native(driver)
    world = result["world"]
    camera, selection, city = ORIGINAL.amphib.radar.camera_and_selection(driver, world)
    memory = ORIGINAL.original.NativeMemory(driver)
    try:
        relations = ORIGINAL.combat.relations(memory)
        visibility = [{"slot": unit["runtime_id"], "mask": memory.read(memory.address(
            ORIGINAL.units.UNIT_TABLE + unit["runtime_id"] * ORIGINAL.units.UNIT_STRIDE + 39), 1)[0]}
            for unit in world["units"]]
    finally:
        memory.close()
    reading = ORIGINAL.tiles.tiles_at_checkpoint(driver, world["map"])
    anchors = [dict(zip(reading["tile_columns"], row, strict=True))
               for row in reading["tiles"] if tuple(row[1:3]) in SITES]
    return dict(result, camera=camera, selection=selection, city_name=city, tiles=anchors,
                relations=[relations[1, 2], relations[2, 1]], visibility_at_vehicles=visibility,
                battle_view=ORIGINAL.battle.native_presentation(driver))


def observe(driver, vision, directory, phase, expected, visibility, painter):
    frame = directory / f"{phase}.png"
    previous, diagnostic = None, None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver)
            if (state["world"] != expected or state["visibility_at_vehicles"][1]["mask"] != visibility
                    or state["selection"] != [1, 0]):
                raise VisionError("Original Deep Pressure Hull world or target visibility has not settled")
            with vision.Image.open(frame) as source:
                rendered = painter(source.convert("RGB"), state)
            row = {"phase": phase, **state, **rendered}
            if row == previous:
                return row
            previous = row
        except (VisionError, ProtocolError) as error:
            diagnostic, previous = error, None
        time.sleep(.25)
    raise VisionError(f"Original Deep Pressure Hull checkpoint {phase} did not settle: {diagnostic}")


def projection(camera, xy):
    if camera[0] != 0 or camera[7:] != [96, 48, 48, 24]:
        raise VisionError("Original Deep Pressure Hull marker needs the unscaled viewport projection")
    left, top, offset_x, offset_y = camera[3:7]
    return offset_x + (xy[0] - left) * camera[8], offset_y + (xy[1] - top) * camera[10]


def map_layout(image, state, vision, observer_tile, target_painted):
    if state["modal"] != 0 or state["battle_view"]["hud_mode"] != 0:
        raise VisionError("Original Deep Pressure Hull map is still modal")
    items = MEASURED.surface(image, state, vision)
    green = ORIGINAL.hud.GREEN_TEXT
    city = state["city_name"]
    zoom = ORIGINAL.amphib.radar.zoom
    items.extend((
        element("city-name", "text", city, zoom.name_glyph_bounds(image, vision.vision, city), "glyph-pixels"),
        element("minimap", "map", "Minimap viewport", bounds(image, (820, 676, 966, 718), {(255, 255, 255)}),
                "painted-frame"),
    ))
    fields = (
        ("unit-name", (6, 632, 133, 652), "SCOUT PATROL" if observer_tile == HOME else "GUN FOIL"),
        ("unit-stats", (8, 653, 131, 668), "(1-1-1)" if observer_tile == HOME else "((1)-1-4)"),
        ("unit-morale", (8, 669, 131, 683), "VERY GREEN (+)"),
        ("unit-home", (8, 681, 132, 697), "INDEPENDENT"),
        ("unit-movement", (8, 695, 132, 709),
         {HOME: "MOVES: 1", WATER: "MOVES: 3", APPROACH: "MOVES: 2"}[observer_tile]),
        ("unit-order", (8, 709, 132, 725), "NO ORDERS"),
    )
    for identity, region, expected in fields:
        items.append(shared.label(image, vision, identity, region, green, "map-unit-pane", expected))
    items.extend((
        shared.label(image, vision, "tile-coordinates", (180, 673, 241, 698), green, "map-tile-pane",
                     f"({observer_tile[0]},{observer_tile[1]})", compact=True),
        shared.label(image, vision, "tile-terrain", (138, 634, 243, 653), green, "map-tile-pane",
                     {HOME: "FLAT & ARID", WATER: "DEPTH: 468M", APPROACH: "DEPTH: 492M"}[observer_tile]),
    ))
    x, y = projection(state["camera"], TARGET)
    scope = (x - 48, y - 53, x + 22, y + 5)
    blue = {(0, 0, 255), (0, 97, 235)}
    painted = any(color in blue for _, color in image.crop(scope).getcolors() or ())
    if painted != target_painted:
        raise VisionError("Original Deep Pressure Hull target badge disagrees with the sample")
    if painted:
        items.append(element("target-badge", "image", "Painted Hive vessel badge",
                             bounds(image, scope, blue), "painted-pixels"))
    return {"locations": ORIGINAL.trance.layout(image, items), "target_badge_painted": painted}


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    prototype = config["target_prototype"]
    if (prototype not in (STOCK, SUB) or [tuple(fixture[key]) for key in ("home", "hive_home", "water", "approach", "target")]
            != list(SITES) or fixture["contact_and_vendetta"] != 24):
        raise ProtocolError("Original Deep Pressure Hull input requires the declared coastal encounter")
    visible = prototype == STOCK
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
            raise ProtocolError("Original Deep Pressure Hull Workshop lost its design or changed the map")
        prepared = stage(driver, opening["world"], prototype, designs)
        ORIGINAL.original.seed_control(driver, fixture["reference_rng_seed"])
        trace = []

        def point(phase, xy, spent, painter, mask=0, observer_mask=0):
            world = deepcopy(prepared)
            world["units"][0].update(x=xy[0], y=xy[1], movement_spent=spent)
            row = observe(driver, vision, directory, phase, world, mask, painter)
            if (any(row[key] != opening[key] for key in ("energy", "native_minerals", "editor"))
                    or [vehicle["mask"] for vehicle in row["visibility_at_vehicles"]] != [observer_mask, mask, 0, 0, 0, 0, 0]):
                raise ProtocolError(f"Original Deep Pressure Hull changed another observed native field at {phase}")
            trace.append(row)

        point("prepared", HOME, 0, lambda im, state: map_layout(im, state, vision, HOME, False))
        shared.send(driver, config["launch_key"])
        point("launch", WATER, 3, lambda im, state: map_layout(im, state, vision, WATER, False))
        shared.send(driver, config["approach_key"])
        if visible:
            point("contact-open", APPROACH, 6, lambda im, st: shared.contact.contact_layout(im, st, vision, 0), 2, 4)
            shared.send(driver, "Down")
            point("close-contact-focused", APPROACH, 6,
                  lambda im, st: shared.contact.contact_layout(im, st, vision, 1), 2, 4)
            shared.send(driver, "Return")
        point("approach", APPROACH, 6, lambda im, st: map_layout(im, st, vision, APPROACH, visible),
              2 if visible else 0, 4)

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
        raise ProtocolError("Undeclared original Deep Pressure Hull reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Deep Pressure Hull runtime metadata differs between cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Deep Pressure Hull inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Deep Pressure Hull trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
