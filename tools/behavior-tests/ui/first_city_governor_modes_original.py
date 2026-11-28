#!/usr/bin/env python3
"""Record original first-city Governor colors, working mode and production."""

import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import re
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original as startup
from ui import first_city_locations_original as city
from ui import base_window_widget_tree_original as widget_tree
from ui import production_picker_locations_original as picker
from ui import spatial
from ui import workshop_production_original as production
from ui.save_load_locations_original import bounds, text
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "first-city-governor-modes.json"
ACTIVE = {(235, 92, 0), (228, 120, 24)}
INACTIVE = city.ORANGE_FACE
COLORS = {
    "governor-explore": ((177, 70, 293, 94), INACTIVE | ACTIVE),
    "governor-discover": ((292, 70, 407, 94), INACTIVE | ACTIVE),
    "governor-previous": ((406, 70, 429, 94), city.GOVERNOR_ARROW),
    "governor": ((428, 70, 596, 94), city.GOVERNOR_FACE),
    "governor-next": ((595, 70, 619, 94), city.GOVERNOR_ARROW),
    "governor-build": ((618, 70, 734, 94), INACTIVE | ACTIVE),
    "governor-conquer": ((733, 70, 849, 94), INACTIVE | ACTIVE),
}
MODE_SAMPLES = {"explore": (181, 75), "discover": (295, 75), "build": (621, 75), "conquer": (736, 75)}
BYTE_OFFSET = 59
TURN_COLOR = (68, 100, 160)
PROJECT_NAMES = {0: "COLONY POD", 1: "FORMERS", 2: "SCOUT PATROL"}
STEPS = (
    ("start-map", None, False, 0xC0, None, 1, None),
    ("city-open", "Return", True, 0xC0, None, 1, 7),
    ("main-off", [510, 83], True, 0x40, None, 1, 7),
    ("main-on", [510, 83], True, 0x80, None, 1, 7),
    ("select-explore", [235, 83], True, 0x81, "explore", 0, 15),
    ("select-discover", [345, 83], True, 0x82, "discover", 1, 7),
    ("select-build", [670, 83], True, 0x84, "build", 1, 7),
    ("select-conquer", [787, 83], True, 0x88, "conquer", 2, 0),
    ("disable-conquer", [510, 83], True, 0x08, None, 2, 0),
    ("return-map", "Escape", False, 0x08, None, 2, None),
)


def city_record(driver, native_base):
    memory = startup.NativeMemory(driver)
    try:
        address = memory.address(picker.anchors.BASES_ADDRESS + native_base["runtime_id"] * picker.anchors.BASE_RECORD_BYTES)
        governor = memory.read(address + BYTE_OFFSET, 1)[0]
        queue_size = memory.word(address + picker.QUEUE_SIZE_OFFSET, signed=True)
        modal = memory.image_word(picker.stock.MODAL_STATE, signed=True)
        return {"governor_byte": governor, "queue_size": queue_size, "modal_state": modal,
                "project_id": native_base["project_id"], "minerals": native_base["raw_minerals"]}
    finally:
        memory.close()


def painted(image, vision, names, mode, project, turns):
    render = production.read_render(image, "open-base", {"modal_state": 0, "workshop_open": False}, vision)
    if (render["base_name"], render["production"]) != ("GAIA'S LANDING", PROJECT_NAMES[project]):
        raise VisionError("original Governor production label disagrees with the native headline")
    readout = text(image, (28, 724, 113, 744), TURN_COLOR, vision.vision)
    match = re.fullmatch(r"TURNS: (\d+)", readout)
    if match is None or int(match[1]) != turns:
        raise VisionError("waiting for original Governor project estimate")
    highlighted = []
    for name, pixel in MODE_SAMPLES.items():
        color = image.getpixel(pixel)
        if color in ACTIVE:
            highlighted.append(name)
        elif color not in INACTIVE:
            raise VisionError("original Governor mode face has no verified color")
    if highlighted != ([mode] if mode else []):
        raise VisionError("waiting for original Governor mode highlight")
    output = {}
    for name, (scope, palette) in COLORS.items():
        rect = bounds(image, scope, palette)
        button = names[name]
        native = button["viewport_bounds"]
        inset = int(name not in ("governor-previous", "governor-next"))
        expected = [native[0] + inset, native[1] + inset, native[2] - inset, native[3] - inset]
        if rect != expected or not button["subtree_visible"]:
            raise VisionError(f"original Governor native and painted locations disagree for {name}")
        output[name] = {"native_bounds": native, "painted_bounds": rect}
    return {"controls": output, "highlighted_mode": mode, "production": render["production"],
            "project_glyph_bounds": bounds(image, (10, 637, 135, 654), {(53, 61, 115)}),
            "turns": turns, "turn_glyph_bounds": bounds(image, (28, 724, 113, 744), {TURN_COLOR})}


def observe(driver, frame, vision, step, expected_world):
    identity, action, city_open, governor, mode, project, turns = step
    previous = None
    last_error = "no screenshot"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        world = startup.native(driver)
        active = production.gaian_base(world)
        native = city_record(driver, active)
        if native != {"governor_byte": governor, "project_id": project, "minerals": 9, "queue_size": 0, "modal_state": 0}:
            previous = None
            last_error = f"original Governor state has not settled at {identity}"
            time.sleep(.25)
            continue
        if world != expected_world:
            raise ProtocolError("Governor changed an unrelated observed world field")
        try:
            _, nodes = widget_tree.native_tree(driver)
            if nodes[0]["local_visible"] != city_open:
                raise VisionError("original city visibility has not settled")
            with vision.Image.open(frame) as file:
                image = file.convert("RGB")
                if image.size != (1024, 768):
                    raise VisionError("original Governor capture used the wrong viewport")
                if city_open:
                    render = painted(image, vision, {node["id"]: node for node in nodes}, mode, project, turns)
                else:
                    vision.require_text(image, (16, 526, 105, 551), "MENU")
                    render = None
            point = {"id": identity, "action": action, "native_city": native, "paint": render}
            if point == previous:
                return point
            previous = point
            last_error = "original Governor paint has not settled"
        except VisionError as error:
            last_error = str(error)
            previous = None
        time.sleep(.25)
    raise ProtocolError(f"original Governor did not settle at {identity}: {last_error}")


def capture(driver, observer, vision, directory):
    terrain = startup.base.arid_map()
    maps = driver.work / "game/maps"
    for file in maps.iterdir():
        if file.is_file() and file.suffix.lower() == ".mp":
            file.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    world = startup.setup(driver, observer, vision, directory, 1)
    trace = []
    for step in STEPS:
        identity, action, _, _, _, project, _ = step
        if isinstance(action, str):
            startup.base.raw_key(driver, action)
        elif action:
            driver.click(*action)
        expected = deepcopy(world)
        production.gaian_base(expected)["project_id"] = project
        trace.append(observe(driver, directory / f"{identity}.png", vision, step, expected))
    return terrain, {"world": world, "trace": trace, "space": spatial.VIEWPORT_SPACE, "size": [1024, 768]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Governor case")
    case, = request["cases"]
    if case["input"]["actions"] != [step[1] for step in STEPS[1:]]:
        raise ProtocolError("original Governor inputs differ from the declared route")
    digest = hashlib.sha256(startup.fingerprint().encode("ascii") + production.fingerprint().encode("ascii"))
    for file in (Path(__file__), Path(city.__file__), Path(widget_tree.__file__), CASES):
        digest.update(file.read_bytes())
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="governor-", dir=args.artifacts))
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
