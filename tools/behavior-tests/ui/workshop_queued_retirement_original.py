#!/usr/bin/env python3
"""Trace original Retire after populating the current city's production queue."""

import argparse
import hashlib
from itertools import groupby
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import production_queue_locations_original as queue_ui
from ui import spatial
from ui import workshop_built_retirement_original as retire
from ui import workshop_queued_retirement_contract as contract
from ui.vision import VisionError, consensus


STARTUP = retire.STARTUP
WORKSHOP = retire.workshop
PICKER = WORKSHOP.PICKER
NAVAL = WORKSHOP.naval
SPECIAL = retire.SPECIAL
CITY = queue_ui.city
CASES = Path(__file__).resolve().parent / "cases/design-workshop-queued-retirement.json"


def fingerprint():
    digest = hashlib.sha256(retire.fingerprint().encode("ascii") + queue_ui.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def native_state(driver, screen):
    state, prototypes = retire.native_state(driver, "picker" if screen == "queue" else screen)
    memory = queue_ui.QueueMemory(driver)
    try:
        rival_queues = []
        for base in state["world"]["bases"]:
            if base["owner"] == 1:
                continue
            address = memory.address(queue_ui.anchors.BASES_ADDRESS + base["runtime_id"] * queue_ui.anchors.BASE_RECORD_BYTES)
            size, project, *items = struct.unpack("<11i", memory.read(address + PICKER.QUEUE_SIZE_OFFSET, 44))
            if not 0 <= size <= len(items) or project != base["project_id"]:
                raise ProtocolError("Original rival queue does not match its active project")
            rival_queues.append({"base": base["runtime_id"], "owner": base["owner"], "current": project,
                                 "waiting": items[:size]})
        state["rival_queues"] = rival_queues
        button_bounds = None
        if screen == "queue":
            root = memory.address(PICKER.PICKER_WINDOW)

            def identify(address, parent, index):
                if address == root:
                    return "queue-picker", "production-picker"
                return None

            tree = queue_ui.widgets.collect(memory, root, identify)
            buttons = sorted(tree[1:], key=lambda row: row["local_bounds"][0])
            if len(buttons) != len(queue_ui.FOOTER) or any(not row["subtree_visible"] for row in tree):
                raise VisionError("Original queued Retire has unexpected queue footer controls")
            button_bounds = {
                name: queue_ui.widgets.viewport_bounds(row["local_bounds"], (149, 65))
                for (name, _), row in zip(queue_ui.FOOTER, buttons, strict=True)
            }
    finally:
        memory.close()
    return state, prototypes, button_bounds


def queue_locations(image, ocr, state, visible):
    element = NAVAL.element
    bounds = NAVAL.bounds
    rows = [
        element("queue-pane", "panel", "Waiting queue", bounds(image, (139, 570, 242, 713), {CITY.OUTLINE, CITY.INSET}),
                "painted-frame", "city"),
        element("queue", "button", "QUEUE", bounds(image, (140, 571, 240, 596), spatial.CONTROL_FILL),
                "painted-control", "queue-pane"),
        SPECIAL.glyph(image, ocr, "queue-label", (151, 578, 226, 593), SPECIAL.BLACK, "queue"),
    ]
    name_region = (396, 585, 633, 616)
    name_color = (16, 228, 0)
    name = WORKSHOP.production.read_text(image, name_region, name_color, ocr)
    rows.append(element("base-name", "text", name, bounds(image, name_region, {name_color}), "glyph-pixels", "city"))
    project_color = (235, 235, 235) if state["queue"]["current"] == contract.STOCKPILE else (53, 61, 115)
    project, project_bounds = NAVAL.coastal.stacked_label(image, ocr, (9, 638, 134, 672), project_color)
    if project is None:
        raise VisionError("Original queued Retire city has no painted project")
    rows.append(element("base-project", "text", project, project_bounds, "glyph-pixels", "city"))
    waiting = state["queue"]["waiting"]
    focus = []
    for index, top in enumerate(range(598, 710, 14)):
        queued = waiting[index] if index < len(waiting) else None
        selected = image.getpixel((150, top)) in CITY.SELECTED_TAB
        color = SPECIAL.BLACK if selected else (queue_ui.FILLED_INK if queued is not None else queue_ui.EMPTY_INK)
        box = (149, top + 2, 231, top + 14)
        read = queue_ui.report.text_geometry(image, ocr, box, color)
        title = f"{index + 1}. {contract.ITEM_NAMES.get(queued, 'EMPTY SLOT')}"
        if read["text"] != title:
            raise VisionError(f"Original queued Retire row {index + 1} native and painted names differ: {read['text']}")
        identity = f"waiting-{index + 1}"
        if selected:
            focus.append(index + 1)
            rows.append(element(f"{identity}-highlight", "selection-highlight", title,
                                bounds(image, (143, top, 239, top + 14), CITY.SELECTED_TAB),
                                "painted-highlight", "queue-pane", selected=True))
        rows.append(element(identity, "text", read["text"], read["bounds"], "glyph-pixels", "queue-pane",
                            native_id=queued, selected=selected))
    if len(focus) != int(visible):
        raise VisionError("Original queued Retire does not show the expected queue-row focus")
    for name, box, ink in (
        ("change", (138, 712, 240, 735), (152, 717, 226, 734)),
        ("hurry", (138, 735, 240, 758), (152, 739, 226, 754)),
    ):
        label = SPECIAL.glyph(image, ocr, f"{name}-label", ink, SPECIAL.BLACK, name)
        if label["label"] != name.upper():
            raise VisionError("Original queued Retire city production button caption differs")
        rows.extend((
            element(name, "button", label["label"], bounds(image, box, spatial.CONTROL_FILL), "painted-control", "city"),
            label,
        ))
    return NAVAL.geometry.grouped(rows, "Measured original city and waiting queue", "city")


def picker_locations(image, ocr, state, controls):
    options = state["options"]
    focus = []
    rows = []
    title_colors = PICKER.TITLE_COLORS | {(218, 134, 119)}
    for i in range(20):
        option = options[i] if i < len(options) else None
        frame = NAVAL.native_cell_region(i)
        x, y, right, _ = frame
        name_box = (x + 3, y + 5, right - 2, y + 23)
        inks = title_colors.intersection(color for _, color in image.crop(name_box).getcolors())
        if len(inks) != int(option is not None):
            raise VisionError("Original queue native and painted option counts differ")
        highlighted = image.getpixel((x + 5, y + 2)) == PICKER.FOCUS_COLOR
        if highlighted:
            focus.append(i)
        identity = f"option-{i}"
        rows.append(NAVAL.element(identity, "option", option["label"].upper() if option else None,
                                  NAVAL.bounds(image, frame, PICKER.CARD_EDGE), "painted-frame", "queue-picker",
                                  native_id=option["native_id"] if option else None, occupied=option is not None,
                                  selected=highlighted))
        if option:
            color, = inks
            label = NAVAL.text(image, name_box, color, ocr).replace("COLONY POX", "COLONY POD")
            if label != option["label"].upper():
                raise VisionError(f"Original queue option differs from painted name: {label}")
            rows.append(NAVAL.element(f"{identity}-name", "text", label, NAVAL.bounds(image, name_box, inks),
                                      "glyph-pixels", identity))
        if highlighted and option:
            rows.append(NAVAL.element("focus-outline", "selection-highlight", option["label"].upper(),
                                      NAVAL.bounds(image, frame, {PICKER.FOCUS_COLOR}), "painted-highlight", "queue-picker"))
    if focus != ([] if state["selected_index"] == -1 else [state["selected_index"]]):
        raise VisionError("Original queue painted focus differs from native")
    for name, region in queue_ui.FOOTER:
        frame = NAVAL.bounds(image, region, spatial.CONTROL_FILL)
        if frame != controls[name]:
            raise VisionError(f"Original queue footer {name} differs from its native rectangle")
        x, y, right, bottom = frame
        label = SPECIAL.glyph(image, ocr, f"queue-{name}-label", (x + 4, y + 3, right - 4, bottom - 3), SPECIAL.BLACK,
                              f"queue-{name}")
        if label["label"] != name.upper():
            raise VisionError(f"Original queue footer label differs at {name}")
        rows.extend((
            NAVAL.element(f"queue-{name}", "button", label["label"], frame, "native-rect-and-paint", "queue-picker"),
            label,
        ))
    return NAVAL.geometry.grouped(rows, "Measured original queue picker and footer", "queue-picker")


def map_locations(image, ocr):
    color = (16, 228, 0)
    pixels = image.load()
    left, right = 425, 602
    for painted, group in groupby(range(195, 376), lambda y: any(pixels[x, y] == color for x in range(left, right))):
        if painted:
            rows = list(group)
            try:
                city = SPECIAL.glyph(image, ocr, "map-base", (left, rows[0], right, rows[-1] + 1), color, "map")
            except VisionError:
                continue
            if city["label"] == "GAIA'S LANDING":
                break
    else:
        raise VisionError("Original queued Retire has no painted Gaia's Landing map label")
    y = city["bounds"][3] + 1
    region = (left, y, right, y + 15)
    mask = retire.STOCK.label_mask(image, region, color, ocr)
    if mask is None:
        raise VisionError("Original queued Retire has no painted city project beneath the city label")
    values = [
        ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS))
        .strip("([{)]} ").replace("STOCKOILE", "STOCKPILE")
        for scale in (2, 3, 4)
    ]
    project = NAVAL.element("map-project", "text", consensus(values), NAVAL.bounds(image, region, {color}),
                            "glyph-pixels", "map")
    year = SPECIAL.glyph(image, ocr, "year", (784, 726, 901, 741), NAVAL.geometry.TEAL, "map")
    credits = SPECIAL.glyph(image, ocr, "credits", (784, 741, 898, 756), NAVAL.geometry.TEAL, "map")
    credits["label"] = credits["label"].replace("ENEROY:", "ENERGY:")
    unit = SPECIAL.glyph(image, ocr, "map-unit", (31, 638, 112, 655), NAVAL.geometry.GREEN, "map")
    return NAVAL.geometry.grouped([city, project, year, credits, unit], "Measured original queue outcome", "map")


