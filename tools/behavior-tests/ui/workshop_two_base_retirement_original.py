#!/usr/bin/env python3
"""Observe original Retire for two built units and two cities using the design."""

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
from ui import spatial
from ui import workshop_built_retirement_original as retired
from ui import workshop_two_base_upgrade_original as two_base
from ui.save_load_locations_original import bounds, element
from ui.vision import VisionError, consensus


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-two-base-retirement.json"
REFERENCE = HERE / "observations/smacx-gog-2.0-design-workshop-two-base-upgrade.json"
START = two_base.START
WORKSHOP = two_base.WORKSHOP
QUEUE = two_base.QUEUE
CITY = two_base.CITY
NAVAL = two_base.funded.earlier_queue.NAVAL
STOCKPILE = -69
PROJECTS = {STOCKPILE: "STOCKPILE ENERGY", **two_base.PROJECTS}
MODAL = {"map": 0, "city": 0, "queue": 1, "workshop": 1, "dialog": 2}


def paired_reference(checkpoint):
    suite = read_json(two_base.CASES)
    reference = read_json(REFERENCE)
    observed, = validate_observations(reference, suite).values()
    setup, = suite["cases"]
    controls = setup["input"]["steps"]
    cutoff, = [i + 1 for i, row in enumerate(controls) if row["id"] == checkpoint]
    if reference["repeat"] != 2 or checkpoint != "select-built-source":
        raise ProtocolError("Original two-base Retire needs the two recorded built and queued source units")
    return dict(setup["input"], steps=controls[:cutoff]), observed["trace"][:cutoff], reference["reference"]


def city_locations(image, ocr, state, step):
    city, = [row for row in state["cities"] if row["id"] == step["city"]]
    title = WORKSHOP.glyph(image, ocr, "city-name", (303, 585, 716, 616), (16, 228, 0), "city")
    if title["label"] != city["name"].upper():
        raise VisionError(f"Original retirement city is not {city['name']}")
    ink = (235, 235, 235) if city["current"] == STOCKPILE else two_base.funded.BLUE
    project, project_box = NAVAL.coastal.stacked_label(image, ocr, (9, 636, 135, 673), ink)
    if project != PROJECTS[city["current"]]:
        raise VisionError(f"Original retirement city project differs from the native current project: {project}")
    panel = bounds(image, (139, 570, 242, 713), {CITY.OUTLINE, CITY.INSET})
    items = [
        title,
        element("active-project", "text", project, project_box, "glyph-pixels", "city"),
        element("waiting-queue", "panel", "Waiting queue", panel, "painted-frame", "city"),
    ]
    for name, search in (("previous-city", (266, 584, 292, 620)), ("next-city", (731, 584, 757, 620))):
        area = bounds(image, search, spatial.CONTROL_FILL | {(92, 124, 188)})
        items.append(element(name, "button", None, area, "painted-control", "city"))
    for name, search, caption in (
        ("queue", (140, 571, 240, 596), (151, 578, 226, 593)),
        ("change", (139, 713, 239, 735), (152, 719, 226, 732)),
        ("hurry", (139, 735, 239, 757), (152, 739, 226, 754)),
    ):
        label = WORKSHOP.glyph(image, ocr, f"{name}-label", caption, WORKSHOP.BLACK, name)
        if label["label"] != name.upper():
            raise VisionError("Original retirement city control caption differs")
        items.extend((element(name, "button", label["label"], bounds(image, search, spatial.CONTROL_FILL),
                              "painted-control", "city"), label))
    focus = []
    for index, top in enumerate(range(598, 710, 14)):
        native_id = city["waiting"][index] if index < len(city["waiting"]) else None
        selected = image.getpixel((150, top)) in CITY.SELECTED_TAB
        color = WORKSHOP.BLACK if selected else (QUEUE.FILLED_INK if native_id is not None else QUEUE.EMPTY_INK)
        label = QUEUE.report.text_geometry(image, ocr, (149, top + 2, 231, top + 14), color)
        expected = f"{index + 1}. {PROJECTS[native_id] if native_id is not None else 'EMPTY SLOT'}"
        if label["text"] != expected:
            raise VisionError(f"Original retirement waiting row differs from native item: {label['text']}")
        identity = f"waiting-{index + 1}"
        items.append(element(identity, "text", expected, label["bounds"], "glyph-pixels", "waiting-queue",
                             native_id=native_id, selected=selected))
        if selected:
            focus.append(index + 1)
            items.append(element(f"{identity}-focus", "selection-highlight", expected,
                                 bounds(image, (143, top, 239, top + 14), CITY.SELECTED_TAB),
                                 "painted-highlight", "waiting-queue", selected=True))
    if len(focus) != int(step["screen"] == "queue"):
        raise VisionError("Original retirement waiting-row focus differs")
    return NAVAL.geometry.grouped(items, city["name"], "city")


