#!/usr/bin/env python3
"""Trace original Game and Map Preferences on a physical 800×600 display."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import audio_visual_locations_original as preferences
from ui import crossfire_audio_visual_viewport_original as paint
from ui import crossfire_datalinks_viewport_original as setup
from ui import crossfire_menu_viewport_original as small
from ui import original_audio_monitor as sink
from ui import preferences_widget_tree_original as registry
from ui import spatial
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-game-map-preferences.json"
CONTRACT = "ui.crossfire_game_map_preferences.v1"
SIZE = (800, 600)
GAME_PREFERENCES = 0x009A6490
MORE_PREFERENCES = 0x009A6494
PAUSE_AT_END_MASK = 0x1
BASE_NAMES_MASK = 0x2000
PAUSE = "PAUSE AT END OF TURN."
BASE_NAMES = "SHOW BASE NAMES."
PAGES = {
    "game": ("PREFERENCES", "basic-checkbox-list", PAUSE),
    "map": ("MAP PREFERENCES", "map-checkbox-list", BASE_NAMES),
}
MAP_LABELS = (
    ("base_label", (372, 226, 488, 247), "GAIA'S LANDING"),
    ("production_label", (373, 246, 487, 262), "(GOV: FORMERS)"),
)
MAP_LABEL_COLOR = {(16, 228, 0)}


def fingerprint():
    digest = sha256(paint.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def read_state(driver):
    memory = original.NativeMemory(driver)
    try:
        opened = bool(memory.image_word(preferences.PREF_WINDOW + preferences.WIN_VISIBLE) & 1)
        committed = {
            "pause_at_end": bool(memory.image_word(GAME_PREFERENCES) & PAUSE_AT_END_MASK),
            "show_base_names": bool(memory.image_word(MORE_PREFERENCES) & BASE_NAMES_MASK),
        }
        if not opened:
            return committed, None
        modal, nodes = registry.read_tree(driver)
        if modal != 1:
            raise VisionError("original Game/Map Preferences modal is still opening")
        shown = {node["id"]: node for node in nodes if node["subtree_visible"]}
        shown_lists = [identity for identity in registry.contract.CHECKBOX_LISTS if identity in shown]
        if len(shown_lists) != 1:
            raise VisionError("original Game/Map Preferences does not have one visible checkbox list")
        offsets = {identity: offset for offset, identity in registry.member_roles().items()}
        root = memory.address(preferences.PREF_WINDOW)
        labels = registry.contract.TAB_LABELS | registry.contract.ACTION_LABELS
        if set(shown) != {"preferences", shown_lists[0], *labels.values()}:
            raise VisionError("original Game/Map Preferences has a different visible control set")
        buttons = {}
        for label, identity in labels.items():
            value = memory.word(root + offsets[identity] + 0xA18)
            if value not in (0, 1):
                raise ProtocolError("original Game/Map native button selection is invalid")
            buttons[label] = {"native_bounds": shown[identity]["viewport_bounds"], "selected": bool(value)}
        return committed, {
            "native_window_bounds": shown["preferences"]["viewport_bounds"],
            "native_checkbox_bounds": shown[shown_lists[0]]["viewport_bounds"],
            "checkbox_list_id": shown_lists[0],
            "buttons": buttons,
        }
    finally:
        memory.close()


def rows(image, vision, bounds):
    pixels = image.load()
    left, top, right, _ = bounds
    label_start = left + 22
    result = []
    for y1, y2 in preferences.bands(range(top, 330),
                                    lambda y: any(pixels[x, y] == preferences.TEXT for x in range(label_start, right))):
        search = (label_start, y1, right, y2)
        center = (y1 + y2 - 1) // 2
        box = (left, center - 10, left + 19, center + 11)
        glyph = setup.text(image, vision, search, {preferences.TEXT})
        result.append({"label": glyph["label"], "label_glyphs": glyph["bounds"],
                       "checkbox_paint": paint.measure(image, box, preferences.CHECKBOX_PAINT),
                       "checked": paint.checked_pixels(image, left, center)})
    if len(result) != 8 or len({row["label"] for row in result}) != len(result):
        raise VisionError("original Game/Map Preferences did not paint eight distinct rows")
    return result


def read_panel(image, vision, native, page, expected):
    title, list_id, option = PAGES[page]
    if native["checkbox_list_id"] != list_id:
        raise VisionError(f"original {title} list has not mounted")
    buttons = {label: paint.button(image, vision, control, label) for label, control in native["buttons"].items()}
    selected = [label for label in preferences.contract.TABS if buttons[label]["selected"]]
    if selected != [title]:
        raise VisionError(f"original {title} native and painted tab did not settle")
    controls = rows(image, vision, native["native_checkbox_bounds"])
    if [row["checked"] for row in controls if row["label"] == option] != [expected]:
        raise VisionError(f"original {option} checkbox was not painted in the expected state")
    return {**native, "active_tab": title, "buttons": buttons, "rows": controls,
            "top_frame": paint.measure(image, (65, 0, 781, 6), paint.FRAME_EDGE)}


def read_map(image, vision, names_visible):
    controls = setup.read_map(image, vision)
    labels = {}
    for identity, region, expected in MAP_LABELS:
        if names_visible:
            labels[identity] = setup.text(image, vision, region, MAP_LABEL_COLOR, expected)
        else:
            if any(pixel in MAP_LABEL_COLOR for pixel in image.crop(region).getdata()):
                raise VisionError("original map still paints a base label after committing Show Base Names off")
            labels[identity] = None
    return {"controls": controls, **labels}


def observe(driver, image, vision, step):
    committed, native = read_state(driver)
    page = step.get("page")
    if (native is not None) != (page is not None):
        raise VisionError("original Game/Map Preferences open or closed state has not settled")
    if page is not None:
        return {"committed": committed, "panel": read_panel(image, vision, native, page, step["checked"])}
    return {"committed": committed, "panel": None, "map": read_map(image, vision, committed["show_base_names"])}


def perform(driver, action, previous):
    if action == "open":
        original.base.raw_key(driver, "ctrl+p")
        return
    if action == "escape":
        driver.key("Escape")
        return
    panel = previous["panel"]
    if action in ("toggle-pause", "toggle-names"):
        target = PAUSE if action == "toggle-pause" else BASE_NAMES
        match, = [row for row in panel["rows"] if row["label"] == target]
        bounds = match["checkbox_paint"]
    else:
        buttons = {"game-tab": "PREFERENCES", "map-tab": "MAP PREFERENCES", "cancel": "CANCEL", "ok": "OK"}
        bounds = panel["buttons"][buttons[action]]["painted_bounds"]
    setup.click(driver, bounds)


def capture(args, case, folder):
    specification = case["input"]
    if specification["viewport"] != list(SIZE):
        raise ProtocolError("original Game/Map Preferences requires a physical 800×600 display")
    expected_world, _ = setup.baselines()
    with ExitStack() as close:
        environment = close.enter_context(sink.private_sink(folder))
        driver = small.start_small(args, folder)
        close.callback(driver.close)
        driver.env["PULSE_SERVER"] = environment["PULSE_SERVER"]
        driver.env["PULSE_SINK"] = sink.SINK
        vision = MenuVision()
        close.callback(vision.close)
        desktop = small.device(driver)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        small.launch_original(driver, specification["video_mode"])
        setup.start_world(driver, vision, folder, specification["seed"])
        trace = []
        world = None
        for step in specification["steps"]:
            if action := step.get("action"):
                perform(driver, action, trace[-1])
            identity = step["id"]
            point = setup.settle(driver, vision, folder / f"{identity}.png",
                                 lambda image: observe(driver, image, vision, step))
            current = original.native(driver)
            if current != expected_world:
                raise ProtocolError(f"original Game/Map Preferences changes the observed world at {identity}")
            if world is None:
                world = current
            trace.append({"id": identity, **point})
        if small.device(driver) != desktop:
            raise ProtocolError("the original Game/Map Preferences display changed")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                        map_sha256=sha256(terrain).hexdigest(), ocr_version=vision.version,
                        ocr_model_sha256=vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "desktop": desktop,
                      "audio_route": "private-null-sink", "world": world, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original 800px Game/Map Preferences case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-game-map-800-", dir=args.artifacts))
    print(f"Private original 800px Game/Map Preferences captures: {folder}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, folder)
    if fingerprint() != initial or metadata["adapter_sha256"] != initial:
        raise ProtocolError("original Game/Map Preferences recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px Game/Map Preferences failed: {error}")
