#!/usr/bin/env python3
"""Trace the original Workshop obsolete flag, production offers, and reactivation."""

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
from ui import spatial
from ui import workshop_geometry_original as workshop_geometry
from ui import workshop_naval_launch_original as naval
from ui import workshop_obsolete_contract as contract
from ui import workshop_production_original as production
from ui.vision import VisionError


STOCK = production.creation.stock
STARTUP = STOCK.startup
SPECIAL = naval.SPECIAL
PICKER = naval.picker
CASES = Path(__file__).resolve().parent / "cases/design-workshop-obsolete.json"


def fingerprint():
    digest = hashlib.sha256(naval.fingerprint().encode("ascii") + production.fingerprint().encode("ascii"))
    digest.update(workshop_geometry.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def native_picker(memory, address):
    root = memory.address(PICKER.PICKER_WINDOW)
    if (memory.word(root) != memory.address(PICKER.PICKER_CLASS)
            or not memory.word(root + naval.widgets.WIN_VISIBLE) & 1
            or memory.word(root + naval.widgets.WIN_PARENT) != memory.address(PICKER.BASE_WINDOW)):
        raise VisionError("Original Obsolete production picker is not linked and visible")
    owner, city, selected, _, first = struct.unpack("<iIiii", memory.read(root + PICKER.PICKER_OWNER, 20))
    cols, rows, count, width, height, _, _, capacity = struct.unpack("<8i", memory.read(root + PICKER.PICKER_GRID, 32))
    if (owner, city, cols, rows, width, height, first, capacity) != (1, address, 5, 4, 135, 108, 0, 20):
        raise VisionError("Original Obsolete production picker page differs")
    if not -1 <= selected < count <= capacity:
        raise VisionError("Original Obsolete production picker has invalid focus or count")
    source = [PICKER.native_option_list(memory, root + PICKER.PICKER_FIRST_LIST + i * PICKER.PICKER_LIST_BYTES, count)
              for i in range(3)]
    options = [{"native_id": identity, "label": label, "details": [first_line, second_line]}
               for (identity, label), (_, first_line), (_, second_line) in zip(*source, strict=True)]
    return {"selected_index": selected, "options": options}


def state(driver, screen):
    point = production.live_state(driver)
    memory = STARTUP.NativeMemory(driver)
    try:
        prototypes = STOCK.read_prototypes(memory, 1)
        point["draft"] = STOCK.read_draft(memory, 1) if point["workshop_open"] else None
        base = point["human_base"]
        anchors = naval.map_anchors
        address = memory.address(anchors.BASES_ADDRESS + base["runtime_id"] * anchors.BASE_RECORD_BYTES)
        size, *fields = struct.unpack("<11i", memory.read(address + PICKER.QUEUE_SIZE_OFFSET, 44))
        if not 0 <= size < len(fields) or fields[0] != base["project_id"]:
            raise ProtocolError("Original Obsolete queue no longer matches the active project")
        point["queue"] = {"size": size, "current": fields[0], "waiting": fields[1:1 + size]}
        point["picker"] = native_picker(memory, address) if screen == "picker" else None
    finally:
        memory.close()
    return point, prototypes


def picker_locations(image, ocr, observed):
    selected = observed["selected_index"]
    options = observed["options"]
    title_colors = PICKER.TITLE_COLORS | {(218, 134, 119)}
    elements = []
    focus = []
    for index in range(20):
        option = options[index] if index < len(options) else None
        identity = f"option-{index}"
        region = naval.native_cell_region(index)
        x, y, right, _ = region
        title = (x + 3, y + 5, right - 2, y + 23)
        inks = title_colors.intersection(color for _, color in image.crop(title).getcolors())
        if len(inks) != int(option is not None):
            raise VisionError("Original Obsolete native option count differs from painted cards")
        highlighted = image.getpixel((x + 5, y + 2)) == PICKER.FOCUS_COLOR
        if highlighted:
            focus.append(index)
        elements.append(naval.element(identity, "option", option["label"].upper() if option else None,
                                       naval.bounds(image, region, PICKER.CARD_EDGE),
                                       "painted-frame", "picker", selected=index == selected, occupied=option is not None,
                                       native_id=option["native_id"] if option else None))
        if option:
            color, = inks
            label = naval.text(image, title, color, ocr)
            if label == "COLONY POX":
                label = "COLONY POD"
            if label != option["label"].upper():
                raise VisionError(f"Original Obsolete native option differs from its painted label: {label}")
            elements.append(naval.element(f"{identity}-name", "text", label, naval.bounds(image, title, inks),
                                          "glyph-pixels", identity))
        if highlighted and option:
            elements.append(naval.element("focus-outline", "selection-highlight", option["label"].upper(),
                                          naval.bounds(image, region, {PICKER.FOCUS_COLOR}), "painted-highlight", "picker"))
    if focus != ([] if selected == -1 else [selected]):
        raise VisionError("Original Obsolete production picker painted focus differs from native")
    for name, box, label in (("ok", (511, 505, 614, 526), (546, 508, 578, 523)),
                             ("cancel", (614, 505, 719, 526), (629, 507, 700, 524))):
        ink = SPECIAL.glyph(image, ocr, f"{name}-label", label, SPECIAL.BLACK, name)
        elements.extend((naval.element(name, "button", ink["label"], naval.bounds(image, box, spatial.CONTROL_FILL),
                                       "painted-control", "picker"), ink))
    return naval.geometry.grouped(elements, "Measured production offers and focus", "picker")


def base_locations(image, ocr):
    caption = (396, 585, 633, 616)
    color = (16, 228, 0)
    name = production.read_text(image, caption, color, ocr)
    return naval.geometry.grouped([
        naval.element("base-name", "text", name, naval.bounds(image, caption, {color}), "glyph-pixels", "base"),
        SPECIAL.glyph(image, ocr, "active-project", (16, 638, 129, 657), (53, 61, 115), "base"),
        SPECIAL.glyph(image, ocr, "turns", (28, 724, 113, 744), (68, 100, 160), "base"),
    ], "Measured current project at Gaia's Landing", "base")


def design_card(image, ocr, obsolete):
    roster = SPECIAL.NESTED
    color = (255, 255, 255) if obsolete else roster.ROSTER_GLYPH
    expected = "OBSOLETE (1)" if obsolete else "1. LASER"
    matching = []
    for cell in roster.roster_cells(image, image.load()):
        left, top, right, _ = cell["bounds"]
        box = (left + 3, top + 2, right - 3, top + 14)
        try:
            label = naval.text(image, box, color, ocr).replace("{", "(")
        except VisionError:
            continue
        if label == expected:
            ink = naval.element("design-card-label", "text", label, naval.bounds(image, box, {color}),
                                "glyph-pixels", "design-card")
            matching.append((cell, ink))
    if len(matching) != 1:
        raise VisionError(f"Original Workshop requires one visible {expected} roster card")
    (cell, label), = matching
    return [
        naval.element("design-card", "option", label["label"], cell["bounds"], "painted-frame", "workshop",
                      selected=cell["highlighted"], column=cell["column"]),
        label,
    ]


def workshop_locations(image, ocr, current, native_geometry):
    window, local = native_geometry
    x, y, _, _ = window["client_bounds"]
    obsolete = current["design"]["obsolete_for_player"]
    elements = [
        SPECIAL.glyph(image, ocr, "preview", (385, 203, 638, 227), STOCK.WORKSHOP_TEXT, "workshop"),
        SPECIAL.glyph(image, ocr, "status", (309, 646, 708, 673), STOCK.WORKSHOP_TEXT, "workshop"),
        *design_card(image, ocr, obsolete),
    ]
    for name, search in (
        ("obsolete", (458, 514, 565, 536)), ("done", (242, 514, 349, 536)), ("apply", (242, 488, 349, 510)),
    ):
        left, top, right, bottom = naval.bounds(image, search, spatial.CONTROL_FILL)
        native_bounds = workshop_geometry.geometry.translate_rect(local[name], x, y)
        if [left, top, right, bottom] != native_bounds:
            raise VisionError(f"Original Workshop {name} paint differs from its native bounds")
        label = SPECIAL.glyph(image, ocr, f"{name}-label", (left + 4, top + 2, right - 4, bottom - 2),
                              SPECIAL.BLACK, name)
        elements.extend((
            naval.element(name, "button", label["label"], native_bounds, "native-rect-and-paint", "workshop"),
            label,
        ))
    if obsolete and current["draft"]["slot"] == 64:
        elements.extend((
            SPECIAL.glyph(image, ocr, "obsolete-preview-label", (465, 241, 555, 257), (255, 0, 0), "workshop"),
            SPECIAL.glyph(image, ocr, "in-use", (127, 609, 244, 623), naval.geometry.GREEN, "workshop"),
            SPECIAL.glyph(image, ocr, "in-production", (127, 623, 244, 638), naval.geometry.GREEN, "workshop"),
        ))
    return naval.geometry.grouped(elements, "Measured Workshop Obsolete controls and design", "workshop")


def render_state(image, vision, screen, current, native_geometry):
    if image.size != (1024, 768):
        raise VisionError("Original Workshop Obsolete requires the unscaled viewport")
    ocr = vision.vision
    if screen == "workshop":
        elements = workshop_locations(image, ocr, current, native_geometry)
    elif screen == "base":
        elements = base_locations(image, ocr)
    elif screen == "picker":
        elements = picker_locations(image, ocr, current["picker"])
    else:
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        elements = [SPECIAL.glyph(image, ocr, "map-unit", (31, 638, 112, 655), naval.geometry.GREEN, None)]
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": elements}


def observe(driver, frame, vision, step, baseline):
    last_error = None
    previous = None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            current, prototypes = state(driver, step.screen)
            others = [row for row in prototypes if row["slot"] != 64]
            if baseline is not None and others != baseline:
                raise ProtocolError("Original Obsolete changed other prototype rows")
            geometry = workshop_geometry.native_bounds(driver) if step.screen == "workshop" else None
            with vision.Image.open(frame) as source:
                locations = render_state(source.convert("RGB"), vision, step.screen, current, geometry)
            point = {"action": step.action, "locations": locations, **current}
            contract.validate_point(point, step)
        except (ProtocolError, VisionError, ValueError) as error:
            last_error = error
            previous = None
        else:
            if point == previous:
                return point, others
            previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original Workshop Obsolete did not settle at {step.action}: {last_error}")


def capture(driver, observer, vision, directory):
    source = production.creation.apply_source_fixture(driver)
    terrain = STARTUP.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    production.capture(driver, observer, vision, directory)
    trace = []
    baseline = None
    for step in contract.STEPS:
        if isinstance(step.control, str):
            STARTUP.base.raw_key(driver, step.control)
        elif step.control:
            driver.click(*step.control)
        point, other_prototypes = observe(driver, directory / f"{step.action}.png", vision, step, baseline)
        if baseline is None:
            baseline = other_prototypes
        trace.append(point)
        (directory / "obsolete-trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    output = {"trace": trace}
    contract.validate_output(output)
    return terrain, source, output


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
    directory = Path(tempfile.mkdtemp(prefix="workshop-obsolete-", dir=args.artifacts))
    print(f"Private original Workshop Obsolete artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, source, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original Workshop Obsolete observer changed during capture")
        metadata = dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        map_sha256=hashlib.sha256(terrain).hexdigest(), gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Obsolete failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
