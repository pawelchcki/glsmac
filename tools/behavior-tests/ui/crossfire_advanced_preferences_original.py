#!/usr/bin/env python3
"""Observe the original Advanced, Warning and Automation tabs at 800×600."""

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
from ui import crossfire_game_map_preferences_original as previous
from ui import crossfire_menu_viewport_original as small
from ui import original_audio_monitor as sink
from ui import preferences_widget_tree_original as registry
from ui import spatial
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-advanced-preferences.json"
CONTRACT = "ui.crossfire_advanced_preferences.v1"
SIZE = (800, 600)
GAME_WARNINGS = 0x009A6498
NEW_FACILITY_MASK = 0x1
NEW_FACILITY = "STOP FOR NEW FACILITIES BUILT."
PAGES = {
    "game": ("PREFERENCES", "basic-checkbox-list", 8, None),
    "advanced": ("ADV. PREFERENCES", "advanced-checkbox-list", 12, None),
    "warning": ("WARNING PREFERENCES", "warning-checkbox-list", 13, "MORE"),
    "warning-continuation": ("WARNING PREFERENCES", "warning-continuation-checkbox-list", 4, "BACK"),
    "automation": ("AUTOMATION PREFERENCES", "automation-checkbox-list", 14, None),
}
# The tiny original Automation font makes these particular glyphs ambiguous to
# OCR. The normalized words are legible in the original inspected crop.
AUTOMATION_GLYPHS = {
    "AUTOMATED FORMERS CAN RAISEAOWER TERRAIN.": "AUTOMATED FORMERS CAN RAISE/LOWER TERRAIN.",
    "AUTOMATED FORMERS CAN RAISE/OWER TERRAIN.": "AUTOMATED FORMERS CAN RAISE/LOWER TERRAIN.",
    "GANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ PACT.": "CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ PACT.",
    "GANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ TREATY.": "CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ TREATY.",
    "GANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ TRUCE.": "CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ TRUCE.",
    "GANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ VENDETTA.": "CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ VENDETTA.",
    "DO NOT CANCEL FOR UNITS OF DIFFERENT CLASS (LAND/SEA/AIR}.": "DO NOT CANCEL FOR UNITS OF DIFFERENT CLASS (LAND/SEA/AIR).",
    "WAKE PASSENGERS WHEN FRANSPORT REACHES LAND.": "WAKE PASSENGERS WHEN TRANSPORT REACHES LAND.",
}


