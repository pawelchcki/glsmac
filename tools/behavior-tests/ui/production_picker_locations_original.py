#!/usr/bin/env python3
"""Measure the first Gaian city's original production picker and focus changes."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import base_operations_locations_original as report
from state_trace import original, rendered_world_original as anchors
from ui import first_city_locations_original as city, native_widget_tree as widgets
from ui import spatial, workshop_trace_original as stock
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/choose-production-locations.json"
BASE_WINDOW = 0x006A7628
PICKER_WINDOW = 0x006A8044
PICKER_CLASS = 0x0066A250
SCROLL_CLASS = 0x00669D58
PICKER_OWNER = 0xA76C
PICKER_GRID = 0xA810
PICKER_FIRST_LIST = 0xA780
PICKER_LIST_BYTES = 48
PICKER_SCROLL = 0x7120
QUEUE_SIZE_OFFSET = 76
VIEWPORT = (1024, 768)
TITLE_COLORS = {(88, 140, 44), (232, 212, 140), (173, 196, 192)}
DETAIL_COLOR = (68, 133, 145)
CARD_EDGE = {(35, 59, 34), (73, 108, 61)}
FOCUS_COLOR = (255, 255, 255)
CARD_BACKGROUND = {(0, 0, 0), (13, 23, 36), (14, 34, 67), (27, 33, 31)}
FOOTER = (
    ("help", (304, 503, 407, 527)),
    ("workshop", (407, 503, 510, 527)),
    ("ok", (510, 503, 613, 527)),
    ("cancel", (613, 503, 718, 527)),
)


def fingerprint():
    digest = hashlib.sha256(stock.fingerprint().encode("ascii"))
    digest.update(anchors.fingerprint().encode("ascii"))
    digest.update(report.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, Path(city.__file__), Path(widgets.__file__), Path(spatial.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def native_option_list(memory, address, count):
    head, _, length = struct.unpack("<IIi", memory.read(address + 8, 12))
    if length != count or not 1 <= count <= 20:
        raise VisionError("Original production option list is incomplete")
    items = []
    visited = set()
    node = head
    for _ in range(count):
        if not node or node in visited:
            raise ProtocolError("Original production option list ended before its native count")
        visited.add(node)
        identifier, data, node = struct.unpack("<iII", memory.read(node + 4, 12))
        items.append((identifier, memory.text(memory.word(data + 4))))
    return items


def native_picker(driver, world):
    own, = [base for base in world["bases"] if base["owner"] == 1]
    memory = original.NativeMemory(driver)
    try:
        root = memory.address(PICKER_WINDOW)
        base_address = memory.address(anchors.BASES_ADDRESS + own["runtime_id"] * anchors.BASE_RECORD_BYTES)
        base = {"name": memory.text(base_address + anchors.BASE_NAME_OFFSET), "project_id": own["project_id"],
                "queue_size": memory.word(base_address + QUEUE_SIZE_OFFSET, signed=True)}
        if (base["project_id"], base["queue_size"]) != (1, 0):
            raise ProtocolError("Original production-picker fixture requires natural Formers and an empty queue")
        if memory.word(root) != memory.address(PICKER_CLASS):
            raise ProtocolError("Original production-picker native class changed")
        visible = bool(memory.word(root + widgets.WIN_VISIBLE) & 1)
        owner, current_base, selected, _, first_item = struct.unpack(
            "<iIiii", memory.read(root + PICKER_OWNER, 20),
        )
        modal = memory.image_word(stock.MODAL_STATE, signed=True)
        if modal != int(visible):
            raise VisionError("Original production-picker modal visibility has not settled")
        state = {"visible": visible, "modal_state": modal, "selected_index": selected}
        if visible:
            if memory.word(root + widgets.WIN_PARENT) != memory.address(BASE_WINDOW):
                raise ProtocolError("Original production-picker native parent changed")
            if owner != 1 or current_base != base_address:
                raise ProtocolError("Original production picker no longer points to the declared first city")
            columns, rows, count, width, height, _, _, capacity = struct.unpack(
                "<8i", memory.read(root + PICKER_GRID, 32),
            )
            if (columns, rows, count, width, height, first_item, capacity) != (5, 4, 5, 135, 108, 0, 20):
                raise VisionError("Original stock production picker has unexpected page geometry")
            if not 0 <= selected < count:
                raise VisionError("Original production picker has no active native selection")
            scroll = root + PICKER_SCROLL
            if memory.word(scroll) != memory.address(SCROLL_CLASS):
                raise ProtocolError("Original production picker scroll control type changed")
            scroll_visible = bool(memory.word(scroll + widgets.WIN_VISIBLE) & 1)
            if scroll_visible:
                raise VisionError("Original stock single-page picker unexpectedly shows scrolling")
            lists = [native_option_list(memory, root + PICKER_FIRST_LIST + index * PICKER_LIST_BYTES, count)
                     for index in range(3)]
            options = [
                {"native_id": identifier, "label": label, "details": [first, second]}
                for (identifier, label), (_, first), (_, second) in zip(*lists, strict=True)
            ]

            def identify(address, parent, index):
                if address == root:
                    return "production-picker", "production-picker"
                if parent == "production-picker" and 0 <= index < len(FOOTER):
                    return FOOTER[index][0], "button"
                return None

            tree = widgets.collect(memory, root, identify)
            if ([entry["id"] for entry in tree[1:]] != [name for name, _ in FOOTER]
                    or any(not entry["subtree_visible"] for entry in tree)):
                raise VisionError("Original stock production picker has unexpected visible native controls")
            state.update({
                "first_item": first_item, "item_count": count, "capacity": capacity,
                "columns": columns, "rows": rows, "cell_stride": [width, height],
                "scrollbar_visible": scroll_visible, "options": options,
                "local_bounds": tree[0]["local_bounds"],
                "button_local_bounds": {entry["id"]: entry["local_bounds"] for entry in tree[1:]},
            })
        return state, stock.read_prototypes(memory, 1), base
    finally:
        memory.close()


def painted_cards(image, options):
    cards = []
    focused = []
    for row in range(4):
        y = 68 + row * 108
        for column in range(5):
            x = 175 + column * 135
            index = row * 5 + column
            region = (x, y, x + 134, y + 107)
            bounds = spatial.measure_bounds(image, region, lambda pixel: pixel in CARD_EDGE)
            headline = (x + 2, y + 5, x + 133, y + 23)
            occupied = any(pixel in TITLE_COLORS for pixel in image.crop(headline).getdata())
            if occupied != (index < len(options)):
                raise VisionError("Original native option count disagrees with painted production cards")
            card = {"index": index, "bounds": bounds, "option": None, "focus_outline": None}
            if occupied:
                card["option"] = {
                    **options[index],
                    "label_bounds": spatial.measure_bounds(image, headline, lambda pixel: pixel in TITLE_COLORS),
                    "icon_bounds": spatial.measure_bounds(
                        image, (x + 8, y + 23, x + 126, y + 81), lambda pixel: pixel not in CARD_BACKGROUND,
                    ),
                    "detail_bounds": [
                        spatial.measure_bounds(image, (x + 2, top, x + 132, bottom),
                                               lambda pixel: pixel == DETAIL_COLOR)
                        for top, bottom in ((y + 81, y + 94), (y + 94, y + 105))
                    ],
                }
            if image.getpixel((x + 5, y + 2)) == FOCUS_COLOR:
                card["focus_outline"] = spatial.measure_bounds(image, region, lambda pixel: pixel == FOCUS_COLOR)
                focused.append(index)
            cards.append(card)
    return cards, focused


def painted_picker(image, ocr, state):
    cards, focused = painted_cards(image, state["options"])
    if focused != [state["selected_index"]]:
        raise VisionError("Original production picker focus disagrees with painted card outline")
    buttons = []
    for identifier, region in FOOTER:
        bounds = spatial.measure_bounds(image, region, lambda pixel: pixel in spatial.CONTROL_FILL)
        left, top, right, bottom = bounds
        label = report.text_geometry(image, ocr, (left + 4, top + 3, right - 4, bottom - 3), (0, 0, 0))
        if label["text"] != identifier.upper():
            raise VisionError("Original production-picker footer label did not match its live control")
        buttons.append({"id": identifier, "bounds": bounds, "label": label})
    return {
        "cards": cards,
        "grid_bounds": spatial.measure_bounds(image, (175, 68, 850, 500), lambda pixel: pixel in CARD_EDGE),
        "footer_bounds": spatial.measure_bounds(image, (301, 501, 720, 530),
                                               lambda pixel: pixel == city.OUTLINE),
        "buttons": buttons,
    }


def observe(driver, vision, frame, step, baseline):
    previous, error = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        actual = original.native(driver)
        if actual != baseline:
            raise ProtocolError("Original production-picker inputs changed the observed all-player world")
        try:
            state, prototypes, base = native_picker(driver, actual)
            if state["visible"] != (step["view"] == "picker"):
                raise VisionError("Original production-picker visibility has not settled")
            if step.get("focus_index", state["selected_index"]) != state["selected_index"]:
                raise VisionError("Original production-picker focus has not settled")
            with vision.Image.open(frame) as screenshot:
                image = screenshot.convert("RGB")
            if image.size != VIEWPORT:
                raise ProtocolError("Original production picker requires the declared viewport")
            layout = None
            if step["view"] == "picker":
                painted = painted_picker(image, vision.vision, state)
            elif step["view"] == "city":
                layout = city.city_elements(image, vision.vision, base["name"])
                painted = {key: layout["elements"][key]["bounds"]
                           for key in ("city-name", "production-pane", "change-production")}
            else:
                vision.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
                painted = None
            current = (state, {"id": step["id"], "view": step["view"], "paint": painted},
                       layout, prototypes, base)
            if current == previous:
                return current
            previous = current
        except VisionError as failure:
            previous, error = None, failure
        time.sleep(.30)
    raise ProtocolError(f"Original production-picker checkpoint did not settle at {frame}: {error}")


def capture(args, case, directory):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        maps = driver.work / "game/maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        world = original.setup(driver, observer, vision, directory, case["input"]["seed"])
        if (world["turn"] != 1 or len(world["players"]) != 7 or len(world["bases"]) != 7 or len(world["units"]) != 7
                or {base["owner"] for base in world["bases"]} != set(range(1, 8))
                or {unit["owner"] for unit in world["units"]} != set(range(1, 8))):
            raise ProtocolError("Original production-picker requires all seven first-city factions")
        trace = []
        prototypes, base, city_layout = None, None, None
        for step in case["input"]["steps"]:
            action = step.get("input")
            if isinstance(action, list):
                driver.click(*action)
            elif action is not None:
                original.base.raw_key(driver, action)
            native, rendered, layout, designs, home = observe(
                driver, vision, directory / f"{step['id']}.png", step, world,
            )
            if prototypes is None:
                prototypes, base = designs, home
            if prototypes != designs or base != home:
                raise ProtocolError("Original production-picker changed prototype or native home-base fields")
            if layout is not None:
                if city_layout is None:
                    city_layout = layout
                elif step["id"] == "cancel" and layout != city_layout:
                    raise ProtocolError("Original Cancel did not restore the same visible city layout")
                elif any(city_layout["elements"][key]["bounds"] != bounds
                         for key, bounds in rendered["paint"].items()):
                    raise ProtocolError("Original picker dismissal changed the observed city anchors")
            trace.append(dict(rendered, native=native))
            (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        output = {"space": spatial.VIEWPORT_SPACE, "size": list(VIEWPORT), "world": world,
                  "prototypes": prototypes, "base": base, "city_layout": city_layout, "trace": trace}
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original production-picker location input")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="choose-production-", dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError("Original production-picker recorder changed while recording")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original production-picker capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