def map_locations(image, ocr, state):
    x, y = state["camera"]["target_tile"]
    items = []
    city_ink = (16, 228, 0)
    for city in state["cities"]:
        if city["owner"] != 1:
            continue
        base = state["world"]["bases"][city["id"]]
        center = 528 + 48 * (base["x"] - x)
        top = 328 + 24 * (base["y"] - y)
        title = WORKSHOP.glyph(image, ocr, f"map-city-{city['id']}", (center - 88, top, center + 88, top + 14),
                               city_ink, "map")
        if title["label"] == "GARDEN UI PARADISE":
            title["label"] = "GARDEN OF PARADISE"
        search = (center - 88, title["bounds"][3], center + 88, top + 28)
        mask = two_base.STOCK.label_mask(image, search, city_ink, ocr)
        if mask is None:
            raise VisionError("Original retirement map project has no painted ink")
        readings = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS))
                    for scale in (3, 4, 5)]
        label = consensus([reading.strip("(){}[] I").replace("STOCKOILE", "STOCKPILE").replace("ENERPY", "ENERGY")
                           for reading in readings])
        project = element(f"map-project-{city['id']}", "text", label, bounds(image, search, {city_ink}),
                          "glyph-pixels", "map")
        if title["label"] != city["name"].upper() or project["label"] not in PROJECTS.values():
            raise VisionError(f"Original retirement map labels could not be read for {city['name']}")
        project["native_id"] = city["current"]
        items.extend((title, project))
    for identity, box, color in (
        ("map-menu", (16, 526, 105, 551), two_base.funded.ORANGE),
        ("year", (784, 726, 901, 741), NAVAL.geometry.TEAL),
        ("credits", (784, 741, 898, 756), NAVAL.geometry.TEAL),
    ):
        items.append(WORKSHOP.glyph(image, ocr, identity, box, color, "map"))
    items[-1]["label"] = items[-1]["label"].replace("ENEROY:", "ENERGY:")
    return NAVAL.geometry.grouped(items, "Measured original map after two-city Retire", "map")


def render(driver, frame, image, vision, state, footer, step):
    ocr = vision.vision
    screen = step["screen"]
    if screen in ("city", "queue"):
        items = city_locations(image, ocr, state, step)
        if screen == "queue":
            items.extend(two_base.production_locations(image, ocr, state["picker"], footer, screen))
    elif screen == "dialog":
        items = retired.retirement_dialog(image, ocr)
        selected = [row["id"] for row in items if row["role"] == "option" and row["selected"]]
        if selected != [step["selected"]]:
            raise VisionError("Original Retire warning does not have the declared focused response")
    elif screen == "workshop":
        items, _ = WORKSHOP.workshop_layout(driver, frame, image, vision)
        if step.get("usage"):
            items.extend((
                WORKSHOP.glyph(image, ocr, "active-count", (127, 609, 244, 623), NAVAL.geometry.GREEN),
                WORKSHOP.glyph(image, ocr, "production-count", (127, 623, 244, 638), NAVAL.geometry.GREEN),
            ))
        if step.get("vacated"):
            roster = retired.SPECIAL.NESTED
            selected = [cell for cell in roster.roster_cells(image, image.load()) if cell["highlighted"]]
            if len(selected) != 1:
                raise VisionError("Original Retire does not highlight a single vacated slot")
            cell, = selected
            left, top, right, _ = cell["bounds"]
            region = (left + 2, top + 2, right, top + 18)
            label = WORKSHOP.glyph(image, ocr, "vacated-label", region, roster.ROSTER_GLYPH, "vacated-slot")
            items.extend((
                element("vacated-slot", "option", label["label"], cell["bounds"], "painted-frame", "workshop",
                        selected=True),
                label,
            ))
    else:
        items = map_locations(image, ocr, state)
    return {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "elements": items}