def fingerprint():
    digest = sha256(previous.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def registration(node):
    return {key: node[key] for key in ("id", "kind", "parent", "registry_index")}


def read_native(driver, page):
    memory = original.NativeMemory(driver)
    try:
        committed = bool(memory.image_word(GAME_WARNINGS) & NEW_FACILITY_MASK)
        opened = bool(memory.image_word(preferences.PREF_WINDOW + preferences.WIN_VISIBLE) & 1)
        if opened != (page is not None):
            raise VisionError("original Preferences open/closed state has not settled")
        if not opened:
            return committed, None
        _, list_id, _, page_label = PAGES[page]
        modal, nodes = registry.read_tree(driver)
        if modal != 1:
            raise VisionError("original Preferences modal has not mounted")
        active = {node["id"]: node for node in nodes if node["subtree_visible"]}
        labels = registry.contract.TAB_LABELS | registry.contract.ACTION_LABELS
        expected = {"preferences", list_id, *labels.values()}
        if page_label is not None:
            expected.add("more")
        if set(active) != expected:
            raise VisionError(f"original Preferences native registry differs on {page}")
        offsets = {identity: offset for offset, identity in registry.member_roles().items()}
        root = memory.address(preferences.PREF_WINDOW)
        buttons = {}
        for label, identity in labels.items():
            value = memory.word(root + offsets[identity] + 0xA18)
            if value not in (0, 1):
                raise ProtocolError("original Preferences button selection is invalid")
            buttons[label] = {"native_bounds": active[identity]["viewport_bounds"],
                              "selected": bool(value), "registration": registration(active[identity])}
        result = {"native_window_bounds": active["preferences"]["viewport_bounds"],
                  "window_registration": registration(active["preferences"]),
                  "native_checkbox_bounds": active[list_id]["viewport_bounds"],
                  "list_registration": registration(active[list_id]), "buttons": buttons}
        if page_label is not None:
            result["page_control"] = {"native_bounds": active["more"]["viewport_bounds"],
                                      "registration": registration(active["more"])}
        return committed, result
    finally:
        memory.close()


def checkbox_rows(image, vision, bounds, page, count):
    pixels = image.load()
    left, top, right, bottom = bounds
    label_start = left + 22
    scales = (4, 5, 6) if page == "automation" else (2, 3, 4)
    result = []
    for y1, y2 in preferences.bands(range(top, min(bottom, 345)),
                                    lambda y: any(pixels[x, y] == preferences.TEXT for x in range(label_start, right))):
        area = (label_start, y1, right, y2)
        label, ink = setup.paint.lab.text_from_palette(image, vision, area, {preferences.TEXT}, scales)
        if page == "automation":
            label = AUTOMATION_GLYPHS.get(label, label)
        middle = (y1 + y2 - 1) // 2
        target = (left, middle - 10, left + 19, middle + 11)
        result.append({"label": label, "label_glyphs": ink,
                       "checkbox_paint": paint.measure(image, target, preferences.CHECKBOX_PAINT),
                       "checked": paint.checked_pixels(image, left, middle)})
    if len(result) != count or len({row["label"] for row in result}) != count:
        raise VisionError(f"original {page} checkbox inventory is not settled")
    return result


def page_control(image, vision, native, expected):
    left, top, right, bottom = native["native_bounds"]
    middle = (left + right) // 2
    glyph = (middle - 23, top + 3, middle + 25, bottom - 4)
    if preferences.text(image, glyph, (0, 0, 0), vision) != expected:
        raise VisionError(f"waiting for original Warning {expected}")
    colors = spatial.CONTROL_FILL
    pixels = image.load()
    bands = preferences.bands(range(top, bottom), lambda y: any(pixels[x, y] in colors for x in range(left, right)))
    return {**native, "label": expected,
            "glyph_bounds": paint.measure(image, glyph, {(0, 0, 0)}),
            "painted_bounds": paint.measure(image, (left, top, right, bottom), colors),
            "visible_fill_bounds": [paint.measure(image, (left, y1, right, y2), colors) for y1, y2 in bands]}


def read_panel(image, vision, native, step):
    page = step["page"]
    title, _, count, page_label = PAGES[page]
    buttons = {label: paint.button(image, vision, item, label) for label, item in native["buttons"].items()}
    if [label for label in preferences.contract.TABS if buttons[label]["selected"]] != [title]:
        raise VisionError(f"original native and painted {title} selection has not settled")
    rows = checkbox_rows(image, vision, native["native_checkbox_bounds"], page, count)
    if "checked" in step and [row["checked"] for row in rows if row["label"] == NEW_FACILITY] != [step["checked"]]:
        raise VisionError("original new facility warning checkbox paint has not settled")
    panel = {**native, "page": page, "active_tab": title, "buttons": buttons, "rows": rows,
             "top_frame": paint.measure(image, (65, 0, 781, 6), paint.FRAME_EDGE)}
    if page_label is not None:
        panel["page_control"] = page_control(image, vision, native["page_control"], page_label)
    return panel


def observe(driver, image, vision, step):
    state, native = read_native(driver, step.get("page"))
    point = {"native_new_facility_warning": state, "panel": None}
    if native is None:
        point["map_controls"] = setup.read_map(image, vision)
    else:
        point["panel"] = read_panel(image, vision, native, step)
    return point


def perform(driver, step, point):
    if key := step.get("key"):
        original.base.raw_key(driver, key)
        return
    identity = step["choose"]
    panel = point["panel"]
    if identity in panel["buttons"]:
        bounds = panel["buttons"][identity]["painted_bounds"]
    elif identity in ("MORE", "BACK"):
        if panel["page_control"]["label"] != identity:
            raise ProtocolError(f"original Warning {identity} is not present")
        bounds = panel["page_control"]["glyph_bounds"]
    else:
        target, = [row for row in panel["rows"] if row["label"] == identity]
        bounds = target["checkbox_paint"]
    setup.click(driver, bounds)


def capture(args, case, folder):
    spec = case["input"]
    if spec["viewport"] != list(SIZE):
        raise ProtocolError("expected physical 800×600 Preferences")
    expected_world, _ = setup.baselines()
    with ExitStack() as close:
        environment = close.enter_context(sink.private_sink(folder))
        driver = small.start_small(args, folder)
        close.callback(driver.close)
        driver.env["PULSE_SERVER"] = environment["PULSE_SERVER"]
        driver.env["PULSE_SINK"] = sink.SINK
        vision = MenuVision()
        close.callback(vision.close)
        display = small.device(driver)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        small.launch_original(driver, spec["video_mode"])
        setup.start_world(driver, vision, folder, spec["seed"])
        world = None
        trace = []
        for step in spec["steps"]:
            if "key" in step or "choose" in step:
                perform(driver, step, trace[-1])
            identity = step["id"]
            point = setup.settle(driver, vision, folder / f"{identity}.png",
                                 lambda image: observe(driver, image, vision, step))
            current = original.native(driver)
            if current != expected_world:
                raise ProtocolError(f"original Preferences changes observed world state at {identity}")
            if world is None:
                world = current
            trace.append({"id": identity, **point})
        if small.device(driver) != display:
            raise ProtocolError("the physical original Preferences display changed")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                        map_sha256=sha256(terrain).hexdigest(), ocr_version=vision.version,
                        ocr_model_sha256=vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "desktop": display,
                      "audio_route": "private-null-sink", "world": world, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original 800px Advanced Preferences case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-advanced-prefs-800-", dir=args.artifacts))
    print(f"Private original 800px Preferences artifacts: {folder}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, folder)
    if fingerprint() != initial or metadata["adapter_sha256"] != initial:
        raise ProtocolError("original Advanced Preferences recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px Advanced Preferences failed: {error}")
