#!/usr/bin/env python3
"""Observe original coastal Transport production and an ordinary first launch."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from state_trace import rendered_world_original as map_anchors
from ui import native_widget_tree as widgets
from ui import production_picker_locations_original as picker
from ui import spatial
from ui import workshop_coastal_foil_original as coastal
from ui import workshop_fusion_production_original as geometry
from ui import workshop_naval_launch_contract as contract
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


STOCK = coastal.STOCK
STARTUP = coastal.STARTUP
PRODUCTION = geometry.production
SPECIAL = coastal.special
CASES = Path(__file__).resolve().parent / "cases/design-workshop-naval-launch.json"
WHITE = (255, 255, 255)
MAP_NAME = (16, 228, 0)
BASE_XY = (19, 67)
WATER_XY = (21, 67)


def fingerprint():
    digest = hashlib.sha256(coastal.fingerprint().encode("ascii") + geometry.fingerprint().encode("ascii"))
    digest.update(picker.fingerprint().encode("ascii") + map_anchors.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_tiles(memory, xy_values):
    source = coastal.world_locations
    half_width, pointer = (memory.image_word(offset) for offset in (source.MAP_HALF_WIDTH, source.MAP_TILE_POINTER))
    if half_width != 20 or not pointer:
        raise ProtocolError("Original naval launch map tile metadata differs")
    result = []
    for x, y in xy_values:
        address = pointer + source.MAP_RECORD_BYTES * (y * half_width + x // 2)
        _, contour, occupants, region, _, _, _, _, items, _ = struct.unpack("<7BbII", memory.read(address, 16))
        result.append({"xy": [x, y], "contour": contour, "region": region, "occupant_slot": occupants & 15,
                       "base_present": bool(items & source.BASE_PRESENT), "vehicle_present": bool(items & source.VEHICLE_PRESENT)})
    return result


def native_picker(memory, base_address):
    root = memory.address(picker.PICKER_WINDOW)
    if memory.word(root) != memory.address(picker.PICKER_CLASS) or not memory.word(root + widgets.WIN_VISIBLE) & 1:
        raise VisionError("Original naval production picker is not visible")
    owner, current_base, selected, _, first_item = struct.unpack("<iIiii", memory.read(root + picker.PICKER_OWNER, 20))
    cols, rows, count, width, height, _, _, capacity = struct.unpack("<8i", memory.read(root + picker.PICKER_GRID, 32))
    if (owner, current_base, first_item, cols, rows, width, height, capacity) != (1, base_address, 0, 5, 4, 135, 108, 20):
        raise ProtocolError("Original naval production picker native page differs")
    if not 0 <= selected < count <= capacity:
        raise VisionError("Original naval production picker native focus is invalid")
    lists = [picker.native_option_list(memory, root + picker.PICKER_FIRST_LIST + i * picker.PICKER_LIST_BYTES, count)
             for i in range(3)]
    options = [{"native_id": identity, "label": label, "details": [first, second]}
               for (identity, label), (_, first), (_, second) in zip(*lists, strict=True)]
    return {"selected_index": selected, "items": options}


def live_state(driver, screen):
    state = PRODUCTION.live_state(driver)
    world = state["world"]
    base = state["human_base"]
    memory = STARTUP.NativeMemory(driver)
    try:
        base_address = memory.address(map_anchors.BASES_ADDRESS + base["runtime_id"] * map_anchors.BASE_RECORD_BYTES)
        designs = STOCK.read_prototypes(memory, 1)
        state["design"] = next((row for row in designs if row["slot"] == contract.SHIP["slot"]), None)
        state["draft"] = STOCK.read_draft(memory, 1) if state["workshop_open"] else None
        state["base_name"] = memory.text(base_address + map_anchors.BASE_NAME_OFFSET)
        state["queue_size"] = memory.word(base_address + picker.QUEUE_SIZE_OFFSET, signed=True)
        state["tile_anchors"] = read_tiles(memory, (BASE_XY, WATER_XY))
        state["garrison"] = [row["runtime_id"] for row in world["units"]
                             if (row["owner"], row["x"], row["y"]) == (base["owner"], base["x"], base["y"])]
        state["picker"] = native_picker(memory, base_address) if screen == "production-picker" else None
        if world["turn"] == 2:
            start = memory.address(map_anchors.MAP_CONSOLE + map_anchors.CAMERA_FIELDS)
            fields = struct.unpack("<11i", memory.read(start, 44))
            state["camera"] = {"zoom_factor": fields[0], "target_tile_xy": list(fields[1:3]),
                               "pixel_origin_xy": list(fields[5:7])}
        else:
            state["camera"] = None
    finally:
        memory.close()
    return state, designs


def native_cell_region(index):
    row, col = divmod(index, 5)
    x, y = 175 + 135 * col, 68 + 108 * row
    return (x, y, x + 134, y + 107)


def production_picker(image, native, ocr):
    offers = [index for index, choice in enumerate(native["items"]) if choice["native_id"] == contract.SHIP["slot"]]
    if len(offers) != 1:
        raise ProtocolError("Original coastal city lacks a unique offered Transport design")
    index = offers[0]
    choice = native["items"][index]
    selected = native["selected_index"]
    focused = [i for i in range(len(native["items"])) if image.getpixel(
        (native_cell_region(i)[0] + 5, native_cell_region(i)[1] + 2)
    ) == WHITE]
    if focused != [selected]:
        raise VisionError("Original naval production native and painted focus differ")
    x, y, right, bottom = native_cell_region(index)
    cell = bounds(image, (x, y, right, bottom), {WHITE} if index == selected else picker.CARD_EDGE)
    label = SPECIAL.glyph(image, ocr, "transport-label", (x + 2, y + 5, right - 2, y + 23),
                          (88, 140, 44), "transport-cell")
    if label["label"] != choice["label"].upper():
        raise VisionError("Original sea production offer text differs from native design list")
    stats = SPECIAL.glyph(image, ocr, "transport-stats", (x + 4, y + 94, right - 4, y + 105),
                          picker.DETAIL_COLOR, "transport-cell")
    if stats["label"] == "O-2-3":
        stats["label"] = "0-2-3"  # A zero is painted in this compact original font.
    records = [
        element("transport-cell", "option", label["label"], cell, "painted-frame", "production-picker",
                selected=index == selected),
        label,
        SPECIAL.glyph(image, ocr, "transport-turns", (x + 4, y + 81, right - 4, y + 94),
                      picker.DETAIL_COLOR, "transport-cell"),
        stats,
        element("focused-option", "selection-highlight", native["items"][selected]["label"],
                bounds(image, native_cell_region(selected), {WHITE}), "painted-highlight", "production-picker"),
        SPECIAL.glyph(image, ocr, "ok-label", (540, 506, 583, 524), (0, 0, 0), "production-picker"),
    ]
    return {"screen": "production-picker", "offered_index": index, "focused_index": selected}, geometry.grouped(
        records, "Measured coastal city production picker", "production-picker",
    )


def launch_map(image, ocr, launched):
    green = geometry.GREEN
    items = [SPECIAL.glyph(image, ocr, name, box, color, "naval-map") for name, box, color in (
        ("selected-unit", (29, 638, 118, 655), green),
        ("unit-stats", (32, 653, 118, 669), green),
        ("home-base", (12, 680, 125, 696), green),
        ("moves", (12, 696, 100, 710), green),
        ("world-city-name", (429, 328, 595, 343), MAP_NAME),
        ("mission-year", (784, 726, 901, 741), geometry.TEAL),
    )]
    for name, box in (("cargo", (12, 710, 100, 724)), ("tile-coordinates", (185, 678, 236, 696))):
        label = text(image, box, green, ocr, compact=name == "tile-coordinates")
        items.append(element(name, "text", label, bounds(image, box, {green}), "glyph-pixels", "naval-map"))
    if launched:
        items.extend((
            SPECIAL.glyph(image, ocr, "water-kind", (144, 621, 238, 636), green, "naval-map"),
            SPECIAL.glyph(image, ocr, "water-depth", (144, 635, 238, 651), green, "naval-map"),
            element("launched-flag", "image", "Transport's selected flag",
                    bounds(image, (587, 259, 620, 297), {(0, 235, 0), (0, 255, 0)}),
                    "painted-marker-pixels", "naval-map", selected=True),
            element("launched-hull", "image", "Transport hull pixels over the shallows",
                    bounds(image, (590, 287, 668, 322), {(42, 49, 48), (72, 88, 88), (56, 64, 64), (64, 76, 76)}),
                    "painted-illustration-pixels", "naval-map"),
        ))
    else:
        items.append(SPECIAL.glyph(image, ocr, "production-notice", (291, 586, 505, 603), geometry.TEAL, "naval-map"))
    return geometry.grouped(items, "Measured coastal Transport and city map anchors", "naval-map")


def render_state(image, state, vision, step):
    action, _, screen, turn, _ = step
    if image.size != tuple(contract.FIXTURE["viewport"]):
        raise VisionError("Original naval launch requires the unscaled viewport")
    if screen in ("workshop", "weapon", "armor"):
        render, locations = coastal.locate(image, vision, screen, state)
        return {**render, "screen": screen}, locations
    if screen == "production-picker":
        render, records = production_picker(image, state["picker"], vision.vision)
    elif screen == "base":
        render, records = geometry.base_panel(image, state, vision, action)
    else:
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        render = {"screen": "map"}
        records = launch_map(image, vision.vision, action == "launch-east") if turn == 2 else []
    return render, {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, path, vision, step, baseline):
    action, _, screen, turn, modal = step
    previous = None
    last_error = None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            state, designs = live_state(driver, screen)
            if (state["world"]["turn"], state["modal_state"]) != (turn, modal):
                raise VisionError("Original naval launch mode has not settled")
            if turn == 1 and baseline is not None and [r for r in designs if r["slot"] != contract.SHIP["slot"]] != baseline:
                raise ProtocolError("Original naval launch changed other native designs")
            with vision.Image.open(path) as source:
                render, locations = render_state(source.convert("RGB"), state, vision, step)
            point = {"action": action, "render": render, "locations": locations, **state}
            contract.validate_point(point, step)
        except (VisionError, ProtocolError, ValueError) as error:
            previous = None
            last_error = error
            time.sleep(.25)
            continue
        if previous == point:
            return point, designs
        previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original naval launch did not settle at {action}: {last_error}")


def drive(driver, vision, directory, step, previous):
    action, control, _, turn, _ = step
    if control == "hold":
        STARTUP.timing.hold_units(driver)
        PRODUCTION.opening.wait_turn_complete(driver, vision, directory / "ready-for-turn.png")
    elif control == "stage":
        base = previous["human_base"]
        if (base["project_id"], base["raw_minerals"]) != (contract.MINERALS["project_id"], contract.MINERALS["natural"]):
            raise ProtocolError("Original naval mineral input requires the confirmed project")
        PRODUCTION.fixture_tools.stage_minerals(driver, base, contract.MINERALS["natural"], contract.MINERALS["staged"])
    elif control == "next-turn":
        PRODUCTION.opening.next_turn(driver, vision, directory, action, turn)
    else:
        coastal.COMPONENT.send_control(driver, control)


def capture(driver, observer, vision, directory):
    terrain = coastal.coastal_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    trace = []
    baseline = None
    for step in contract.STEPS:
        drive(driver, vision, directory, step, trace[-1] if trace else None)
        point, designs = observe(driver, directory / f"{step[0]}.png", vision, step, baseline)
        if baseline is None:
            baseline = designs
            coast = coastal.coast_state(driver, point["world"])
        trace.append(point)
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    output = {"trace": trace, "coast": coast}
    contract.validate_output(output)
    return terrain, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    case, = load_request()["cases"]
    contract.validate_case(case)
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="naval-launch-", dir=args.artifacts))
    print(f"Private original naval launch artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = coastal.prepare_source(driver)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original naval launch observer changed during capture")
        write_response(dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                            map_sha256=hashlib.sha256(terrain).hexdigest(), gaian_source=source,
                            ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256),
                       [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original naval launch trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
