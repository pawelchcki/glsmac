#!/usr/bin/env python3
"""Observe original production queue edits and their native and painted locations."""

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
from ui import production_picker_locations_original as picker, spatial
from ui import workshop_trace_original as stock
from ui.vision import VisionError


CASES = Path(__file__).resolve().parent / "cases/production-queue-locations.json"
FOOTER = tuple((name, (201 + index * 103, 503, 304 + index * 103, 527))
               for index, name in enumerate(("help", "ok", "replace", "insert", "delete", "cancel")))
QUEUE_ITEM_COUNT = 10
QUEUED_ITEM_NAMES = {2: "SCOUT PATROL", 0: "COLONY POD"}
FILLED_INK = (59, 111, 128)
EMPTY_INK = (36, 91, 110)
BLACK = (0, 0, 0)


class QueueMemory(original.NativeMemory):
    def text(self, address):
        # Option labels can end just before a mapping boundary after the picker reopens.
        length = next((min(128, end - address) for start, end, flags in self.mappings
                       if start <= address < end and "r" in flags and "w" in flags), 0)
        if not length:
            raise ProtocolError("Original queue text pointer is outside owned writable data")
        return stock.read_name(self.read(address, length))


def fingerprint():
    digest = hashlib.sha256(picker.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def picker_state(memory, base_address):
    root = memory.address(picker.PICKER_WINDOW)
    if memory.word(root) != memory.address(picker.PICKER_CLASS):
        raise ProtocolError("Original production picker has an unexpected native window class")
    visible = bool(memory.word(root + widgets.WIN_VISIBLE) & 1)
    modal = memory.image_word(stock.MODAL_STATE, signed=True)
    owner, current_base, selected, _, first = struct.unpack(
        "<iIiii", memory.read(root + picker.PICKER_OWNER, 20),
    )
    if modal != int(visible):
        raise VisionError("Original queue modal state has not settled")
    state = {"visible": visible, "modal_state": modal, "selected_index": selected}
    if not visible:
        return state
    parent = memory.word(root + widgets.WIN_PARENT)
    if (owner, current_base, parent) != (1, base_address, memory.address(picker.BASE_WINDOW)):
        raise ProtocolError("Original queue picker is linked to an unexpected city or parent")
    columns, rows, count, width, height, _, _, capacity = struct.unpack(
        "<8i", memory.read(root + picker.PICKER_GRID, 32),
    )
    if (columns, rows, count, width, height, first, capacity) != (5, 4, 5, 135, 108, 0, 20):
        raise VisionError("Original queue picker has an unexpected stock option grid")
    if not 0 <= selected < count:
        raise VisionError("Original queue picker option focus has not settled")
    scroll = root + picker.PICKER_SCROLL
    if memory.word(scroll) != memory.address(picker.SCROLL_CLASS):
        raise ProtocolError("Original queue picker scrollbar class changed")
    if memory.word(scroll + widgets.WIN_VISIBLE) & 1:
        raise VisionError("Original queue option grid spans an unexpected second page")
    lists = [picker.native_option_list(memory, root + picker.PICKER_FIRST_LIST + n * picker.PICKER_LIST_BYTES, count)
             for n in range(3)]

    def identify(address, parent, index):
        if address == root:
            return "production-queue-picker", "production-picker"
        return None

    tree = widgets.collect(memory, root, identify)
    controls = [entry for entry in tree[1:] if entry["parent"] == "production-queue-picker"]
    if len(controls) != len(FOOTER) or len(tree) != 1 + len(controls) or any(
        not entry["subtree_visible"] for entry in tree
    ):
        raise VisionError("Original queue picker does not register the six active footer controls")
    ordered = sorted(controls, key=lambda entry: entry["local_bounds"][0])
    if len({entry["local_bounds"][0] for entry in ordered}) != len(FOOTER):
        raise VisionError("Original queue picker native footer rectangles overlap by origin")
    state.update({
        "options": [{"native_id": identifier, "label": label, "details": [one, two]}
                    for (identifier, label), (_, one), (_, two) in zip(*lists, strict=True)],
        "local_bounds": tree[0]["local_bounds"],
        "button_local_bounds": {name: entry["local_bounds"] for (name, _), entry in zip(FOOTER, ordered, strict=True)},
        "button_registry_indices": {name: entry["registry_index"]
                                    for (name, _), entry in zip(FOOTER, ordered, strict=True)},
    })
    return state


def native_state(driver, world):
    memory = QueueMemory(driver)
    try:
        records = {}
        for base in world["bases"]:
            address = memory.address(anchors.BASES_ADDRESS + base["runtime_id"] * anchors.BASE_RECORD_BYTES)
            size, *words = struct.unpack(
                f"<{1 + QUEUE_ITEM_COUNT}i",
                memory.read(address + picker.QUEUE_SIZE_OFFSET, (1 + QUEUE_ITEM_COUNT) * 4),
            )
            if not 0 <= size < QUEUE_ITEM_COUNT or words[0] != base["project_id"]:
                raise ProtocolError("Original base queue is inconsistent with its current active project")
            records[base["owner"]] = {"base_id": base["runtime_id"], "size": size, "current_project": words[0],
                                      "waiting": words[1:1 + size], "unused_words": words[1 + size:]}
        home = records.pop(1)
        address = memory.address(anchors.BASES_ADDRESS + home["base_id"] * anchors.BASE_RECORD_BYTES)
        name = memory.text(address + anchors.BASE_NAME_OFFSET)
        return name, home, records, stock.read_prototypes(memory, 1), picker_state(memory, address)
    finally:
        memory.close()


def queue_paint(image, ocr, waiting, visible):
    paint = {}
    city.paint(paint, image, "queue-pane", (139, 570, 242, 713), {city.OUTLINE, city.INSET}, "painted-frame")
    city.paint(paint, image, "queue", (140, 571, 240, 596), spatial.CONTROL_FILL, "painted-control")
    city.paint(paint, image, "queue-label", (151, 578, 226, 593), {BLACK}, "glyphs")
    rows, focus = [], []
    for index, top in enumerate(range(598, 710, 14)):
        filled = index < len(waiting)
        native_id = waiting[index] if filled else None
        title = QUEUED_ITEM_NAMES[native_id] if filled else "EMPTY SLOT"
        selected = image.getpixel((150, top)) in city.SELECTED_TAB
        color = BLACK if selected else (FILLED_INK if filled else EMPTY_INK)
        label = report.text_geometry(image, ocr, (149, top + 2, 231, top + 14), color)
        if label["text"] != f"{index + 1}. {title}":
            raise VisionError(f"Original queue row {index + 1} disagrees with its native item: {label['text']}")
        highlight = None
        if selected:
            highlight = spatial.measure_bounds(image, (143, top, 239, top + 14),
                                               lambda pixel: pixel in city.SELECTED_TAB)
            focus.append(index + 1)
        rows.append({"slot": index + 1, "native_id": native_id, "label": label, "highlight_bounds": highlight})
    if len(focus) != int(visible):
        raise VisionError("Original queue row highlight and queue-picker visibility disagree")
    return dict(paint, rows=rows, focused_slot=focus[0] if focus else None)


def picker_paint(image, ocr, state):
    cards, focused = picker.painted_cards(image, state["options"])
    if focused != [state["selected_index"]]:
        raise VisionError("Original queue picker card focus disagrees with its native index")
    buttons = []
    for name, region in FOOTER:
        bounds = spatial.measure_bounds(image, region, lambda pixel: pixel in spatial.CONTROL_FILL)
        native_bounds = widgets.viewport_bounds(state["button_local_bounds"][name], (149, 65))
        if bounds != native_bounds:
            raise VisionError(f"Original queue {name} paint {bounds} differs from native rectangle {native_bounds}")
        left, top, right, bottom = bounds
        label = report.text_geometry(image, ocr, (left + 4, top + 3, right - 4, bottom - 3), BLACK)
        if label["text"] != name.upper():
            raise VisionError(f"Original queue picker {name} footer label has not settled")
        buttons.append({"id": name, "bounds": bounds, "label": label})
    return {"card_focus_outline": cards[focused[0]]["focus_outline"], "buttons": buttons,
            "footer_bounds": spatial.measure_bounds(image, (198, 501, 824, 530),
                                                   lambda pixel: pixel == city.OUTLINE)}


def observe(driver, context, frame, step, world, guards):
    previous, error = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        if original.native(driver) != world:
            raise ProtocolError("Original queue inputs changed the observed all-player world or active project")
        try:
            name, home, rivals, designs, native = native_state(driver, world)
            if (name, rivals, designs) != guards:
                raise ProtocolError("Original queue inputs changed the city identity, rival queues, or prototypes")
            visible = step["view"] == "queue"
            if native["visible"] != visible:
                raise VisionError("Original queue picker visibility has not settled")
            with context.Image.open(frame) as screenshot:
                image = screenshot.convert("RGB")
            if image.size != picker.VIEWPORT:
                raise ProtocolError("Original production queue requires the declared viewport")
            painted_city, painted_picker = None, None
            if step["view"] == "map":
                context.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
            else:
                city_title = city.hud.text(image, (396, 585, 633, 618), city.TITLE, context.vision)
                if city_title.replace("’", chr(39)) != name.upper():
                    raise VisionError("Original production queue city title has not settled")
                painted_city = queue_paint(image, context.vision, home["waiting"], visible)
            if visible:
                painted_picker = picker_paint(image, context.vision, native)
            point = {"id": step["id"], "view": step["view"], "queue": home, "picker_native": native,
                     "queue_paint": painted_city, "picker_paint": painted_picker}
            if point == previous:
                return point
            previous = point
        except VisionError as failure:
            previous, error = None, failure
        time.sleep(.30)
    raise ProtocolError(f"Original production-queue checkpoint did not settle at {frame}: {error}")


def capture(args, case, directory):
    observer = original.base.FactionVision()
    context = original.transport.base.ContextVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        maps = driver.work / "game/maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        world = original.setup(driver, observer, context, directory, case["input"]["seed"])
        factions = list(range(1, 8))
        if (world["turn"] != 1 or sorted(player["id"] for player in world["players"]) != factions
                or any(sorted(actor["owner"] for actor in world[field]) != factions for field in ("bases", "units"))):
            raise ProtocolError("Original production queue requires all seven first-city factions at MY2101")
        name, initial, rivals, designs, _ = native_state(driver, world)
        if initial["size"] or initial["current_project"] != 1 or any(queue["size"] for queue in rivals.values()):
            raise ProtocolError("Original production queue requires active Formers and seven empty waiting queues")
        guards = (name, rivals, designs)
        trace = []
        for step in case["input"]["steps"]:
            action = step.get("input")
            if isinstance(action, list):
                driver.click(*action)
            elif action is not None:
                original.base.raw_key(driver, action)
            trace.append(observe(driver, context, directory / f"{step['id']}.png", step, world, guards))
            (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        output = {"space": spatial.VIEWPORT_SPACE, "size": list(picker.VIEWPORT), "world": world,
                  "base_name": name, "prototypes": designs,
                  "rival_queues": [dict(queue, owner=owner) for owner, queue in sorted(rivals.items())], "trace": trace}
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=context.vision.version, ocr_model_sha256=context.vision.model_sha256)
        return metadata, output
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        context.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original production-queue location input")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="production-queue-", dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError("Original production-queue recorder changed while recording")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original production-queue capture failed: {error}", file=sys.stderr)
        raise
