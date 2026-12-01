#!/usr/bin/env python3
"""Trace original compact city queue edits, cancellation and confirmation."""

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
from state_trace import original
from ui import crossfire_city_viewport_original as compact
from ui import crossfire_datalinks_viewport_original as setup
from ui import crossfire_menu_viewport_original as small
from ui import original_audio_monitor as sink
from ui import production_queue_locations_original as queue
from ui import spatial
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-city-queue.json"
PREVIOUS = UI / "observations/smacx-gog-2.0-crossfire-city-viewport.json"
CONTRACT = "ui.crossfire_city_queue.v1"
SIZE = (800, 600)
SCOUT = 2
GOVERNOR_FLAGS = 56
GOVERNOR_ACTIVE = 0x80000000
GOVERNOR_PRODUCTION = 0x1
PICKER = compact.picker
WIDGETS = compact.widgets


def fingerprint():
    digest = sha256(compact.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, PREVIOUS):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def pending_queues(memory, world):
    records = {}
    for city in world["bases"]:
        address = memory.address(compact.actors.BASES_ADDRESS + city["runtime_id"] * compact.actors.BASE_RECORD_BYTES)
        size, active, *waiting = struct.unpack("<11i", memory.read(address + PICKER.QUEUE_SIZE_OFFSET, 44))
        if active != city["project_id"] or not 0 <= size < queue.QUEUE_ITEM_COUNT:
            raise ProtocolError("original queue differs from the guarded active project or bounded storage")
        queued = waiting[:size]
        if (city["owner"] != 1 and queued) or (city["owner"] == 1 and queued not in ([], [SCOUT])):
            raise ProtocolError("original queue contains a project outside the declared edit")
        flags = memory.word(address + GOVERNOR_FLAGS)
        records[str(city["owner"])] = {"base_id": city["runtime_id"], "current_project": active,
                                      "waiting": queued, "size": size,
                                      "governor_flags": flags, "governor_active": bool(flags & GOVERNOR_ACTIVE),
                                      "governor_manages_production": bool(flags & GOVERNOR_PRODUCTION)}
    return records


def focused_picker(memory, root, base, home):
    owner, active_base, selected, _, first = struct.unpack("<iIiii", memory.read(root + PICKER.PICKER_OWNER, 20))
    grid = struct.unpack("<8i", memory.read(root + PICKER.PICKER_GRID, 32))
    if memory.word(root) != memory.address(PICKER.PICKER_CLASS) or memory.word(root + WIDGETS.WIN_PARENT) != base:
        raise ProtocolError("original compact queue window class or registered owner changed")
    if (owner, active_base, first) != (1, home, 0) or grid != (5, 3, 5, 135, 108, 758, 387, 15):
        raise VisionError("original compact queue 5×3 picker shape or base has not settled")
    if not 0 <= selected < grid[2]:
        raise VisionError("original compact queue card focus has not settled")
    if memory.word(root + PICKER.PICKER_SCROLL + WIDGETS.WIN_VISIBLE) & 1:
        raise ProtocolError("unexpected visible scrollbar in the scoped compact queue")
    origin = struct.unpack("<4i", memory.read(base + WIDGETS.WIN_RECT, 16))[:2]
    nodes = WIDGETS.collect(memory, root, lambda _, parent, __: ("picker", "production-picker") if parent is None else None)
    children = [node for node in nodes if node["parent"] == "picker" and node["subtree_visible"]]
    if len(children) != len(compact.FOOTER):
        raise VisionError("original compact queue does not show six footer controls")
    native_lists = [PICKER.native_option_list(memory, root + PICKER.PICKER_FIRST_LIST + i * PICKER.PICKER_LIST_BYTES, grid[2])
                    for i in range(3)]
    options = [{"id": identifier, "label": label, "details": [one, two]}
               for (identifier, label), (_, one), (_, two) in zip(*native_lists, strict=True)]
    footer = {}
    for name, node in zip(compact.FOOTER, sorted(children, key=lambda row: row["viewport_bounds"][0]), strict=True):
        footer[name] = {"registry_index": node["registry_index"],
                        "native_bounds": WIDGETS.viewport_bounds(node["viewport_bounds"], origin)}
    return {"selected_index": selected, "columns": grid[0], "rows": grid[1], "capacity": grid[7],
            "cell_stride": list(grid[3:5]), "options": options, "footer": footer}


