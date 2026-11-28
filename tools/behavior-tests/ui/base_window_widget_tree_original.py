#!/usr/bin/env python3
"""Trace original first-city child locations and the picker registration lifecycle."""

import argparse
import hashlib
from pathlib import Path
import struct
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original as startup
from ui import first_city_locations_original as city
from ui import map_widget_tree_original as map_windows
from ui import native_widget_tree as registry
from ui import production_picker_locations_original as picker
from ui import spatial
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "base-window-widget-tree.json"
BASE_CLASS = 0x0066A40C
BUTTON_CLASS = 0x00669754
COMPANION_CLASS = 0x0066FC50
BUTTONS = {
    0x1C4FC: "hidden-city-button",
    0x126D4: "governor-conquer",
    0x11B88: "governor-build",
    0x1AE64: "governor-next",
    0x13220: "governor",
    0x1A318: "governor-previous",
    0x1103C: "governor-discover",
    0x104F0: "governor-explore",
    0x15404: "psych-tab",
    0x13D6C: "support-tab",
    0x148B8: "resource-tab",
    0x0E30C: "rename",
    0x0D7C0: "ok",
}
FOOTERS = {0x4E0C: "help", 0x42C0: "workshop", 0x2C28: "ok", 0x1590: "cancel"}
STEPS = (
    ("start-map", None, False, False, 14),
    ("city-open", "Return", True, False, 14),
    ("picker-open", [189, 722], True, True, 20),
    ("picker-canceled", "Escape", True, False, 19),
    ("city-closed", "Escape", False, False, 19),
)


def native_tree(driver):
    memory = startup.NativeMemory(driver)
    try:
        root = memory.address(picker.BASE_WINDOW)
        parent = memory.address(map_windows.MAP_ROOT)
        picker_window = memory.address(picker.PICKER_WINDOW)
        if (memory.word(root), memory.word(root + registry.WIN_PARENT)) != (memory.address(BASE_CLASS), parent):
            raise ProtocolError("original city window has an unexpected class or map owner")
        if memory.word(parent) != memory.address(map_windows.MAP_ROOT_CLASS):
            raise ProtocolError("original city map owner has an unexpected class")
        if struct.unpack("<ii", memory.read(parent + registry.WIN_RECT, 8)) != (0, 0):
            raise ProtocolError("original city map owner needs an unaccounted viewport translation")
        count = memory.word(parent + registry.WIN_CHILD_COUNT)
        if not 0 < count <= registry.WIN_CHILD_CAPACITY:
            raise ProtocolError("original city map owner has an invalid child count")
        slots = [index for index in range(count)
                 if memory.word(parent + registry.WIN_CHILDREN + index * 4) == root]
        if len(slots) != 1:
            raise ProtocolError("original city is not uniquely registered under its map owner")

        def identify(address, parent_name, index):
            if address == root:
                return "city", "base-window"
            native_class = memory.word(address)
            offset = address - root
            if parent_name == "city" and offset in BUTTONS and native_class == memory.address(BUTTON_CLASS):
                return BUTTONS[offset], "flat-button"
            if (parent_name == "city" and address == picker_window and
                    native_class == memory.address(picker.PICKER_CLASS)):
                return "production-picker", "production-window"
            if parent_name == "city" and native_class == memory.address(COMPANION_CLASS):
                return "picker-companion", "native-win"
            if parent_name == "production-picker" and offset in FOOTERS and native_class == memory.address(BUTTON_CLASS):
                return f"picker/{FOOTERS[offset]}", "flat-button"
            raise ProtocolError(f"unclassified original city registration at index {index}")

        return slots[0], registry.collect(memory, root, identify)
    finally:
        memory.close()


def paints(path, vision, state, base, root_visible, picker_open):
    with vision.Image.open(path) as source:
        image = source.convert("RGB")
        if image.size != (1024, 768):
            raise VisionError("original city registry requires unscaled viewport")
        ocr = vision.vision
        if picker_open:
            return {f"picker/{button['id']}": button["bounds"]
                    for button in picker.painted_picker(image, ocr, state)["buttons"]}
        if root_visible:
            elements = city.city_elements(image, ocr, base["name"])["elements"]
            return {name: elements[name]["bounds"] for name in BUTTONS.values() if name != "hidden-city-button"}
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        return {}


def observe(driver, vision, frame, step, world):
    identity, action, city_open, picker_open, expected_count = step
    previous = None
    deadline = time.monotonic() + 30
    last_error = "no screenshot"
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        if startup.native(driver) != world:
            raise ProtocolError("original observed all-player world changed during city registry capture")
        try:
            slot, nodes = native_tree(driver)
            state, _, base = picker.native_picker(driver, world)
            if (len(nodes), nodes[0]["local_visible"], state["visible"]) != (expected_count, city_open, picker_open):
                raise VisionError("original city registry membership or visibility has not settled")
            paint = paints(frame, vision, state, base, city_open, picker_open)
            named = {entry["id"]: entry for entry in nodes}
            for name, box in paint.items():
                entry = named[name]
                bounds = entry["viewport_bounds"]
                if name.startswith("governor") and name not in ("governor-next", "governor-previous"):
                    bounds = [bounds[0] + 1, bounds[1] + 1, bounds[2] - 1, bounds[3] - 1]
                if not entry["subtree_visible"] or box != bounds:
                    raise VisionError(f"original native and painted bounds differ for {name}")
            point = {"id": identity, "action": action, "map_owner_slot": slot, "production": base,
                     "picker_visible": state["visible"], "modal_state": state["modal_state"],
                     "nodes": nodes, "paint": paint}
            if point == previous:
                return point
            previous = point
            last_error = "native and painted city observations have not settled"
        except VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(.25)
    raise ProtocolError(f"original city registry did not settle at {identity}: {last_error}")


def capture(driver, observer, vision, directory):
    terrain = startup.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    world = startup.setup(driver, observer, vision, directory, 1)
    trace = []
    for step in STEPS:
        identity, action, *_ = step
        if isinstance(action, str):
            startup.base.raw_key(driver, action)
        elif action:
            driver.click(*action)
        trace.append(observe(driver, vision, directory / f"{identity}.png", step, world))
    return terrain, {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": trace, "world": world}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original city registry case")
    case, = request["cases"]
    if case["input"]["actions"] != [step[1] for step in STEPS[1:]]:
        raise ProtocolError("original city registry flow does not match the declared inputs")
    digest = hashlib.sha256(startup.fingerprint().encode("ascii") + picker.fingerprint().encode("ascii"))
    for file in (Path(__file__), Path(city.__file__), Path(registry.__file__), Path(map_windows.__file__), CASES):
        digest.update(file.read_bytes())
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="city-registry-", dir=args.artifacts))
    observer = startup.base.FactionVision()
    vision = startup.transport.base.ContextVision()
    driver = None
    try:
        driver = startup.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, output = capture(driver, observer, vision, directory)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=digest.hexdigest(),
                        map_sha256=hashlib.sha256(terrain).hexdigest(), ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