def observe(driver, vision, directory, step):
    frame = directory / f"{step['id']}.png"
    screen = step["screen"]
    previous, diagnostic = None, None
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            state, footer = two_base.all_native(driver, step)
            if (state["world"]["turn"], state["modal_state"], state["workshop_open"]) != (
                5, MODAL[screen], screen in ("workshop", "dialog"),
            ):
                raise VisionError("Original two-city Retire screen or year has not settled")
            if state["editor"] != {"active": False, "used": True}:
                raise ProtocolError("Original two-city Retire requires an inactive editor after fixture setup")
            with vision.Image.open(frame) as source:
                if source.size != (1024, 768):
                    raise VisionError("Original two-city Retire requires an unscaled viewport")
                locations = render(driver, frame, source.convert("RGB"), vision, state, footer, step)
            point = dict(state, action=step["id"], screen=screen, city=step.get("city"),
                         controls=step.get("controls", []), locations=locations)
        except (VisionError, ValueError) as failure:
            previous, diagnostic = None, failure
        else:
            if point == previous:
                return point
            previous = point
        time.sleep(.25)
    raise ProtocolError(f"Original two-city Retire checkpoint {step['id']} did not settle: {diagnostic}")


def capture(driver, observer, vision, directory, config):
    prefix, expected, paired = paired_reference(config["start_checkpoint"])
    fixture_directory = directory / "two-city-preparation"
    fixture_directory.mkdir()
    terrain, source, known, prepared = two_base.capture(driver, observer, vision, fixture_directory, prefix)
    if prepared != expected:
        raise ProtocolError("Fresh preparation differs from the original two-city built units and queues")
    starting_point = dict(prepared[-1])
    del starting_point["upgrade_quote"]
    trace = [starting_point]
    for step in config["steps"]:
        for control in step["controls"]:
            if isinstance(control, str):
                START.base.raw_key(driver, control)
            else:
                driver.click(*control)
        two_base.funded.pointer.move(driver, [20, 20])
        point = observe(driver, vision, directory, step)
        if [player["id"] for player in point["world"]["players"]] != list(range(1, 8)):
            raise ProtocolError("Original two-city Retire lost a recorded faction")
        trace.append(point)
        (directory / "retire-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    return terrain, source, known, paired, trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared two-city original Retire case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-two-base-retirement-", dir=args.artifacts))
    print(f"Private original Retire captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        terrain, source, known, paired, trace = capture(driver, observer, vision, directory, case["input"])
        digest = hashlib.sha256(terrain).hexdigest()
        if (digest != paired["map_sha256"] or source != paired["gaian_source"]
                or any(driver.metadata[key] != paired[key]
                       for key in ("executable_sha256", "assets_sha256", "engine_version"))):
            raise ProtocolError("Original Retire does not match the two-city reference binary or fixture")
        fingerprint = hashlib.sha256(two_base.funded.individual.fingerprint().encode("ascii"))
        for file in (Path(__file__), CASES, REFERENCE, two_base.CASES, Path(two_base.__file__), Path(retired.__file__)):
            fingerprint.update(file.read_bytes())
        metadata = dict(driver.metadata, adapter_sha256=fingerprint.hexdigest(), contract=case["algorithm"],
                        map_sha256=digest, gaian_source=source, source_adapter_sha256=known["adapter_sha256"],
                        paired_adapter_sha256=paired["adapter_sha256"],
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": {"trace": trace}}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original two-city Workshop Retire failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