def observe_native(driver, world, view):
    memory = queue.QueueMemory(driver)
    try:
        records = pending_queues(memory, world)
        gaian, = [city for city in world["bases"] if city["owner"] == 1]
        home = memory.address(compact.actors.BASES_ADDRESS + gaian["runtime_id"] * compact.actors.BASE_RECORD_BYTES)
        name = memory.text(home + compact.actors.BASE_NAME_OFFSET)
        if (records["1"]["current_project"], gaian["raw_minerals"]) != (1, 9):
            raise ProtocolError("original active Formers project or mineral stock changed")
        city = memory.address(PICKER.BASE_WINDOW)
        picker = memory.address(PICKER.PICKER_WINDOW)
        visible_city = bool(memory.word(city + WIDGETS.WIN_VISIBLE) & 1)
        visible_picker = bool(memory.word(picker + WIDGETS.WIN_VISIBLE) & 1)
        modal = memory.image_word(0x009B7AE4)
        if (visible_city, visible_picker, modal) != (view != "map", view == "queue", int(view == "queue")):
            raise VisionError("original compact queue and city visibility has not settled")
        if visible_city and memory.word(city + compact.CITY_ID, signed=True) != gaian["runtime_id"]:
            raise ProtocolError("original compact queue opened a different base")
        return {"name": name, "stock_minerals": gaian["raw_minerals"], "queues": records,
                "city_visible": visible_city, "picker_visible": visible_picker,
                "picker": focused_picker(memory, picker, city, home) if visible_picker else None}
    finally:
        memory.close()


def paint_slots(image, vision, waiting, focus):
    rows = []
    for index, top in enumerate(range(431, 527, 12)):
        slot = index + 1
        selected = image.getpixel((228, top + 5)) in compact.city.SELECTED_TAB
        occupied = index < len(waiting)
        region = (147, top + 2, 233, top + 12) if selected else (145, top, 236, top + 12)
        color = (0, 0, 0) if selected else (queue.FILLED_INK if occupied else queue.EMPTY_INK)
        label = f"{slot}. {'SCOUT PATROL' if occupied else 'EMPTY SLOT'}"
        if occupied:
            glyphs = setup.text(image, vision, (148, top + 3, 229, top + 13), {color}, label)["bounds"]
        else:
            glyphs = compact.bounds(image, region, {color})
        row = {"slot": slot, "label": label, "glyph_bounds": glyphs, "selected": selected,
               "native_id": waiting[index] if occupied else None}
        if selected:
            row["highlight_bounds"] = compact.bounds(image, (144, top - 2, 235, top + 18), compact.city.SELECTED_TAB)
        rows.append(row)
    if [row["slot"] for row in rows if row["selected"]] != ([focus] if focus is not None else []):
        raise VisionError("original compact queue waiting-row highlight has not settled")
    return rows


def paint_queue_pane(image, vision, native, focus):
    rows = paint_slots(image, vision, native["queues"]["1"]["waiting"], focus)
    area, colors, project_label = compact.LABELS["current-project"]
    return {"pane_bounds": compact.bounds(image, compact.FRAMES["queue-pane"], compact.OUTLINE),
            "control": compact.painted_button(image, vision, (140, 403, 240, 429), "QUEUE"),
            "base_name": setup.text(image, vision, (302, 417, 496, 450), {compact.city.TITLE}, native["name"].upper()),
            "project": setup.text(image, vision, area, colors, project_label),
            "rows": rows}


def paint_picker(image, vision, state, focus):
    options = state["options"]
    cards = [compact.queue_card(image, vision, i, options[i] if i < len(options) else None)
             for i in range(state["capacity"])]
    if state["selected_index"] != focus or [card["index"] for card in cards if card["selected"]] != [focus]:
        raise VisionError("original compact queue card focus has not settled")
    controls = {}
    for name, metadata in state["footer"].items():
        x1, y1, x2, _ = metadata["native_bounds"]
        region = (x1 + 12, y1 + 2, x2 - 12, y1 + 18)
        controls[f"picker-{name}"] = compact.painted_button(
            image, vision, tuple(metadata["native_bounds"]), name.upper(), region, name in ("help", "cancel")
        )
    return {"cards": cards, "controls": controls}


def paint_map(image, vision, caption):
    controls = setup.read_map(image, vision)
    labels = {}
    for identity, region, original_label in compact.map_view.MAP_LABELS:
        expected = caption if identity == "production_label" else original_label
        labels[identity] = setup.text(image, vision, region, compact.map_view.MAP_LABEL_COLOR, expected)
    return {"controls": controls, **labels}


