#!/usr/bin/env python3
"""Observe an original Workshop Upgrade across two bases, units, and queues."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import rendered_world_original as anchors
from ui import spatial
from ui import workshop_queued_upgrade_original as funded
from ui import workshop_obsolete_original as obsolete
from ui.save_load_locations_original import bounds, element
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-two-base-upgrade.json"
REFERENCE = HERE / "observations/smacx-gog-2.0-design-workshop-queued-upgrade.json"
START = funded.START
STOCK = funded.individual.STOCK
PRODUCTION = funded.individual.PRODUCTION
QUEUE = funded.QUEUE
CITY = funded.earlier_queue.CITY
PICKER = QUEUE.picker
WORKSHOP = funded.workshop
EDITOR_FLAGS = 0x009A64C0
PROJECTS = {0: "COLONY POD", 64: "SYNTHMETAL GARRISON", **funded.PROJECT_LABELS}


def all_native(driver, step):
    world = START.native(driver)
    PRODUCTION.fixture_tools.read_home_bases(driver, world["units"])
    memory = QUEUE.QueueMemory(driver)
    try:
        cities = []
        addresses = {}
        for base in world["bases"]:
            identity = base["runtime_id"]
            address = memory.address(anchors.BASES_ADDRESS + identity * anchors.BASE_RECORD_BYTES)
            size, current, *items = struct.unpack("<11i", memory.read(address + PICKER.QUEUE_SIZE_OFFSET, 44))
            if not 0 <= size <= len(items) or current != base["project_id"]:
                raise ProtocolError("Original city queue count or current project no longer matches its base")
            cities.append({"id": identity, "name": memory.text(address + anchors.BASE_NAME_OFFSET),
                           "owner": base["owner"], "current": current, "waiting": items[:size]})
            addresses[identity] = address
        modal = memory.image_word(STOCK.MODAL_STATE, signed=True)
        workshop_open = bool(memory.image_word(STOCK.DESIGN_WINDOW + STOCK.WINDOW_STATE) & 1)
        view = step.get("screen")
        picker = None
        footer = None
        if view in ("queue", "change"):
            picker = obsolete.native_picker(memory, addresses[step["city"]])
            menu = QUEUE.FOOTER if view == "queue" else PICKER.FOOTER
            if menu:
                root = memory.address(PICKER.PICKER_WINDOW)

                def identify(address, parent, index):
                    if address == root:
                        return "queue-picker", "production-picker"
                    return None

                tree = QUEUE.widgets.collect(memory, root, identify)
                buttons = sorted(tree[1:], key=lambda row: row["local_bounds"][0])
                if len(buttons) != len(menu) or any(not row["subtree_visible"] for row in tree):
                    raise VisionError("Original two-base queue footer differs from the native control roster")
                footer = {name: QUEUE.widgets.viewport_bounds(row["local_bounds"], (149, 65))
                          for (name, _), row in zip(menu, buttons, strict=True)}
        camera = struct.unpack("<11i", memory.read(memory.address(anchors.MAP_CONSOLE + anchors.CAMERA_FIELDS), 44))
        flags = memory.image_word(EDITOR_FLAGS)
        social = funded.upgrade.social
        return {"world": world, "cities": cities, "modal_state": modal, "workshop_open": workshop_open,
                "draft": STOCK.read_draft(memory, 1) if workshop_open else None,
                "prototypes": STOCK.read_prototypes(memory, 1), "picker": picker,
                "energy": {str(owner): memory.image_word(social.FACTION_ENERGY + owner * social.FACTION_STRIDE, signed=True)
                           for owner in range(1, 8)},
                "editor": {"active": bool(flags & 0x40), "used": bool(flags & 0x20)},
                "map_selection": {"mode": memory.image_word(PRODUCTION.MAP_MODE, signed=True),
                                  "unit_runtime_id": memory.image_word(PRODUCTION.MAP_SELECTION, signed=True)},
                "camera": {"target_tile": list(camera[1:3]), "pixel_origin": list(camera[5:7])}}, footer
    finally:
        memory.close()


def city_locations(image, ocr, state, step):
    city, = [row for row in state["cities"] if row["id"] == step["city"]]
    title = WORKSHOP.glyph(image, ocr, "city-name", (303, 585, 716, 616), (16, 228, 0), "city")
    if title["label"] != city["name"].upper():
        raise VisionError(f"Original expected city {city['name']} differs from paint {title['label']}")
    project, project_bounds = funded.earlier_queue.NAVAL.coastal.stacked_label(
        image, ocr, (9, 637, 135, 668), funded.BLUE,
    )
    if project != PROJECTS[city["current"]]:
        raise VisionError(f"Original city project paint differs from the native design: {project}")
    items = [
        title,
        element("active-project", "text", project, project_bounds, "glyph-pixels", "city"),
        WORKSHOP.glyph(image, ocr, "turns", (28, 725, 113, 744), (68, 100, 160), "city"),
    ]
    for name, search in (("previous-city", (266, 584, 292, 620)), ("next-city", (731, 584, 757, 620))):
        items.append(element(name, "button", None, bounds(image, search, spatial.CONTROL_FILL | {(92, 124, 188)}),
                             "painted-control", "city"))
    for name, search, caption in (
        ("change", (139, 713, 239, 735), (152, 719, 226, 732)),
        ("hurry", (139, 735, 239, 757), (152, 739, 226, 754)),
        ("queue", (140, 571, 240, 596), (151, 578, 226, 593)),
    ):
        label = WORKSHOP.glyph(image, ocr, f"{name}-label", caption, WORKSHOP.BLACK, name)
        if label["label"] != name.upper():
            raise VisionError("Original two-base production control caption differs")
        items.extend((element(name, "button", label["label"], bounds(image, search, spatial.CONTROL_FILL),
                              "painted-control", "city"), label))
    panel = bounds(image, (139, 570, 242, 713), {CITY.OUTLINE, CITY.INSET})
    items.append(element("waiting-queue", "panel", "Waiting queue", panel, "painted-frame", "city"))
    focus = []
    for index, top in enumerate(range(598, 710, 14)):
        native_id = city["waiting"][index] if index < len(city["waiting"]) else None
        selected = image.getpixel((150, top)) in CITY.SELECTED_TAB
        color = WORKSHOP.BLACK if selected else (QUEUE.FILLED_INK if native_id is not None else QUEUE.EMPTY_INK)
        measured = QUEUE.report.text_geometry(image, ocr, (149, top + 2, 231, top + 14), color)
        label = f"{index + 1}. {PROJECTS[native_id] if native_id is not None else 'EMPTY SLOT'}"
        if measured["text"] != label:
            raise VisionError(f"Original city waiting row differs from native item: {measured['text']}")
        identity = f"waiting-{index + 1}"
        items.append(element(identity, "text", label, measured["bounds"], "glyph-pixels", "waiting-queue",
                             native_id=native_id, selected=selected))
        if selected:
            focus.append(index + 1)
            items.append(element(f"{identity}-focus", "selection-highlight", label,
                                 bounds(image, (143, top, 239, top + 14), CITY.SELECTED_TAB),
                                 "painted-highlight", "waiting-queue", selected=True))
    if len(focus) != int(step["screen"] == "queue"):
        raise VisionError("Original city did not paint the expected waiting-row focus")
    return funded.earlier_queue.NAVAL.geometry.grouped(items, city["name"], "city")


def map_locations(image, ocr, state):
    items = []
    x, y = state["camera"]["target_tile"]
    for city in state["cities"]:
        if city["owner"] != 1:
            continue
        base = state["world"]["bases"][city["id"]]
        center = 528 + 48 * (base["x"] - x)
        top = 328 + 24 * (base["y"] - y)
        name = WORKSHOP.glyph(image, ocr, f"map-city-{city['id']}", (center - 88, top, center + 88, top + 14),
                              (16, 228, 0), "map")
        project = WORKSHOP.glyph(image, ocr, f"map-project-{city['id']}",
                                 (center - 88, top + 14, center + 88, top + 28), (16, 228, 0), "map")
        project["label"] = project["label"].strip("(){}[] ")
        if (name["label"], project["label"]) != (city["name"].upper(), PROJECTS[city["current"]]):
            raise VisionError(f"Original map city/project labels differ for {city['name']}")
        items.extend((name, project))
    for identity, box, color in (
        ("map-menu", (16, 526, 105, 551), funded.ORANGE),
        ("year", (784, 726, 901, 741), funded.earlier_queue.NAVAL.geometry.TEAL),
        ("credits", (784, 741, 898, 756), funded.earlier_queue.NAVAL.geometry.TEAL),
    ):
        items.append(WORKSHOP.glyph(image, ocr, identity, box, color, "map"))
    return funded.earlier_queue.NAVAL.geometry.grouped(items, "Measured original city map labels", "map")


def production_locations(image, ocr, picker, footer, screen):
    options = picker["options"]
    title_colors = PICKER.TITLE_COLORS | {(218, 134, 119)}
    group = f"{screen}-picker"
    items = []
    focus = []
    for index in range(20):
        region = funded.earlier_queue.NAVAL.native_cell_region(index)
        x, y, right, bottom = region
        identity = f"option-{index}"
        option = options[index] if index < len(options) else None
        label = option["label"].upper() if option else None
        heading = (x + 3, y + 5, right - 2, y + 23)
        ink = title_colors.intersection(color for _, color in image.crop(heading).getcolors())
        if len(ink) != int(option is not None):
            raise VisionError("Original production options differ between native and rendered occupancy")
        selected = image.getpixel((x + 5, y + 2)) == PICKER.FOCUS_COLOR
        if selected:
            focus.append(index)
            items.append(element("picker-focus", "selection-highlight", label,
                                 bounds(image, region, {PICKER.FOCUS_COLOR}), "painted-highlight", group))
        items.append(element(identity, "option", label, bounds(image, region, PICKER.CARD_EDGE), "painted-frame",
                             group, occupied=option is not None, selected=selected,
                             native_id=option["native_id"] if option else None))
        if option:
            if "HEADQUARTERS" in label or "MERCHANT" in label or (screen == "change" and option["native_id"] == 64):
                heading = (x + 3, y + 5, right - 2, y + 33)
            items.append(element(identity + "-name", "text", label, bounds(image, heading, ink),
                                 "native-text-and-glyphs", identity))
            details = (x + 2, y + 72, right - 2, bottom - 1)
            items.append(element(identity + "-details", "text", " / ".join(option["details"]),
                                 bounds(image, details, {PICKER.DETAIL_COLOR}), "native-text-and-glyphs", identity))
    selected = picker["selected_index"]
    if focus != ([] if selected == -1 else [selected]):
        raise VisionError("Original production picker painted focus differs from its native index")
    for name, search in (QUEUE.FOOTER if screen == "queue" else PICKER.FOOTER):
        area = bounds(image, search, spatial.CONTROL_FILL)
        if area != footer[name]:
            raise VisionError(f"Original {screen} {name} native rectangle differs from its paint")
        x, y, right, bottom = area
        identity = f"{screen}-{name}"
        label = WORKSHOP.glyph(image, ocr, identity + "-label", (x + 4, y + 3, right - 4, bottom - 3),
                               WORKSHOP.BLACK, identity)
        if label["label"] != name.upper():
            raise VisionError(f"Original {screen} {name} caption differs")
        items.extend((element(identity, "button", label["label"], area, "native-rect-and-paint", group), label))
    return funded.earlier_queue.NAVAL.geometry.grouped(items, "Measured original production options and focus", group)


def setup_locations(image, ocr, step):
    marker = step["marker"]
    caption = WORKSHOP.glyph(image, ocr, "setup-caption", tuple(marker["bounds"]), tuple(marker["ink"]))
    if caption["label"] != marker["label"]:
        raise VisionError(f"Original setup marker differs: {caption['label']}")
    items = [caption]
    for identity, label, region in step.get("buttons", []):
        area = bounds(image, tuple(region), spatial.CONTROL_FILL)
        left, top, right, bottom = area
        ink = WORKSHOP.glyph(image, ocr, identity + "-label", (left + 4, top + 2, right - 4, bottom - 2),
                             WORKSHOP.BLACK, identity)
        if ink["label"] != label:
            raise VisionError(f"Original setup control differs: {ink['label']}")
        items.extend((element(identity, "button", label, area, "painted-control"), ink))
    return items


def render(driver, frame, image, vision, state, controls, step, directory):
    screen = step["screen"]
    ocr = vision.vision
    quote = None
    if screen in ("city", "queue", "change"):
        items = city_locations(image, ocr, state, step)
        if screen in ("queue", "change"):
            items.extend(production_locations(image, ocr, state["picker"], controls, screen))
    elif screen in ("workshop", "quote"):
        if screen == "workshop":
            items, _ = WORKSHOP.workshop_layout(driver, frame, image, vision)
            if step.get("usage"):
                items.extend((
                    WORKSHOP.glyph(image, ocr, "active-count", (127, 609, 244, 623), funded.GREEN),
                    WORKSHOP.glyph(image, ocr, "production-count", (127, 623, 244, 638), funded.GREEN),
                ))
        else:
            quote = funded.upgrade.read_quote(image, state["modal_state"], ocr, step["selected"])
            if quote["available_energy"] != state["energy"]["1"]:
                raise ProtocolError("Original Workshop quote and native reserve differ")
            with vision.Image.open(directory / f"{step['background']}.png") as prior:
                items = funded.quote_ui.locate(image, prior.convert("RGB"), quote, ocr)["elements"]
    elif screen == "research":
        items = funded.research_locations(image, ocr)
    elif screen == "setup":
        items = setup_locations(image, ocr, step)
    else:
        items = map_locations(image, ocr, state)
    return {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "elements": items}, quote


def observe(driver, vision, directory, step):
    frame = directory / f"{step['id']}.png"
    view = step["screen"]
    modal = step.get("modal", 1 if view in ("change", "setup") else funded.MODALS.get(view))
    previous, diagnostic = None, None
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            state, controls = all_native(driver, step)
            if (state["world"]["turn"], state["modal_state"], state["workshop_open"]) != (
                    step["turn"], modal, view in ("workshop", "quote")):
                raise VisionError("Original two-base turn or modal has not settled")
            if "editor" in step and state["editor"]["active"] != step["editor"]:
                raise VisionError("Original editor activation has not settled")
            if "camera" in step and state["camera"]["target_tile"] != step["camera"]:
                raise VisionError("Original map cursor does not match the declared site")
            if "unit" in step and not any(
                    (row["runtime_id"], row["prototype_id"], row["home_base_id"]) == tuple(step["unit"])
                    for row in state["world"]["units"]):
                raise VisionError("Original placed or naturally built unit has not settled")
            if "minerals" in step:
                cid, count = step["minerals"]
                if state["world"]["bases"][cid]["raw_minerals"] != count:
                    raise VisionError("Original second-city mineral input has not settled")
            with vision.Image.open(frame) as source:
                if source.size != (1024, 768):
                    raise VisionError("Original two-base trace requires an unscaled viewport")
                locations, quote = render(driver, frame, source.convert("RGB"), vision, state, controls, step, directory)
            point = dict(state, action=step["id"], screen=view, city=step.get("city"), controls=step.get("controls", []),
                         locations=locations, upgrade_quote=quote)
        except (VisionError, ValueError) as failure:
            previous, diagnostic = None, failure
        else:
            if point == previous:
                return point
            previous = point
        time.sleep(.25)
    raise ProtocolError(f"Original two-base checkpoint {step['id']} did not settle: {diagnostic}")


def capture(driver, observer, vision, directory, config):
    preparation = directory / "produce-source-unit"
    preparation.mkdir()
    terrain, source = funded.individual.prepare_unit(driver, observer, vision, preparation, config["starting_bonus"])
    metadata, known = funded.frozen_build("advance-turn-2104")
    natural, _ = all_native(driver, {})
    if any(natural[k] != known[k] for k in ("world", "energy", "map_selection")):
        raise ProtocolError("Fresh original first unit differs from the independently recorded natural birth")
    trace = []
    for step in config["steps"]:
        for control in step.get("controls", []):
            if isinstance(control, str):
                START.base.raw_key(driver, control)
            else:
                driver.click(*control)
        if step.get("park"):
            funded.pointer.move(driver, [20, 20])
        point = observe(driver, vision, directory, step)
        if [row["id"] for row in point["world"]["players"]] != list(range(1, 8)):
            raise ProtocolError("Original two-base full world lost a faction")
        trace.append(point)
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    return terrain, source, metadata, trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original two-base Upgrade case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-two-base-upgrade-", dir=args.artifacts))
    print(f"Private player and UI captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        terrain, source, known, trace = capture(driver, observer, vision, directory, case["input"])
        map_digest = hashlib.sha256(terrain).hexdigest()
        if (source != known["gaian_source"] or map_digest != known["map_sha256"]
                or any(driver.metadata[key] != known[key]
                       for key in ("executable_sha256", "assets_sha256", "engine_version"))):
            raise ProtocolError("Original two-base Upgrade differs from the independently recorded source fixture")
        paired = read_json(REFERENCE)
        if paired["repeat"] != 2:
            raise ProtocolError("Original single-base control case lacks exact repeats")
        fingerprint = hashlib.sha256(funded.individual.fingerprint().encode("ascii"))
        for path in (Path(__file__), CASES, REFERENCE, Path(funded.__file__), Path(funded.quote_ui.__file__)):
            fingerprint.update(path.read_bytes())
        metadata = dict(driver.metadata, adapter_sha256=fingerprint.hexdigest(), contract=case["algorithm"],
                        map_sha256=map_digest, gaian_source=source,
                        source_adapter_sha256=known["adapter_sha256"], paired_adapter_sha256=paired["reference"]["adapter_sha256"],
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": {"trace": trace}}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original two-base Workshop Upgrade failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
