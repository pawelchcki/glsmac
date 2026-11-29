#!/usr/bin/env python3
"""Observe a funded original Workshop Upgrade with waiting city production entries."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import production_stock_original, spatial
from ui import workshop_individual_upgrade_original as individual
from ui import workshop_queued_retirement_original as earlier_queue
from ui import workshop_quote_locations_original as quote_ui
from ui import workshop_research_auto_design_original as workshop
from ui import workshop_tooltips_original as pointer
from ui import workshop_upgrade_original as upgrade
from ui.save_load_locations_original import bounds, element
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-queued-upgrade.json"
REFERENCE = HERE / "observations/smacx-gog-2.0-design-workshop-upgrade.json"
PAIR_CASES = HERE / "cases/design-workshop-upgrade.json"
START = individual.STARTUP
QUEUE = earlier_queue.queue_ui
MODALS = {"map": 0, "city": 0, "queue": 1, "workshop": 1, "quote": 2, "research": 1}
BLUE = (53, 61, 115)
GREEN = (116, 156, 56)
ORANGE = (228, 104, 24)
PROJECT_LABELS = {2: "SCOUT PATROL", 65: "LASER SQUAD", 66: "LASER INFANTRY"}
RESEARCH_CHECKBOX_FILL = {(13, 28, 48), (53, 61, 115), (17, 50, 79)}
RESEARCH_CHECKMARK = {(92, 124, 188), (120, 164, 212), (104, 140, 196)}


def frozen_build(checkpoint):
    record = read_json(REFERENCE)
    suite = read_json(PAIR_CASES)
    output, = validate_observations(record, suite).values()
    if record["repeat"] != 2 or checkpoint != "advance-turn-2104":
        raise ProtocolError("Original queued upgrade requires the independently recorded natural build")
    matches = [row for row in output["trace"] if row["action"] == checkpoint]
    if len(matches) != 1:
        raise ProtocolError("The original source birth was not recorded")
    return record["reference"], matches[0]


def city_locations(image, ocr, state, open_queue):
    queue = state["queue"]
    items = workshop.city_layout(image, ocr)
    panel = bounds(image, (139, 570, 242, 713), {earlier_queue.CITY.OUTLINE, earlier_queue.CITY.INSET})
    queue_box = bounds(image, (140, 571, 240, 596), spatial.CONTROL_FILL)
    queue_label = workshop.glyph(image, ocr, "queue-label", (151, 578, 226, 593), workshop.BLACK, "queue")
    items.extend((
        element("waiting-queue", "panel", "Waiting queue", panel, "painted-frame"),
        element("queue", "button", queue_label["label"], queue_box, "painted-control", "waiting-queue"),
        queue_label,
        workshop.glyph(image, ocr, "active-project", (9, 637, 135, 657), BLUE),
        workshop.glyph(image, ocr, "turns", (28, 725, 113, 744), (68, 100, 160)),
    ))
    focus = []
    for index, top in enumerate(range(598, 710, 14)):
        native_id = queue["waiting"][index] if index < queue["size"] else None
        selected = image.getpixel((150, top)) in earlier_queue.CITY.SELECTED_TAB
        ink = workshop.BLACK if selected else (QUEUE.FILLED_INK if native_id is not None else QUEUE.EMPTY_INK)
        identity = f"waiting-{index + 1}"
        region = (149, top + 2, 231, top + 14)
        measured = QUEUE.report.text_geometry(image, ocr, region, ink)
        expected = f"{index + 1}. {PROJECT_LABELS[native_id] if native_id is not None else 'EMPTY SLOT'}"
        if measured["text"] != expected:
            raise VisionError(f"Original waiting row paint differs from {expected}: {measured['text']}")
        items.append(element(identity, "text", measured["text"], measured["bounds"], "glyph-pixels",
                             "waiting-queue", native_id=native_id, selected=selected))
        if selected:
            focus.append(index + 1)
            items.append(element(f"{identity}-focus", "selection-highlight", measured["text"],
                                 bounds(image, (143, top, 239, top + 14), earlier_queue.CITY.SELECTED_TAB),
                                 "painted-highlight", "waiting-queue", selected=True))
    if len(focus) != int(open_queue):
        raise VisionError("Original waiting queue focus differs from its open state")
    return items


def picker_locations(image, ocr, state, controls):
    palette = earlier_queue.PICKER
    navigation = earlier_queue.NAVAL
    options = state["options"]
    title_colors = palette.TITLE_COLORS | {(218, 134, 119)}
    focus = []
    items = []
    for index in range(20):
        identity = f"option-{index}"
        region = navigation.native_cell_region(index)
        x, y, right, bottom = region
        option = options[index] if index < len(options) else None
        double_line = option is not None and option["native_id"] == 73
        head = (x + 3, y + 5, right - 2, y + (33 if double_line else 23))
        colors = title_colors.intersection(color for _, color in image.crop(head).getcolors())
        if len(colors) != int(option is not None):
            raise VisionError("Original queue option count differs between native and painted state")
        selected = image.getpixel((x + 5, y + 2)) == palette.FOCUS_COLOR
        label = None
        label_bounds = None
        if option:
            color, = colors
            if double_line:
                label, label_bounds = navigation.coastal.stacked_label(image, ocr, head, color)
            else:
                label = navigation.text(image, head, color, ocr).replace("COLONY POX", "COLONY POD")
                label_bounds = bounds(image, head, colors)
            if label != option["label"].upper():
                raise VisionError(f"Original native queue option differs from measured paint: {label}")
        if selected:
            focus.append(index)
            items.append(element("focus-outline", "selection-highlight", label,
                                 bounds(image, region, {palette.FOCUS_COLOR}), "painted-highlight", "queue-picker"))
        items.append(element(identity, "option", label, bounds(image, region, palette.CARD_EDGE), "painted-frame",
                             "queue-picker", occupied=option is not None, selected=selected,
                             native_id=option["native_id"] if option else None))
        if option:
            items.append(element(identity + "-name", "text", label, label_bounds, "glyph-pixels", identity))
            info = (x + 2, y + 72, right - 2, bottom - 1)
            items.append(element(identity + "-details", "text", " / ".join(option["details"]),
                                 bounds(image, info, {palette.DETAIL_COLOR}), "native-text-and-glyphs", identity))
    if focus != [state["selected_index"]]:
        raise VisionError("Original queue picker focus differs from its native index")
    for name, search in QUEUE.FOOTER:
        area = bounds(image, search, spatial.CONTROL_FILL)
        if area != controls[name]:
            raise VisionError(f"Original queue {name} native rectangle differs from rendered paint")
        left, top, right, bottom = area
        identity = f"queue-{name}"
        label = workshop.glyph(image, ocr, identity + "-label", (left + 4, top + 3, right - 4, bottom - 3),
                               workshop.BLACK, identity)
        if label["label"] != name.upper():
            raise VisionError(f"Original queue {name} has a different label")
        items.extend((element(identity, "button", label["label"], area, "native-rect-and-paint", "queue-picker"),
                      label))
    return navigation.geometry.grouped(items, "Measured original queue picker and footer", "queue-picker")


def render_map(image, ocr):
    # The source city may recenter when the original Upgrade selects its new unit.
    items = earlier_queue.map_locations(image, ocr)
    items.extend((
        workshop.glyph(image, ocr, "map-menu", (16, 526, 105, 551), ORANGE),
        workshop.glyph(image, ocr, "turn-complete", (790, 574, 1010, 594), ORANGE),
    ))
    return items


def research_locations(image, ocr):
    outline = quote_ui.GREEN_OUTLINE
    ink = quote_ui.TEXT_INK
    title = workshop.glyph(image, ocr, "research-caption", (175, 260, 847, 283), ink, "research-title")
    if title["label"] != "CONFIRM RESEARCH PRIORITIES":
        raise VisionError("Original next-turn research confirmation is absent")
    items = [
        element("research", "dialog", title["label"], bounds(image, (163, 254, 859, 512), {outline}),
                "painted-inset-outline"),
        element("research-title", "panel", "Research title", bounds(image, (174, 255, 850, 286), {outline}),
                "painted-frame", "research"),
        title,
    ]
    for index, (top, bottom) in enumerate(((291, 310), (310, 329))):
        items.append(workshop.glyph(image, ocr, f"research-message-{index}", (178, top, 845, bottom),
                                    ink, "research"))
    for index, prefix in enumerate(("EXPLORE", "DISCOVER", "BUILD", "CONQUER")):
        top = 340 + 22 * index
        identity = f"priority-{index}"
        row = bounds(image, (204, top, 841, top + 20), spatial.CONTROL_FILL)
        label = workshop.glyph(image, ocr, identity + "-label", (208, top + 2, 836, top + 19),
                               workshop.BLACK, identity)
        if not label["label"].startswith(prefix):
            raise VisionError(f"Original research priority {prefix} has no matching painted row")
        checkbox = (184, top, 204, top + 19)
        checked = any(color in RESEARCH_CHECKMARK for _, color in image.crop(checkbox).getcolors())
        if checked != (index == 0):
            raise VisionError("Original research confirmation has different priorities")
        items.extend((
            element(identity, "option", label["label"], row, "painted-control", "research", selected=checked),
            label,
            element(identity + "-checkbox", "checkbox", prefix, bounds(image, checkbox, RESEARCH_CHECKBOX_FILL),
                    "painted-control", "research", checked=checked),
        ))
        if checked:
            items.append(element(identity + "-checkmark", "selection-highlight", prefix,
                                 bounds(image, checkbox, RESEARCH_CHECKMARK), "painted-glyph", "research",
                                 selected=True))
    ok = bounds(image, (175, 432, 847, 462), spatial.CONTROL_FILL)
    label = workshop.glyph(image, ocr, "research-ok-label", (491, 437, 530, 456), workshop.BLACK, "research-ok")
    if label["label"] != "OK":
        raise VisionError("Original research confirmation OK was not visible")
    items.extend((element("research-ok", "button", label["label"], ok, "painted-control", "research"), label))
    return items


def derive(driver, vision, frame, screen, state, buttons, step, directory):
    with vision.Image.open(frame) as source:
        image = source.convert("RGB")
    ocr = vision.vision
    if image.size != (1024, 768):
        raise VisionError("Original queued upgrade requires the unscaled viewport")
    quote = None
    if screen in ("city", "queue"):
        items = city_locations(image, ocr, state, screen == "queue")
        if screen == "queue":
            items.extend(picker_locations(image, ocr, state["picker"], buttons))
    elif screen == "workshop":
        items, _ = workshop.workshop_layout(driver, frame, image, vision)
        if step.get("usage"):
            items.extend((
                workshop.glyph(image, ocr, "active-count", (127, 609, 244, 623), GREEN),
                workshop.glyph(image, ocr, "production-count", (127, 623, 244, 638), GREEN),
            ))
    elif screen == "quote":
        quote = upgrade.read_quote(image, state["modal_state"], ocr, step["selected"])
        if quote["available_energy"] != state["energy"]["1"]:
            raise ProtocolError("Original quote reserve differs from the native Gaian treasury")
        with vision.Image.open(directory / f"{step['background']}.png") as before:
            items = quote_ui.locate(image, before.convert("RGB"), quote, ocr)["elements"]
    elif screen == "research":
        items = research_locations(image, ocr)
    else:
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        items = render_map(image, ocr)
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": items}, quote


def observe(driver, vision, directory, step):
    frame = directory / f"{step['id']}.png"
    view = step["screen"]
    previous = None
    last = None
    deadline = time.monotonic() + 41
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            state, prototypes, buttons = earlier_queue.native_state(driver, view)
            if (state["world"]["turn"], state["modal_state"], state["workshop_open"]) != (
                step["turn"], MODALS[view], view in ("workshop", "quote"),
            ):
                raise VisionError(f"Original queued upgrade view did not settle at {step['id']}")
            locations, quote = derive(driver, vision, frame, view, state, buttons, step, directory)
            current = dict(state, prototypes=prototypes, upgrade_quote=quote,
                           action=step["id"], screen=view, control=step.get("control"), locations=locations)
            if current == previous:
                return current
            previous = current
        except (VisionError, ValueError) as failure:
            previous = None
            last = failure
        time.sleep(.25)
    raise ProtocolError(f"Original queued upgrade checkpoint {step['id']} did not settle: {last}")


def capture(driver, observer, vision, directory, config, known):
    build = directory / "produce-source-unit"
    build.mkdir()
    terrain, source = individual.prepare_unit(driver, observer, vision, build, config["starting_energy_bonus"])
    trace = []
    for step in config["steps"]:
        control = step.get("control")
        if isinstance(control, dict):
            production_stock_original.double_click(driver, *control["double_click"])
        elif isinstance(control, str):
            START.base.raw_key(driver, control)
        elif control:
            driver.click(*control)
        if step.get("park"):
            pointer.move(driver, [20, 20])
        state = observe(driver, vision, directory, step)
        if not trace:
            fields = ("world", "energy", "human_base", "map_selection")
            if any(state[key] != known[key] for key in fields):
                raise ProtocolError("Fresh original source build differs from the frozen Workshop Upgrade")
        if [row["id"] for row in state["world"]["players"]] != list(range(1, 8)):
            raise ProtocolError("Original queued upgrade lost an observed faction")
        trace.append(state)
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    return terrain, source, {"trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original queued Workshop Upgrade case")
    case, = request["cases"]
    reference, known = frozen_build(case["input"]["starting_checkpoint"])
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-queued-upgrade-", dir=args.artifacts))
    print(f"Private original queued Workshop Upgrade captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        terrain, source, output = capture(driver, observer, vision, directory, case["input"], known)
        terrain_digest = hashlib.sha256(terrain).hexdigest()
        for key in ("executable_sha256", "assets_sha256", "engine_version"):
            if driver.metadata[key] != reference[key]:
                raise ProtocolError(f"Original queued upgrade differs from the build in {key}")
        if source != reference["gaian_source"] or terrain_digest != reference["map_sha256"]:
            raise ProtocolError("Original queued upgrade changed the earlier source fixture")
        fingerprint = hashlib.sha256(individual.fingerprint().encode("ascii") + earlier_queue.fingerprint().encode("ascii"))
        for path in (Path(__file__), CASES, REFERENCE, PAIR_CASES, Path(workshop.__file__), Path(pointer.__file__)):
            fingerprint.update(path.read_bytes())
        metadata = dict(driver.metadata, adapter_sha256=fingerprint.hexdigest(), contract=case["algorithm"],
                        source_adapter_sha256=reference["adapter_sha256"], map_sha256=terrain_digest,
                        gaian_source=source, ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original queued Workshop Upgrade failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