def paint_governor(image, vision):
    area = (317, 7, 483, 27)
    sample = image.getpixel((332, 10))
    bright = compact.city.GOVERNOR_FACE
    dark = {(68, 32, 12), (136, 12, 12)}
    if sample not in bright | dark:
        raise VisionError("original visible Governor selection is ambiguous")
    active = sample in bright
    glyph_palette = {(0, 0, 0)} if active else {(232, 64, 20)}
    label = setup.text(image, vision, (340, 9, 455, 25), glyph_palette, "GOVERNOR")
    return {"label": label["label"], "glyph_bounds": label["bounds"],
            "bounds": compact.bounds(image, area, bright if active else dark), "selected": active}


def observe(driver, image, vision, world, step):
    view = step["view"]
    native = observe_native(driver, world, view)
    if native["queues"]["1"]["waiting"] != step["waiting"]:
        raise VisionError("original compact queue native waiting state has not settled")
    point = {"view": view, "native": native, "queue_pane": None, "picker_paint": None}
    if view == "map":
        point["map"] = paint_map(image, vision, step["caption"])
    elif view == "tutorial":
        point["tutorial"] = compact.read_tutorial(image, vision)
    else:
        point["queue_pane"] = paint_queue_pane(image, vision, native, step.get("slot"))
        if view == "queue":
            point["picker_paint"] = paint_picker(image, vision, native["picker"], step["focus"])
        else:
            point["city_ok"] = compact.painted_button(image, vision, (410, 354, 588, 374), "OK")
            point["governor"] = paint_governor(image, vision)
    return point


def perform(driver, step, previous):
    if key := step.get("key"):
        original.base.raw_key(driver, key)
        return
    if "open_slot" in step:
        wanted = step["open_slot"]
        row, = [r for r in previous["queue_pane"]["rows"] if r["slot"] == wanted and r["native_id"] is not None]
        setup.click(driver, row["glyph_bounds"])
        return
    identity = step["control"]
    if identity == "tutorial-close":
        target = previous["tutorial"]["controls"][identity]
    elif identity == "queue":
        target = previous["queue_pane"]["control"]
    elif identity == "city-ok":
        target = previous["city_ok"]
    else:
        target = previous["picker_paint"]["controls"][identity]
    setup.click(driver, target["glyph_bounds"])


def capture(args, case, directory):
    spec = case["input"]
    if spec["viewport"] != list(SIZE):
        raise ProtocolError("original compact queue requires a physical 800×600 X display")
    prior, = read_json(PREVIOUS)["observations"]
    baseline = prior["output"]
    with ExitStack() as close:
        audio = close.enter_context(sink.private_sink(directory))
        driver = small.start_small(args, directory)
        close.callback(driver.close)
        driver.env["PULSE_SERVER"] = audio["PULSE_SERVER"]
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
        setup.start_world(driver, vision, directory, spec["seed"])
        world = original.native(driver)
        if world != baseline["world"]:
            raise ProtocolError("original compact queue fixture differs from the accepted city opening")
        trace = []
        rivals = None
        for step in spec["steps"]:
            if any(key in step for key in ("key", "control", "open_slot")):
                perform(driver, step, trace[-1])
            name = step["id"]
            point = setup.settle(driver, vision, directory / f"{name}.png",
                                 lambda image: observe(driver, image, vision, world, step))
            if original.native(driver) != world:
                raise ProtocolError(f"original compact queue changed a guarded resource, project or actor at {name}")
            observed_rivals = {owner: state for owner, state in point["native"]["queues"].items() if owner != "1"}
            if rivals is None:
                rivals = observed_rivals
            elif observed_rivals != rivals:
                raise ProtocolError(f"original compact queue changed another faction's queue or Governor at {name}")
            if name == "tutorial" and point["tutorial"] != baseline["trace"][1]["paint"]:
                raise ProtocolError("original compact city tutorial differs from the accepted city prefix")
            trace.append({"id": name, **point})
        if small.device(driver) != display:
            raise ProtocolError("original compact queue display changed during its route")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                        map_sha256=sha256(terrain).hexdigest(),
                        ocr_version=vision.version, ocr_model_sha256=vision.model_sha256)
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
        raise ProtocolError("expected the declared original compact queue case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="crossfire-city-queue-800-", dir=args.artifacts))
    print(f"Private original compact queue captures: {directory}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, directory)
    if initial != metadata["adapter_sha256"] or initial != fingerprint():
        raise ProtocolError("original compact queue recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px queue capture failed: {error}")
