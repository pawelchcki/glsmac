#!/usr/bin/env python3
"""Observe the pinned original Audio/Visual Preferences at physical 800×600."""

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
from ui import audio_visual_locations_original as audio
from ui import crossfire_datalinks_viewport_original as setup
from ui import crossfire_menu_viewport_original as small
from ui import original_audio_monitor as sink
from ui import preferences_widget_tree_original as widgets
from ui import spatial
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-audio-visual-viewport.json"
BASE = UI / "observations/smacx-gog-2.0-audio-visual-locations.json"
CONTRACT = "ui.crossfire_audio_visual_viewport.v1"
SIZE = (800, 600)
WHOLE_UNIT_BLINKS = "WHOLE UNIT BLINKS."
MORE_PREFERENCES = 0x009A6494
WHOLE_UNIT_BLINKS_MASK = 0x200
CHECKED_BRIGHT_PIXELS = range(30, 51)
FRAME_EDGE = {(73, 108, 61)}


def fingerprint():
    digest = sha256(setup.fingerprint().encode("ascii") + widgets.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, BASE, Path(sink.__file__), Path(spatial.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def committed_blinks(driver):
    memory = original.NativeMemory(driver)
    try:
        return bool(memory.image_word(MORE_PREFERENCES) & WHOLE_UNIT_BLINKS_MASK)
    finally:
        memory.close()


def measure(image, box, colors):
    return spatial.measure_bounds(image, box, colors.__contains__)


def button(image, vision, control, expected):
    face = measure(image, tuple(control["native_bounds"]), spatial.CONTROL_FILL)
    left, top, right, bottom = face
    search = (left + 4, top + 2, right - 4, bottom - 2)
    label = audio.text(image, search, (0, 0, 0), vision)
    highlighted = image.getpixel((left + 6, top + 5)) in audio.SELECTED_FACE
    if label != expected or highlighted != control["selected"]:
        raise VisionError(f"original 800px button paint differs from the observed control {expected}")
    return {**control, "label": label, "painted_bounds": face,
            "glyph_bounds": measure(image, search, {(0, 0, 0)}), "highlighted": highlighted}


def checked_pixels(image, left, center):
    region = image.crop((left + 2, center - 7, left + 17, center + 8))
    count = sum(min(pixel) > 105 for pixel in region.getdata())
    if count and count not in CHECKED_BRIGHT_PIXELS:
        raise VisionError("original 800px checkbox checkmark paint is ambiguous")
    return bool(count)


def checkbox_rows(image, vision, bounds):
    pixels = image.load()
    left, top, right, bottom = bounds
    label_start = left + 22
    observed = []
    for y1, y2 in audio.bands(range(top, bottom),
                              lambda y: any(pixels[x, y] == audio.TEXT for x in range(label_start, right))):
        search = (label_start, y1, right, y2)
        center = (y1 + y2 - 1) // 2
        box = (left, center - 10, left + 19, center + 11)
        label = audio.text(image, search, audio.TEXT, vision)
        observed.append({"label": label, "label_glyphs": measure(image, search, {audio.TEXT}),
                         "checkbox_paint": measure(image, box, audio.CHECKBOX_PAINT),
                         "checked": checked_pixels(image, left, center)})
    if [row["label"] for row in observed] != list(audio.contract.CHECKS):
        raise VisionError("original 800px checkbox labels or order differ from the accepted tab")
    return observed


def slider(image, control, tree, identity):
    arrows = {}
    for side in ("left", "right"):
        node = tree[f"{identity}-slider-{side}"]
        bounds = node["viewport_bounds"]
        arrows[side] = {"native_bounds": bounds,
                        "painted_bounds": measure(image, tuple(bounds), audio.THUMB_PAINT)}
    _, top, _, bottom = control["native_bounds"]
    track = (arrows["left"]["native_bounds"][2], top, arrows["right"]["native_bounds"][0], bottom)
    return {**control, "painted_thumb_bounds": measure(image, tuple(control["native_thumb_bounds"]), audio.THUMB_PAINT),
            "track_bounds": measure(image, track, {(0, 0, 0)}), "arrows": arrows}


def read_panel(image, vision, native, tree):
    buttons = {}
    for label, control in native["buttons"].items():
        expected = label
        if label in audio.contract.VOLUMES:
            expected += " ON" if control["selected"] else " OFF"
        buttons[label] = button(image, vision, control, expected)
    sliders = {label: slider(image, control, tree, label.lower()) for label, control in native["sliders"].items()}
    checkbox = native["checkbox_list"]
    checkbox = {**checkbox, "rows": checkbox_rows(image, vision, checkbox["native_bounds"])}
    return {"native_window_bounds": native["native_window_bounds"], "buttons": buttons, "sliders": sliders,
            "checkbox_list": checkbox,
            "painted_edges": {
                "top_frame": measure(image, (65, 0, 781, 6), FRAME_EDGE),
                "volume_frame": measure(image, (303, 235, 768, 332), FRAME_EDGE),
            }}


def visible_widgets(driver, native):
    modal, nodes = widgets.read_tree(driver)
    if modal != 1:
        raise VisionError("original Audio/Visual widget tree has not mounted")
    tree = {node["id"]: node for node in nodes if node["subtree_visible"]}
    expected = {"preferences", "audio-visual-checkbox-list"}
    expected.update(widgets.contract.BUTTON_LABELS[label] for label in native["buttons"])
    for label in native["sliders"]:
        identity = label.lower()
        expected.update(f"{identity}-slider{side}" for side in ("", "-left", "-right"))
    if set(tree) != expected:
        raise VisionError("original Audio/Visual live registry differs from its visible scope")
    if tree["preferences"]["viewport_bounds"] != native["native_window_bounds"]:
        raise ProtocolError("original Audio/Visual window registry and native panel disagree")
    for label, control in native["sliders"].items():
        if tree[f"{label.lower()}-slider"]["viewport_bounds"] != control["native_bounds"]:
            raise ProtocolError("original Audio/Visual slider registry and native range reader disagree")
    return tree


def match_reference(panel, prior):
    if panel is None or prior is None:
        if panel is not None or prior is not None:
            raise ProtocolError("original 800px menu lifecycle disagrees with the 1024px category route")
        return
    for name, button in panel["buttons"].items():
        expected = prior["buttons"][name]
        if (button["selected"], button["highlighted"]) != (expected["selected"], expected["highlighted"]):
            raise ProtocolError(f"original 800px {name} selection differs from the 1024px route")
        if expected.get("label", name) != button["label"]:
            raise ProtocolError(f"original 800px {name} label differs from the 1024px route")
    for name, slider in panel["sliders"].items():
        if any(slider[key] != prior["sliders"][name][key] for key in ("value", "range")):
            raise ProtocolError("original 800px volume state differs from the 1024px record")
    if [(row["label"], row["checked"]) for row in panel["checkbox_list"]["rows"]] != [
            (row["label"], row["checked"]) for row in prior["checkbox_list"]["rows"]]:
        raise ProtocolError("original 800px checkbox paint differs from the 1024px category route")


def observe(driver, image, vision, step):
    native = audio.read_native(driver)
    displayed = step.get("checked")
    if bool(native) != (displayed is not None):
        raise VisionError("original 800px Preferences open or closed state has not settled")
    if native is None:
        return {"panel": None, "native_whole_unit_blinks": committed_blinks(driver),
                "map_controls": setup.read_map(image, vision)}
    panel = read_panel(image, vision, native, visible_widgets(driver, native))
    if panel["checkbox_list"]["rows"][-1]["checked"] != displayed:
        raise VisionError("original 800px Whole Unit Blinks paint has not settled")
    return {"panel": panel, "native_whole_unit_blinks": committed_blinks(driver)}


def perform(driver, step, previous):
    action = step["action"]
    if action == "open":
        original.base.raw_key(driver, "ctrl+i")
    elif action == "escape":
        driver.key("Escape")
    else:
        panel = previous["panel"]
        if action == "toggle":
            checkbox, = [row for row in panel["checkbox_list"]["rows"] if row["label"] == WHOLE_UNIT_BLINKS]
            setup.click(driver, checkbox["checkbox_paint"])
        elif action in ("cancel", "ok"):
            setup.click(driver, panel["buttons"][action.upper()]["painted_bounds"])
        else:
            raise ProtocolError(f"unexpected original 800px Audio/Visual input {action}")


def capture(args, case, folder):
    settings = case["input"]
    if settings["viewport"] != list(SIZE):
        raise ProtocolError("original Audio/Visual Preferences requires a physical 800×600 screen")
    expected_world, _ = setup.baselines()
    earlier, = read_json(BASE)["observations"]
    reference = {step["action"]: step["panel"] for step in earlier["output"]["trace"]}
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
        small.launch_original(driver, settings["video_mode"])
        setup.start_world(driver, vision, folder, settings["seed"])
        trace = []
        world = None
        for step in settings["steps"]:
            if "action" in step:
                perform(driver, step, trace[-1])
            identity = step["id"]
            current = setup.settle(driver, vision, folder / f"{identity}.png",
                                   lambda image: observe(driver, image, vision, step))
            if match := step.get("reference"):
                match_reference(current["panel"], reference[match])
            actual_world = original.native(driver)
            if actual_world != expected_world:
                raise ProtocolError(f"original 800px Audio/Visual changes the observed all-player world at {identity}")
            if world is None:
                world = actual_world
            trace.append({"id": identity, **current})
        if small.device(driver) != desktop:
            raise ProtocolError("original Audio/Visual display changed during capture")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                        map_sha256=sha256(terrain).hexdigest(),
                        ocr_version=vision.version, ocr_model_sha256=vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "desktop": desktop,
                      "audio_route": "private-null-sink", "world": world, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original 800px Audio/Visual case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-audio-800-", dir=args.artifacts))
    print(f"Private original 800px Audio/Visual artifacts: {folder}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, folder)
    if fingerprint() != initial or metadata["adapter_sha256"] != initial:
        raise ProtocolError("original 800px Audio/Visual recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px Audio/Visual Preferences failed: {error}")
