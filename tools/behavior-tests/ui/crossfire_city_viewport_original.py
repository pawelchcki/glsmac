#!/usr/bin/env python3
"""Observe original Alien Crossfire first-city controls on a physical 800×600 screen."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original, rendered_world_original as actors
from ui import audio_visual_locations_original as text_reader
from ui import crossfire_datalinks_viewport_original as setup
from ui import crossfire_game_map_preferences_original as map_view
from ui import crossfire_menu_viewport_original as small
from ui import first_city_locations_original as city
from ui import native_widget_tree as widgets
from ui import original_audio_monitor as sink
from ui import production_picker_locations_original as picker
from ui import production_queue_locations_original as queue
from ui import spatial
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-city-viewport.json"
BASELINE = UI / "observations/smacx-gog-2.0-first-city-locations.json"
CONTRACT = "ui.crossfire_city_viewport.v1"
SIZE = (800, 600)
TAB_INDEX = 0x40AFC
CITY_ID = 0x40B0C
BLACK = {(0, 0, 0)}
OUTLINE = {city.OUTLINE, city.INSET}
PROJECT = "FORMERS"
FOOTER = ("help", "ok", "replace", "insert", "delete", "cancel")
TABS = ("resource", "support", "psych")

FRAMES = {
    "nutrients-pane": (62, 31, 201, 145), "commerce-pane": (62, 145, 201, 298),
    "mission-pane": (62, 298, 201, 346), "central-pane": (202, 31, 599, 259),
    "facilities-pane": (598, 31, 736, 259), "resources-pane": (202, 259, 737, 344),
    "production-pane": (4, 400, 137, 595), "queue-pane": (139, 401, 242, 542),
    "city-title-frame": (264, 412, 538, 455), "inhabitants-frame": (263, 456, 539, 519),
    "unit-stack-frame": (242, 530, 548, 595), "forces-supported-pane": (552, 398, 799, 595),
}

# Bounds for stable printed labels inside the upper and lower city panes.
LABELS = {
    "nutrients-heading": ((82, 37, 177, 56), {(53, 61, 115)}, "NUTRIENTS"),
    "commerce-heading": ((80, 149, 187, 169), {(53, 61, 115)}, "COMMERCE"),
    "facilities-heading": ((603, 37, 732, 57), {(53, 61, 115)}, "BASE FACILITIES"),
    "headquarters": ((605, 57, 705, 76), {(59, 111, 128)}, "HEADQUARTERS"),
    "current-project": ((24, 472, 119, 488), {(53, 61, 115)}, PROJECT),
    "support-heading": ((585, 405, 770, 428), {(53, 61, 115)}, "FORCES SUPPORTED"),
}


def fingerprint():
    digest = sha256(map_view.fingerprint().encode("ascii") + queue.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, BASELINE):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def bounds(image, area, colors):
    return spatial.measure_bounds(image, area, colors.__contains__)


def registry_record(node):
    return {"registry_index": node["registry_index"], "native_bounds": node["viewport_bounds"]}


def base_queues(memory, world):
    records = {}
    for base in world["bases"]:
        address = memory.address(actors.BASES_ADDRESS + base["runtime_id"] * actors.BASE_RECORD_BYTES)
        size, active, *waiting = struct.unpack("<11i", memory.read(address + picker.QUEUE_SIZE_OFFSET, 44))
        if size != 0 or active != base["project_id"]:
            raise ProtocolError("original city inspection changes an original queue or active project")
        records[str(base["owner"])] = {"base_id": base["runtime_id"], "current_project": active,
                                       "waiting": waiting[:size], "size": size}
    return records


def native_window(driver, world, view):
    memory = queue.QueueMemory(driver)
    try:
        own, = [base for base in world["bases"] if base["owner"] == 1]
        home = memory.address(actors.BASES_ADDRESS + own["runtime_id"] * actors.BASE_RECORD_BYTES)
        name = memory.text(home + actors.BASE_NAME_OFFSET)
        queues = base_queues(memory, world)
        if (queues["1"]["current_project"], own["raw_minerals"]) != (1, 9):
            raise ProtocolError("expected original Gaian Formers and nine mineral stock")
        base = memory.address(picker.BASE_WINDOW)
        selection = memory.address(picker.PICKER_WINDOW)
        shown = bool(memory.word(base + widgets.WIN_VISIBLE) & 1)
        queue_shown = bool(memory.word(selection + widgets.WIN_VISIBLE) & 1)
        modal = memory.image_word(0x009B7AE4)
        if (shown, queue_shown, modal) != (view != "map", view == "queue", int(view == "queue")):
            raise VisionError("original city or queue visibility has not settled")
        result = {"name": name, "queues": queues, "stock_minerals": own["raw_minerals"],
                  "city_visible": shown, "queue_picker_visible": queue_shown}
        if not shown:
            return result
        city_id = memory.word(base + CITY_ID, signed=True)
        if city_id != own["runtime_id"]:
            raise ProtocolError("original city window is linked to a different base")
        tab = memory.word(base + TAB_INDEX, signed=True)
        if tab not in range(len(TABS)):
            raise VisionError("original city does not have one supported native layout tab")
        result.update(base_id=city_id, tab_index=tab)

        def identify(address, parent, index):
            if address == base:
                return "city", "city-window"
            if address == selection:
                return "queue-picker", "production-picker"
            return None

        nodes = widgets.collect(memory, base, identify)
        result["native_city_bounds"] = nodes[0]["viewport_bounds"]
        if not queue_shown:
            children = [n for n in nodes if n["parent"] == "city" and n["subtree_visible"]]
            result["upper_controls"] = [registry_record(node) for node in sorted(children, key=lambda n: n["viewport_bounds"])]
            return result
        owner, active_base, selected, _, first = struct.unpack("<iIiii", memory.read(selection + picker.PICKER_OWNER, 20))
        grid = struct.unpack("<8i", memory.read(selection + picker.PICKER_GRID, 32))
        if (owner, active_base, first) != (1, home, 0) or grid != (5, 3, 5, 135, 108, 758, 387, 15):
            raise VisionError("original compact queue picker grid or owner differs")
        children = [node for node in nodes if node["parent"] == "queue-picker" and node["subtree_visible"]]
        if len(children) != len(FOOTER) or not 0 <= selected < grid[2]:
            raise VisionError("original compact queue picker footer or focus differs")
        options = [picker.native_option_list(memory, selection + picker.PICKER_FIRST_LIST + i * picker.PICKER_LIST_BYTES, grid[2])
                   for i in range(3)]
        result["picker"] = {
            "selected_index": selected, "columns": grid[0], "rows": grid[1], "capacity": grid[7],
            "cell_stride": list(grid[3:5]), "options": [
                {"id": identifier, "label": name, "details": [left, right]}
                for (identifier, name), (_, left), (_, right) in zip(*options, strict=True)
            ],
            "footer": {name: registry_record(node) for name, node in zip(
                FOOTER, sorted(children, key=lambda n: n["viewport_bounds"][0]), strict=True
            )},
        }
        return result
    finally:
        memory.close()


def painted_button(image, vision, area, expected, glyph_area=None, partial=False):
    face = bounds(image, area, spatial.CONTROL_FILL)
    x1, y1, x2, y2 = face
    glyph_area = glyph_area or (x1 + 4, y1 + 2, x2 - 4, y2 - 2)
    glyph = bounds(image, glyph_area, BLACK)
    if not partial and text_reader.text(image, glyph_area, (0, 0, 0), vision) != expected:
        raise VisionError(f"original compact {expected} control paint differs")
    return {"label": expected, "bounds": face, "glyph_bounds": glyph, "partly_covered": partial}


def tab_and_controls(image, vision, native, tab):
    registered = {tuple(control["native_bounds"]): control for control in native["upper_controls"]}
    result = {}
    for index, label in enumerate(TABS):
        left = 206 + index * 130
        area = (left, 234, left + 128, 254)
        button = painted_button(image, vision, area, label.upper())
        button["selected"] = image.getpixel((left + 6, 244)) in city.SELECTED_TAB
        result[label] = {**button, **registered[area]}
    if [label for label, item in result.items() if item["selected"]] != [tab]:
        raise VisionError("original compact city tab highlight has not settled")
    for name, label, area in (("rename", "RENAME", (228, 354, 406, 374)),
                              ("city-ok", "OK", (410, 354, 588, 374))):
        result[name] = {**painted_button(image, vision, area, label), **registered[area]}
    governor = (
        ("explore", (67, 7, 179, 27), city.ORANGE_FACE),
        ("discover", (181, 7, 293, 27), city.ORANGE_FACE),
        ("governor-previous", (295, 7, 315, 27), city.GOVERNOR_ARROW),
        ("governor", (317, 7, 483, 27), city.GOVERNOR_FACE),
        ("governor-next", (485, 7, 505, 27), city.GOVERNOR_ARROW),
        ("build", (507, 7, 619, 27), city.ORANGE_FACE),
        ("conquer", (621, 7, 733, 27), city.ORANGE_FACE),
    )
    for name, area, colors in governor:
        result[name] = {"bounds": bounds(image, area, colors), **registered[area]}
    area = (206, 263, 227, 283)
    result["resource-details"] = {"bounds": bounds(image, area, spatial.CONTROL_FILL), **registered[area]}
    if len(registered) != len(result):
        raise ProtocolError("unaccounted original compact upper city control")
    return result


def painted_queue_rows(image, queued):
    rows = []
    for index, top in enumerate(range(431, 527, 12)):
        active = image.getpixel((228, top + 5)) in city.SELECTED_TAB
        area = (147, top + 2, 233, top + 12) if active else (145, top, 236, top + 12)
        rows.append({"slot": index + 1, "label": f"{index + 1}. EMPTY SLOT", "selected": active,
                     "glyph_bounds": bounds(image, area, BLACK if active else {queue.EMPTY_INK})})
    if [row["slot"] for row in rows if row["selected"]] != ([1] if queued else []):
        raise VisionError("original compact queue row highlight disagrees with the picker lifecycle")
    if queued:
        rows[0]["highlight_bounds"] = bounds(image, (144, 429, 235, 449), city.SELECTED_TAB)
    return rows


def city_lower(image, vision, name, queued):
    title = setup.text(image, vision, (302, 417, 496, 450), {city.TITLE}, name.upper())
    project = setup.text(image, vision, LABELS["current-project"][0], LABELS["current-project"][1], PROJECT)
    controls = {}
    for identity, label, search in (
        ("queue", "QUEUE", (140, 403, 240, 429)), ("change", "CHANGE", (138, 543, 239, 568)),
        ("hurry", "HURRY", (138, 567, 239, 592)),
    ):
        controls[identity] = painted_button(image, vision, search, label)
    for identity, area in (("previous-base", (265, 416, 290, 452)), ("next-base", (512, 416, 535, 452))):
        controls[identity] = {"bounds": bounds(image, area, spatial.CONTROL_FILL)}
    content = {}
    for identity, area, colors in (
        ("production-illustration", (38, 410, 106, 474), {(184, 192, 96), (232, 212, 140)}),
        ("production-grid", (15, 487, 129, 564), {(231, 235, 231), (176, 212, 235), (120, 164, 212), city.INK}),
        ("citizen-portrait", (267, 460, 307, 513), {(80, 104, 104), (235, 235, 216), (116, 144, 144)}),
        ("governor-portrait", (482, 457, 536, 512), {(136, 12, 12), (218, 134, 119)}),
        ("garrison-flag", (249, 540, 275, 573), {(0, 235, 0), (0, 255, 0)}),
    ):
        content[identity] = {"bounds": bounds(image, area, colors)}
    return {"title": title, "project": project, "controls": controls, "content": content,
            "queue_rows": painted_queue_rows(image, queued)}


def city_upper(image, vision, native, tab):
    painted = {}
    for key, (area, colors, label) in LABELS.items():
        if key not in ("current-project", "support-heading"):
            painted[key] = setup.text(image, vision, area, colors, label)
    stock = bounds(image, (70, 59, 194, 116), {(88, 140, 44), (116, 156, 56)})
    bars = []
    for label, top, colors in (
        ("nutrients", 265, {(53, 61, 115), (116, 156, 56), (88, 140, 44)}),
        ("minerals", 286, {(53, 61, 115), (231, 235, 231)}),
        ("energy", 307, {(53, 61, 115), (232, 212, 140), (224, 192, 96)}),
    ):
        bars.append({"label": label, "bounds": bounds(image, (400, top, 598, top + 15), colors)})
    content_area = (204, 32, 596, 232)
    if tab == "resource":
        layer = {"kind": "worked-tile-paint", "bounds": bounds(
            image, content_area, {(79, 41, 41), (113, 61, 49), (122, 65, 51), (104, 56, 47)})}
    elif tab == "support":
        layer = {"kind": "support-mini-map-grid", "bounds": bounds(image, content_area, {(13, 28, 48)}),
                 "city_flag_bounds": bounds(image, content_area, {(0, 235, 0)})}
    else:
        layer = {"kind": "psych-report", "status": setup.text(image, vision, (458, 41, 542, 66),
                                                              {(235, 235, 235)}, "UNMODIFIED"),
                 "portrait_bounds": bounds(image, (204, 33, 237, 75), {(235, 235, 216), (80, 104, 104)})}
    return {"controls": tab_and_controls(image, vision, native, tab), "headings": painted,
            "nutrient_grid_bounds": stock, "resource_bars": bars, "central_content": layer}


def read_city(image, vision, native, tab):
    lower = city_lower(image, vision, native["name"], False)
    lower["forces_supported"] = setup.text(image, vision, *LABELS["support-heading"])
    frames = {name: bounds(image, area, OUTLINE) for name, area in FRAMES.items()
              if name != "central-pane" or tab == "resource"}
    return {"frames": frames,
            "upper": city_upper(image, vision, native, tab), "lower": lower}


def read_tutorial(image, vision):
    controls = {}
    for name, label, area, crop in (
        ("tutorial-tour", "TOUR", (21, 554, 223, 580), (65, 560, 169, 574)),
        ("tutorial-close", "CLOSE", (225, 555, 429, 580), (235, 560, 415, 574)),
    ):
        controls[name] = painted_button(image, vision, area, label, crop)
    return {"controls": controls,
            "frame_bounds": bounds(image, (7, 474, 444, 592), OUTLINE),
            "message_glyphs": bounds(image, (20, 494, 417, 550), {(92, 124, 188), (132, 192, 200)})}


def queue_card(image, vision, index, option):
    left, top = 63 + 135 * (index % 5), 4 + 108 * (index // 5)
    region = (left, top, left + 134, top + 107)
    result = {"index": index, "bounds": bounds(image, region, picker.CARD_EDGE), "label": None,
              "selected": image.getpixel((left + 2, top + 1)) == picker.FOCUS_COLOR}
    if result["selected"]:
        result["focus_outline"] = bounds(image, region, {picker.FOCUS_COLOR})
    if option is not None:
        expected = option["label"].upper()
        glyph = setup.text(image, vision, (left + 2, top + 3, left + 133, top + 20), picker.TITLE_COLORS)
        if glyph["label"] != expected and (expected, glyph["label"]) != ("COLONY POD", "COLONY POX"):
            raise VisionError(f"original queue card title and native list differ at {index}: {glyph['label']}")
        result.update(label=expected, native_id=option["id"], title_bounds=glyph["bounds"],
                      detail_bounds=[bounds(image, (left + 2, y, left + 133, y + 11), {picker.DETAIL_COLOR})
                                     for y in (top + 82, top + 93)])
    return result


def read_picker(image, vision, native, index):
    picker_state = native["picker"]
    options = picker_state["options"]
    cards = [queue_card(image, vision, i, options[i] if i < len(options) else None)
             for i in range(picker_state["capacity"])]
    if [card["index"] for card in cards if card["selected"]] != [index] or picker_state["selected_index"] != index:
        raise VisionError("original compact queue card focus has not settled")
    controls = {}
    for identity, component in picker_state["footer"].items():
        x1, y1, x2, _ = component["native_bounds"]
        glyph = (x1 + 12, y1 + 2, x2 - 12, y1 + 18)
        # The lower HUD crosses the first and last labels. Their original
        # registry order and the real Cancel action corroborate the labels.
        partially_covered = identity in ("help", "cancel")
        controls[f"picker-{identity}"] = painted_button(image, vision, tuple(component["native_bounds"]),
                                                        identity.upper(), glyph, partially_covered)
    return {"cards": cards, "controls": controls, "lower": city_lower(image, vision, native["name"], True)}


def observe(driver, image, vision, step, world):
    view = step["view"]
    native = native_window(driver, world, view)
    if view == "map":
        paint = map_view.read_map(image, vision, True)
    elif view == "city":
        paint = read_city(image, vision, native, step["tab"])
        native.pop("upper_controls")
    elif view == "tutorial":
        paint = read_tutorial(image, vision)
    else:
        paint = read_picker(image, vision, native, step["selected_index"])
    return {"view": view, "native": native, "paint": paint}


def perform(driver, step, previous):
    if key := step.get("key"):
        original.base.raw_key(driver, key)
        return
    control = step["control"]
    paint = previous["paint"]
    if previous["view"] == "city":
        button = (paint["upper"]["controls"] | paint["lower"]["controls"])[control]
    else:
        button = paint["controls"][control]
    setup.click(driver, button.get("glyph_bounds", button["bounds"]))


def capture(args, case, folder):
    settings = case["input"]
    if settings["viewport"] != list(SIZE):
        raise ProtocolError("original compact city trace requires physical 800×600")
    prior, = read_json(BASELINE)["observations"]
    expected_world = prior["output"]["world"]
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
            if "key" in step or "control" in step:
                perform(driver, step, trace[-1])
            checkpoint = step["id"]
            observation = setup.settle(driver, vision, folder / f"{checkpoint}.png",
                                       lambda image: observe(driver, image, vision, step, expected_world))
            current = original.native(driver)
            if current != expected_world:
                raise ProtocolError(f"original compact city changed an observed player or actor at {checkpoint}")
            if world is None:
                world = current
            trace.append({"id": checkpoint, **observation})
        if small.device(driver) != desktop:
            raise ProtocolError("original compact city display changed during capture")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(), map_sha256=sha256(terrain).hexdigest(),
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
        raise ProtocolError("expected the declared original compact city scenario")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-city-800-", dir=args.artifacts))
    print(f"Private original compact city artifacts: {folder}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, folder)
    if initial != metadata["adapter_sha256"] or initial != fingerprint():
        raise ProtocolError("original compact city recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px city capture failed: {error}")
