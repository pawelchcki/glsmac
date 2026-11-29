#!/usr/bin/env python3
"""Observe original production of the automatically generated Recon Rover."""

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

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_production_original as unit_native
from state_trace import rendered_world_original as map_native
from ui import spatial
from ui import workshop_auto_design_proposal_yes_original as proposal
from ui import workshop_research_auto_design_original as research
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-auto-recon-production.json"
PREFIX = HERE / "observations/smacx-gog-2.0-design-workshop-auto-design-proposal-yes.json"
PREFIX_SHA256 = "7914074dc404db4433063522b99d7051fcab8041fc1c2770109bfada7a79ee2e"
START = research.START
GREEN = (116, 156, 56)
MAP_GREEN = (16, 228, 0)
BLUE = (53, 61, 115)
TEAL = (60, 148, 124)
ORANGE = (228, 104, 24)


def frozen_prefix(config):
    suite = read_json(proposal.CASES)
    case, = suite["cases"]
    if config["prefix"] != case["id"]:
        raise ProtocolError("The Recon Rover production case requires the original accepted proposal")
    record = read_json(PREFIX)
    if hashlib.sha256(PREFIX.read_bytes()).hexdigest() != PREFIX_SHA256 or record["repeat"] != 2:
        raise ProtocolError("The independently repeated proposal recording differs")
    output = validate_observations(record, suite)[case["id"]]
    _, fixture, paired = proposal.paired_sources(case["input"])
    return record["reference"], output, fixture, paired


def state(driver, screen):
    point = research.current_state(driver, screen)
    world = point["world"]
    city, = [row for row in world["bases"] if row["owner"] == 1]
    unit_native.read_home_bases(driver, world["units"])
    memory = START.NativeMemory(driver)
    try:
        camera_address = memory.address(map_native.MAP_CONSOLE + map_native.CAMERA_FIELDS)
        camera = struct.unpack("<11i", memory.read(camera_address, 44))
        point["camera"] = {
            "zoom_factor": camera[0], "target_tile_xy": list(camera[1:3]), "top_left_tile_xy": list(camera[3:5]),
            "pixel_origin_xy": list(camera[5:7]), "pixels_per_tile_xy": [camera[7], camera[9]],
        }
        city_address = memory.address(map_native.BASES_ADDRESS + city["runtime_id"] * map_native.BASE_RECORD_BYTES)
        point["city_name"] = memory.text(city_address + map_native.BASE_NAME_OFFSET)
        map_layout = research.obsolete.production
        point["map_selection"] = {
            "mode": memory.image_word(map_layout.MAP_MODE, signed=True),
            "unit_runtime_id": memory.image_word(map_layout.MAP_SELECTION, signed=True),
        }
    finally:
        memory.close()
    point["source_garrison"] = [
        row["runtime_id"] for row in world["units"]
        if (row["owner"], row["x"], row["y"]) == (city["owner"], city["x"], city["y"])
    ]
    return point


def render_city(image, ocr):
    items = research.city_layout(image, ocr)
    queue = research.glyph(image, ocr, "queue-label", (152, 576, 225, 594), research.BLACK, "queue-control")
    items.extend((
        research.glyph(image, ocr, "active-project", (12, 638, 130, 656), BLUE),
        research.glyph(image, ocr, "project-turns", (28, 724, 113, 744), (68, 100, 160)),
        element("mineral-grid", "panel", "Production mineral boxes",
                bounds(image, (16, 658, 128, 723), {(231, 235, 231), (176, 212, 235),
                                                    (120, 164, 212), (92, 124, 188)}), "painted-grid-cells"),
        element("queue-control", "button", queue["label"],
                bounds(image, (141, 574, 240, 596), spatial.CONTROL_FILL), "painted-control"),
        queue,
    ))
    for index in range(8):
        top = 598 + index * 14
        items.append(research.glyph(image, ocr, f"queue-slot-{index + 1}", (144, top, 233, top + 14),
                                    (36, 91, 110)))
    return items


def selected_unit(image, ocr, born, on_map):
    items = [
        research.glyph(image, ocr, "selected-unit", (24, 635, 129, 653), GREEN),
        research.glyph(image, ocr, "selected-unit-stats", (26, 653, 124, 668), GREEN),
        research.glyph(image, ocr, "mission-year", (784, 725, 901, 741), TEAL),
    ]
    if born:
        coordinates = (181, 677, 238, 696)
        items.extend((
            research.glyph(image, ocr, "selected-unit-home", (12, 680, 133, 696), GREEN),
            research.glyph(image, ocr, "selected-unit-moves", (12, 696, 130, 710), GREEN),
            element("tile-coordinates", "text", text(image, coordinates, GREEN, ocr, compact=True),
                    bounds(image, coordinates, {GREEN}), "glyph-pixels"),
        ))
        # Active craft and tile-stack cards are indexed by their independently
        # visible stats glyphs. The preview textures animate within these boxes.
        if on_map:
            for name, box in (("stack-recon", (218, 742, 270, 755)),
                              ("stack-scout", (281, 742, 333, 755))):
                items.append(research.glyph(image, ocr, name, box, (235, 235, 235)))
    return items


def render_map(image, ocr, born):
    items = [
        research.glyph(image, ocr, "map-menu", (17, 527, 105, 551), ORANGE),
        research.glyph(image, ocr, "map-city", (484, 325, 582, 343), MAP_GREEN),
        research.glyph(image, ocr, "map-city-project", (484, 344, 582, 357), MAP_GREEN),
        element("turn-complete", "button", "TURN COMPLETE",
                bounds(image, (782, 571, 1017, 597), {ORANGE}), "painted-pixels"),
        research.glyph(image, ocr, "turn-complete-label", (802, 576, 992, 594), ORANGE),
    ]
    return [*items, *selected_unit(image, ocr, born, on_map=True)]


