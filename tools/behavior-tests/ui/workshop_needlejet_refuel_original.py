#!/usr/bin/env python3
"""Observe original Needlejet fuel at Turn Complete on the verified first-flight fixture."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import spatial
from ui import workshop_needlejet_flight_original as flight
from ui import workshop_needlejet_refuel_contract as contract
from ui.vision import VisionError


CASES = Path(__file__).resolve().parent / "cases/design-workshop-needlejet-refuel.json"
SPECIAL = flight.SPECIAL
STARTUP = flight.STARTUP
ACTIVATED = {(120, 164, 212), (104, 140, 196)}
FUEL_REGION = (40, 722, 109, 738)
FUEL_COLORS = ((0, 255, 0), (255, 255, 0))


def fingerprint():
    digest = hashlib.sha256(flight.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def painted_turn(image, ocr):
    return [
        flight.element("turn-button", "button", "TURN COMPLETE",
                       flight.bounds(image, (780, 569, 1019, 598), {(228, 104, 24)}),
                       "painted-outline", "flight-hud"),
        SPECIAL.glyph(image, ocr, "turn-label", (804, 574, 988, 593), (228, 104, 24), "turn-button"),
    ]


def confirmation(image, ocr):
    title = SPECIAL.glyph(image, ocr, "heading", (414, 263, 613, 281), SPECIAL.BLUE, "heading-panel")
    records = [
        flight.element("confirmation", "dialog", title["label"],
                       flight.bounds(image, (262, 251, 761, 546), {spatial.FRAME_GREEN}), "painted-outline"),
        flight.element("heading-panel", "panel", "Heading",
                       flight.bounds(image, (263, 256, 759, 286), {SPECIAL.OUTLINE}),
                       "painted-frame", "confirmation"),
        title,
        flight.element("prompt-panel", "panel", "Turn confirmation",
                       flight.bounds(image, (265, 284, 757, 336), {SPECIAL.OUTLINE}),
                       "painted-frame", "confirmation"),
        SPECIAL.glyph(image, ocr, "prompt-first-line", (269, 291, 750, 309), SPECIAL.BLUE, "prompt-panel"),
        SPECIAL.glyph(image, ocr, "prompt-second-line", (269, 309, 572, 328), SPECIAL.BLUE, "prompt-panel"),
    ]
    for name, box, label_box, sample in (
        ("cancel", (270, 338, 750, 361), (273, 342, 363, 359), (700, 348)),
        ("yes", (270, 361, 750, 385), (272, 363, 400, 381), (700, 372)),
    ):
        label = flight.text(image, label_box, SPECIAL.BLACK, ocr)
        ink = flight.element(f"{name}-label", "text", label, flight.bounds(image, label_box, {SPECIAL.BLACK}),
                             "glyph-pixels", name)
        records.append(flight.element(name, "option", label, flight.bounds(image, box, spatial.CONTROL_FILL),
                                      "painted-control", "confirmation", selected=image.getpixel(sample) in ACTIVATED))
        records.append(ink)
    ok, label = SPECIAL.buttons(image, ocr, (("ok", (270, 389, 750, 415), (498, 393, 529, 412)),))
    records.extend((dict(ok, parent="confirmation"), label))
    return records


def flight_hud(image, ocr):
    colors = {color for _, color in image.crop(FUEL_REGION).getcolors()}
    fuels = [color for color in FUEL_COLORS if color in colors]
    if len(fuels) != 1:
        raise VisionError("Original Needlejet fuel lacks a unique visible color")
    color, = fuels
    green = flight.geometry.GREEN
    head = SPECIAL.glyph(image, ocr, "unit-name-line-one", (28, 637, 118, 655), green, "flight-hud")
    tail_region = (28, 654, 118, 669)
    tail = flight.element("unit-name-line-two", "text", flight.text(image, tail_region, green, ocr),
                          flight.bounds(image, tail_region, {green}), "glyph-pixels", "flight-hud")
    records = [
        head, tail,
        SPECIAL.glyph(image, ocr, "home-base", (12, 695, 125, 710), green, "flight-hud"),
        SPECIAL.glyph(image, ocr, "moves", (12, 710, 103, 723), green, "flight-hud"),
        SPECIAL.glyph(image, ocr, "fuel-caption", (11, 723, 42, 737), green, "flight-hud"),
        flight.element("visible-fuel", "text", flight.text(image, FUEL_REGION, color, ocr, compact=True),
                       flight.bounds(image, FUEL_REGION, {color}), "glyph-pixels", "flight-hud", rgb=list(color)),
        flight.element("tile-coordinates", "text", flight.text(image, (185, 678, 236, 696), green, ocr, compact=True),
                       flight.bounds(image, (185, 678, 236, 696), {green}), "glyph-pixels", "flight-hud"),
        SPECIAL.glyph(image, ocr, "mission-year", (784, 723, 900, 742), (60, 148, 124), "flight-hud"),
        *painted_turn(image, ocr),
    ]
    return flight.geometry.grouped(records, "Measured Needlejet turn and flight HUD", "flight-hud")


def render_state(image, vision, dialog):
    if image.size != tuple(flight.contract.FIXTURE["viewport"]):
        raise VisionError("Original Needlejet refueling requires the unscaled viewport")
    records = flight_hud(image, vision.vision)
    if dialog:
        records.extend(confirmation(image, vision.vision))
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, path, vision, phase):
    action = phase.action
    previous = None
    diagnostic = None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            state, _ = flight.live_state(driver, "map")
            if state["world"]["turn"] > phase.turn:
                raise ProtocolError(f"Original Needlejet exceeded the requested turn at {action}")
            with vision.Image.open(path) as image:
                locations = render_state(image.convert("RGB"), vision, phase.choice is not None)
            point = {"action": action, "locations": locations, **state}
            contract.validate_point(point, phase)
        except (ProtocolError, VisionError, ValueError) as error:
            previous = None
            diagnostic = error
        else:
            if point == previous:
                return point
            previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original Needlejet checkpoint {action} did not settle: {diagnostic}")


def capture(args, case, directory):
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = flight.aircraft.prepare_source(driver)
        terrain, _ = flight.capture(driver, observer, vision, directory)
        points = []
        for phase in contract.plan(case):
            flight.aircraft.COMPONENT.send_control(driver, phase.control)
            points.append(observe(driver, directory / f"{phase.action}.png", vision, phase))
            (directory / "fuel-trace-progress.json").write_text(json.dumps(points, indent=2) + "\n")
        output = {"trace": points}
        contract.validate_output(output, case)
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(), gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        contract.validate_case(case)
    if not cases:
        raise ProtocolError("Original Needlejet refuel requires a declared case")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    session = Path(tempfile.mkdtemp(prefix="needlejet-refuel-", dir=args.artifacts))
    print(f"Private original Needlejet refuel artifacts: {session}", file=sys.stderr, flush=True)
    reference = None
    rows = []
    for case in cases:
        directory = session / case["id"]
        directory.mkdir()
        metadata, output = capture(args, case, directory)
        if reference is not None and metadata != reference:
            raise ProtocolError("Original Needlejet refuel case fixtures differ")
        reference = metadata
        rows.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("Original Needlejet fuel observer changed during capture")
    contract.validate_pair({row["id"]: row["output"] for row in rows})
    write_response(dict(reference, contract=contract.ALGORITHM, adapter_sha256=initial), rows)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Needlejet refuel failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