def render_state(image, vision, step, state, native_geometry, button_bounds):
    if image.size != (1024, 768):
        raise VisionError("Original queued Retire requires the unscaled viewport")
    ocr = vision.vision
    if step.screen in ("city", "queue"):
        elements = queue_locations(image, ocr, state, step.screen == "queue")
        if step.screen == "queue":
            elements.extend(picker_locations(image, ocr, state["picker"], button_bounds))
    elif step.screen == "workshop":
        elements = retire.workshop_locations(image, ocr, state, native_geometry)
    elif step.screen == "dialog":
        elements = retire.retirement_dialog(image, ocr)
    else:
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        elements = map_locations(image, ocr)
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": elements}


def observe(driver, frame, vision, step, baseline):
    error = None
    previous = None
    deadline = time.monotonic() + 38
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            state, prototypes, buttons = native_state(driver, step.screen)
            unrelated = [row for row in prototypes if row["slot"] != 64]
            if baseline is not None and unrelated != baseline:
                raise ProtocolError("Original queued Retire changed other prototype rows")
            native_geometry = WORKSHOP.workshop_geometry.native_bounds(driver) if step.screen == "workshop" else None
            with vision.Image.open(frame) as source:
                locations = render_state(source.convert("RGB"), vision, step, state, native_geometry, buttons)
            point = {"action": step.action, "locations": locations, **state}
            contract.validate_native(point, step)
            contract.validate_paint(point, step)
        except (ProtocolError, VisionError, ValueError) as failure:
            error = failure
            previous = None
        else:
            if point == previous:
                return point, unrelated
            previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original queued Retire checkpoint {step.action} did not settle: {error}")


def capture(driver, observer, vision, directory):
    production = WORKSHOP.production
    source = production.creation.apply_source_fixture(driver)
    terrain = STARTUP.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    build = directory / "produce-laser"
    build.mkdir()
    production.capture(driver, observer, vision, build)
    trace = []
    baseline = None
    for step in contract.STEPS:
        if isinstance(step.control, str):
            STARTUP.base.raw_key(driver, step.control)
        elif step.control:
            driver.click(*step.control)
        point, unrelated = observe(driver, directory / f"{step.action}.png", vision, step, baseline)
        if baseline is None:
            baseline = unrelated
        trace.append(point)
        (directory / "queued-retire-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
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
    directory = Path(tempfile.mkdtemp(prefix="workshop-queued-retire-", dir=args.artifacts))
    print(f"Private original queued Retire artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, source, output = capture(driver, observer, vision, directory)
        if initial != fingerprint():
            raise ProtocolError("Original queued Retire observer changed during capture")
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
        print(f"Original queued Retire failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