def render_breakthrough(image, ocr):
    blue = (104, 140, 196)
    green = (88, 140, 44)
    regions = (
        ("breakthrough-caption", (314, 100, 711, 123), blue),
        ("breakthrough-technology", (361, 129, 666, 175), green),
        ("base-facilities", (270, 346, 495, 365), blue),
        ("technologies", (540, 346, 744, 365), blue),
        ("unit-advances", (283, 447, 489, 467), blue),
        ("miscellaneous", (542, 447, 749, 467), blue),
        ("pressure-dome", (252, 370, 418, 388), blue),
        ("doctrine-initiative", (513, 370, 756, 388), blue),
        ("doctrine-air-power", (513, 388, 756, 405), blue),
        ("adaptive-doctrine", (513, 405, 756, 420), blue),
        ("foil", (252, 471, 426, 488), blue),
        ("troop-transport", (252, 489, 485, 505), blue),
        ("transport-foil", (252, 506, 466, 522), blue),
    )
    items = [element("breakthrough", "dialog", "Doctrine: Flexibility",
                     bounds(image, (240, 87, 785, 682), {(73, 108, 61)}), "painted-frame")]
    items.extend(research.glyph(image, ocr, name, box, color, "breakthrough") for name, box, color in regions)
    items.append(element("technology-emblem", "image", "Doctrine: Flexibility",
                         bounds(image, (406, 176, 616, 339), {green}),
                         "painted-illustration-pixels", "breakthrough"))
    items.append(element("breakthrough-ok", "button", "OK",
                         bounds(image, (250, 647, 775, 674), spatial.CONTROL_FILL), "painted-control", "breakthrough"))
    items.append(research.glyph(image, ocr, "breakthrough-ok-label", (470, 649, 553, 669), research.BLACK,
                                "breakthrough-ok"))
    return items


def observe(driver, vision, directory, step):
    action, screen = step["id"], step["screen"]
    frame = directory / f"{action}.png"
    deadline = time.monotonic() + 40
    previous = None
    last = None
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            actual = state(driver, screen)
            if actual["world"]["turn"] != step["turn"]:
                raise VisionError(f"Original turn differs: {actual['world']['turn']}")
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
                if image.size != (1024, 768):
                    raise VisionError("Recon Rover production requires the original unscaled viewport")
                ocr = vision.vision
                if screen == "city":
                    items = render_city(image, ocr)
                elif screen == "map":
                    items = render_map(image, ocr, step.get("born", False))
                elif screen == "breakthrough":
                    items = render_breakthrough(image, ocr)
                else:
                    loc, _ = research.render(driver, frame, image, vision, screen, actual, step.get("variant"))
                    items = loc["elements"]
                if step.get("born") and screen in ("breakthrough", "proposals", "goals"):
                    items.extend(selected_unit(image, ocr, True, on_map=False))
                if step.get("notice"):
                    items.append(research.glyph(image, ocr, "production-notice", (291, 585, 510, 603), TEAL))
            point = dict(actual, action=action, screen=screen, control=step.get("control"),
                         locations={"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "elements": items})
            if previous == point:
                return point
            previous = point
        except (VisionError, ValueError) as failure:
            previous = None
            last = failure
        time.sleep(.25)
    raise ProtocolError(f"Original Recon Rover production did not settle at {action}: {last}")


def capture(driver, observer, vision, directory, fixture, paired, known, steps):
    source, actual = proposal.capture(driver, observer, vision, directory, fixture, paired)
    if actual != known:
        raise ProtocolError("Fresh original setup differs from the frozen affirmative proposal route")
    trace = []
    last = None
    for step in steps:
        control = step.get("control")
        if control is not None:
            proposal.send(driver, control)
        point = observe(driver, vision, directory, step)
        world = point["world"]
        if last is not None and world["turn"] == last["world"]["turn"]:
            for key in ("bases", "players", "units", "map"):
                if key not in step.get("allow_world_change", ()) and world[key] != last["world"][key]:
                    raise ProtocolError(f"Unexpected original same-turn change to {key} at {step['id']}")
        trace.append(point)
        last = point
        (directory / "recon-production-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    return source, {"prefix_sha256": PREFIX_SHA256, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Recon Rover production case")
    case, = request["cases"]
    reference, output, fixture, paired = frozen_prefix(case["input"])
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-auto-recon-production-", dir=args.artifacts))
    print(f"Private original Recon Rover production captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        source, trace = capture(driver, observer, vision, directory, fixture, paired, output, case["input"]["steps"])
        for key in ("assets_sha256", "executable_sha256", "engine_version"):
            if driver.metadata[key] != reference[key]:
                raise ProtocolError(f"Original Recon Rover production changes paired {key}")
        if any(source[key] != reference[key] for key in source):
            raise ProtocolError("Original Recon Rover production changed the source fixture")
        fingerprint = hashlib.sha256()
        for file in (Path(__file__), CASES, PREFIX, Path(proposal.__file__), Path(research.__file__),
                     Path(unit_native.__file__), Path(map_native.__file__)):
            fingerprint.update(file.read_bytes())
        metadata = dict(driver.metadata, contract=case["algorithm"], **source,
                        adapter_sha256=fingerprint.hexdigest(), prefix_adapter_sha256=reference["adapter_sha256"],
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": trace}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original automatic Recon Rover production failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
