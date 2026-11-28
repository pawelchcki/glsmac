#!/usr/bin/env python3
"""Observe original trained Needlejet production and its first out-and-back flight."""

import argparse
import hashlib
from itertools import groupby
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import spatial
from ui import workshop_fusion_production_original as geometry
from ui import workshop_naval_launch_original as native_helpers
from ui import workshop_needlejet_flight_contract as contract
from ui import workshop_needlejet_original as aircraft
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


STOCK = aircraft.STOCK
STARTUP = aircraft.STARTUP
PRODUCTION = geometry.production
SPECIAL = aircraft.special
CASES = Path(__file__).resolve().parent / "cases/design-workshop-needlejet-flight.json"
WHITE = (255, 255, 255)


def fingerprint():
    digest = hashlib.sha256(aircraft.fingerprint().encode("ascii") + native_helpers.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def live_state(driver, screen):
    state = PRODUCTION.live_state(driver)
    city = state["human_base"]
    memory = STARTUP.NativeMemory(driver)
    try:
        anchor = native_helpers.map_anchors
        base_address = memory.address(anchor.BASES_ADDRESS + city["runtime_id"] * anchor.BASE_RECORD_BYTES)
        designs = STOCK.read_prototypes(memory, 1)
        state["design"] = next((row for row in designs if row["slot"] == contract.DESIGN["slot"]), None)
        state["draft"] = STOCK.read_draft(memory, 1) if state["workshop_open"] else None
        state["queue_size"] = memory.word(base_address + native_helpers.picker.QUEUE_SIZE_OFFSET, signed=True)
        state["tile_anchors"] = native_helpers.read_tiles(memory, ((19, 67), (21, 67)))
        state["picker"] = native_helpers.native_picker(memory, base_address) if screen == "production-picker" else None
        state["garrison"] = [
            row["runtime_id"] for row in state["world"]["units"]
            if (row["owner"], row["x"], row["y"]) == (city["owner"], city["x"], city["y"])
        ]
    finally:
        memory.close()
    return state, designs


def production_picker(image, native, ocr):
    offers = [i for i, item in enumerate(native["items"]) if item["native_id"] == contract.DESIGN["slot"]]
    if len(offers) != 1:
        raise ProtocolError("Original city lacks its unique authored Needlejet production offer")
    selected = native["selected_index"]
    index = offers[0]
    choice = native["items"][index]
    focus = []
    for i in range(len(native["items"])):
        x, y, _, _ = native_helpers.native_cell_region(i)
        if image.getpixel((x + 5, y + 2)) == WHITE:
            focus.append(i)
    if focus != [selected]:
        raise VisionError("Original Needlejet production painted and native focus differ")
    picker = native_helpers.picker
    x, y, right, bottom = native_helpers.native_cell_region(index)
    cell = bounds(image, (x, y, right, bottom), {WHITE} if index == selected else picker.CARD_EDGE)
    label, label_bounds = native_helpers.coastal.stacked_label(
        image, ocr, (x + 2, y + 5, right - 2, y + 20), (218, 134, 119)
    )
    if label != choice["label"].upper():
        raise VisionError(f"Original Needlejet production glyphs differ from the native list: {label}")
    records = [
        element("design-cell", "option", label, cell, "painted-frame", "production-picker", selected=index == selected),
        element("design-label", "text", label, label_bounds, "glyph-pixels", "design-cell"),
        SPECIAL.glyph(image, ocr, "design-turns", (x + 4, y + 81, right - 4, y + 94), picker.DETAIL_COLOR, "design-cell"),
        SPECIAL.glyph(image, ocr, "design-stats", (x + 4, y + 94, right - 4, y + 105), picker.DETAIL_COLOR, "design-cell"),
        element("focused-option", "selection-highlight", native["items"][selected]["label"],
                bounds(image, native_helpers.native_cell_region(selected), {WHITE}),
                "painted-highlight", "production-picker"),
        SPECIAL.glyph(image, ocr, "ok-label", (540, 506, 583, 524), SPECIAL.BLACK, "production-picker"),
    ]
    return {"screen": "production-picker", "offered_index": index, "focused_index": selected}, geometry.grouped(
        records, "Measured Needlejet production picker", "production-picker"
    )


def base_panel(image, ocr, action):
    city_region = (396, 585, 633, 616)
    city = PRODUCTION.read_text(image, city_region, (16, 228, 0), ocr)
    name, name_bounds = native_helpers.coastal.stacked_label(image, ocr, (9, 638, 134, 672), (53, 61, 115))
    if name is None:
        raise VisionError("Original aircraft production base panel has no project label")
    render = {"screen": "base", "base_name": city, "production": name}
    items = [
        element("base-name", "text", city, bounds(image, city_region, {(16, 228, 0)}), "glyph-pixels", "base"),
        element("current-project", "text", name, name_bounds, "glyph-pixels", "base"),
    ]
    if action == "confirm-production":
        turns = SPECIAL.glyph(image, ocr, "turn-estimate", (28, 724, 113, 744), (68, 100, 160), "base")
        items.append(turns)
        render["turn_estimate"] = turns["label"]
    return render, geometry.grouped(items, "Measured Needlejet base and project", "base")


def first_air_gallery(image, ocr, screen):
    ink = SPECIAL.glyph(image, ocr, "action-label", (888, 751, 958, 767), SPECIAL.BLACK, "action")
    records = [
        element("action", "button", ink["label"], bounds(image, (821, 744, 1024, 768), {(32, 8, 6), (136, 12, 12)}),
                "painted-control", "milestone"),
        ink,
    ]
    if screen == "milestone":
        title = SPECIAL.glyph(image, ocr, "caption-line-one", (250, 128, 770, 144), (16, 228, 0), "milestone")
        title["label"] = title["label"].replace("M.¥.", "M.Y.", 1)
        second = SPECIAL.glyph(image, ocr, "caption-line-two", (250, 144, 350, 157), (16, 228, 0), "milestone")
        if not title["label"].endswith("UNVEILS THE FIRST AIR UNIT ON") or second["label"] != "PLANET!":
            raise VisionError("Original aircraft milestone caption differs")
        records.extend((title, second))
    return {"screen": screen}, geometry.grouped(records, "Measured first-air milestone and gallery", "milestone")


def map_city_label(image, ocr):
    color = (16, 228, 0)
    pixels = image.load()
    left, right = 420, 637
    city_labels = []
    for painted, rows in groupby(range(195, 376), lambda y: any(pixels[x, y] == color for x in range(left, right))):
        if painted:
            span = list(rows)
            line = SPECIAL.glyph(image, ocr, "world-city-name", (left, span[0], right, span[-1] + 1),
                                 color, "flight-map")
            if line["label"] == "GAIA'S LANDING":
                city_labels.append(line)
    if len(city_labels) != 1:
        raise VisionError("Original flight map requires one painted Gaia's Landing label")
    return city_labels[0]


def flight_map(image, ocr, action):
    green = geometry.GREEN
    name_head = SPECIAL.glyph(image, ocr, "unit-name-line-one", (28, 637, 118, 655), green, "unit-name")
    name_tail_region = (28, 654, 118, 669)
    name_tail = element("unit-name-line-two", "text", text(image, name_tail_region, green, ocr),
                        bounds(image, name_tail_region, {green}), "glyph-pixels", "unit-name")
    name = geometry.union([name_head["bounds"], name_tail["bounds"]])
    items = [
        element("unit-name", "text", f"{name_head['label']} {name_tail['label']}", name,
                "visible-element-union", "flight-map"),
        name_head, name_tail,
        *(SPECIAL.glyph(image, ocr, key, box, color, "flight-map") for key, box, color in (
            ("stats", (20, 668, 125, 683), green),
            ("home-base", (12, 695, 125, 710), green),
            ("moves", (12, 710, 103, 723), green),
            ("fuel-caption", (11, 723, 42, 737), green),
            ("orders", (11, 737, 106, 752), green),
        )),
        map_city_label(image, ocr),
    ]
    for key, box, color in (
        ("visible-fuel", (40, 722, 109, 738), (0, 255, 0)),
        ("tile-coordinates", (185, 678, 236, 696), green),
    ):
        items.append(element(key, "text", text(image, box, color, ocr, compact=True), bounds(image, box, {color}),
                             "glyph-pixels", "flight-map"))
    if action == "close-gallery":
        items.append(SPECIAL.glyph(image, ocr, "production-notice", (291, 586, 614, 603), geometry.TEAL, "flight-map"))
    return geometry.grouped(items, "Measured original Needlejet flight HUD", "flight-map")


def render_state(image, state, vision, step):
    action, _, screen, turn, _ = step
    if image.size != tuple(contract.FIXTURE["viewport"]):
        raise VisionError("Original Needlejet flight requires the unscaled viewport")
    ocr = vision.vision
    if screen in ("workshop", "ability"):
        render, locations = aircraft.locate(image, vision, screen, state)
        return {**(render or {}), "screen": screen}, locations
    if screen == "production-picker":
        render, records = production_picker(image, state["picker"], ocr)
    elif screen == "base":
        render, records = base_panel(image, ocr, action)
    elif screen in ("milestone", "gallery"):
        render, records = first_air_gallery(image, ocr, screen)
    else:
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        render = {"screen": "map"}
        records = flight_map(image, ocr, action) if turn == 2 else []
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
                raise VisionError("Original Needlejet flight mode has not settled")
            if turn == 1 and baseline is not None and [r for r in designs if r["slot"] != contract.DESIGN["slot"]] != baseline:
                raise ProtocolError("Original Needlejet flight changed unrelated active designs during authoring")
            with vision.Image.open(path) as source:
                render, locations = render_state(source.convert("RGB"), state, vision, step)
            point = {"action": action, "render": render, "locations": locations, **state}
            contract.validate_point(point, step)
        except (ProtocolError, VisionError, ValueError) as error:
            previous = None
            last_error = error
            time.sleep(.25)
            continue
        if previous == point:
            return point, designs
        previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original Needlejet flight did not settle at {action}: {last_error}")


def drive(driver, vision, directory, step, previous):
    action, control, _, turn, _ = step
    if control == "hold":
        STARTUP.timing.hold_units(driver)
        PRODUCTION.opening.wait_turn_complete(driver, vision, directory / "ready-for-turn.png")
    elif control == "stage":
        base = previous["human_base"]
        if (base["project_id"], base["raw_minerals"]) != (contract.MINERALS["project_id"], contract.MINERALS["natural"]):
            raise ProtocolError("Original Needlejet mineral fixture requires its confirmed production project")
        PRODUCTION.fixture_tools.stage_minerals(driver, base, contract.MINERALS["natural"], contract.MINERALS["staged"])
    elif control == "next-turn":
        PRODUCTION.opening.next_turn(driver, vision, directory, action, turn)
    else:
        aircraft.COMPONENT.send_control(driver, control)


def capture(driver, observer, vision, directory):
    terrain = STARTUP.base.arid_map()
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
        trace.append(point)
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    output = {"trace": trace}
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
    directory = Path(tempfile.mkdtemp(prefix="needlejet-flight-", dir=args.artifacts))
    print(f"Private original Needlejet flight artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = aircraft.prepare_source(driver)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original Needlejet flight observer changed during capture")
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
        print(f"Original Needlejet flight trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
