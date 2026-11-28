#!/usr/bin/env python3
"""Observe original Energy Banks locations and reserves across one actual turn."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_opening_original as opening, original
from ui import laboratory_locations_original as lab, social_engineering_original as social
from ui import spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/energy-banks-locations.json"
SIZE = (1024, 768)
BRIGHT = {(16, 228, 0)}
DARK = {(88, 140, 44)}
BLUE = {(104, 140, 196)}
FRAME = {(49, 78, 44)}
ICONS = {(53, 61, 115), (17, 49, 79), (92, 124, 188), (120, 164, 212)}


def read_savings(driver):
    memory = original.NativeMemory(driver)
    try:
        return {
            str(owner): memory.image_word(social.FACTION_ENERGY + social.FACTION_STRIDE * owner, signed=True)
            for owner in range(1, 8)
        }
    finally:
        memory.close()


def read_panel(image, ocr, reserves):
    image = image.convert("RGB")
    if image.size != SIZE:
        raise ProtocolError("Original Energy Banks requires the declared viewport")
    elements = {}

    def paint(identity, region, colors, measurement):
        bounds = spatial.measure_bounds(image, region, lambda pixel: pixel in colors)
        elements[identity] = {"bounds": bounds, "measurement": measurement}

    def text(identity, search, colors, token=None):
        label, bounds = lab.text_from_palette(image, ocr, search, colors, (4, 5, 6))
        if token is not None and token not in label:
            raise VisionError(f"Original Energy Banks {identity} text differs: {label}")
        elements[identity] = {"bounds": bounds, "measurement": "glyph-pixels", "text": label}
        return label

    text("caption", (392, 9, 632, 27), BLUE, "BUDGET")
    text("summary-title", (306, 33, 398, 50), BLUE, "SUMMARY")
    text("base-budget-title", (585, 33, 765, 50), BLUE, "LANDING")
    text("expenditures-title", (39, 575, 210, 592), BLUE, "EXPENDITURES")
    text("maintenance-title", (820, 575, 981, 592), BLUE, "MAINTENANCE")
    text("allocation-title", (415, 584, 701, 603), BLUE, "ENERGY ALLOCATION")
    for identity, region, colors in (
        ("report-frame", (188, 5, 836, 505), FRAME),
        ("header-frame", (192, 8, 832, 30), {(59, 90, 51)}),
        ("summary-title-frame", (192, 30, 513, 52), {(59, 90, 51)}),
        ("base-budget-title-frame", (513, 30, 832, 52), {(59, 90, 51)}),
        ("summary-pane", (192, 53, 513, 501), {(35, 59, 34)}),
        ("base-budget-pane", (513, 53, 832, 501), {(35, 59, 34)}),
        ("expenditures-pane", (4, 568, 242, 762), FRAME),
        ("allocation-pane", (264, 578, 761, 680), FRAME),
        ("maintenance-pane", (781, 569, 1019, 763), FRAME),
        ("navigation-frame", (243, 700, 765, 762), FRAME),
    ):
        paint(identity, region, colors, "painted-frame")

    for identity, top, bottom in (
        ("reserves", 58, 75), ("total-income", 86, 102), ("total-maintenance", 102, 116),
        ("total-loan", 116, 132), ("net-income", 142, 159),
    ):
        paint(f"{identity}-label", (196, top, 355, bottom), BRIGHT, "glyph-pixels")
        paint(f"{identity}-value", (451, top, 507, bottom), BRIGHT, "glyph-pixels")
    rendered_reserves = text("reserves-value", (451, 58, 507, 75), BRIGHT)
    if not rendered_reserves.isdecimal() or int(rendered_reserves) != reserves:
        raise VisionError("Original Energy Banks reserves disagree with the native faction value")
    values = {"reserves": int(rendered_reserves)}

    for identity, region, colors in (
        ("facility-label", (515, 54, 740, 71), DARK),
        ("facility-cost", (799, 55, 829, 71), DARK),
        ("total-cost-label", (515, 88, 740, 105), BRIGHT),
        ("total-cost-value", (799, 88, 829, 105), BRIGHT),
        ("city-expenses-label", (12, 594, 147, 614), BRIGHT),
        ("city-expenses-value", (149, 594, 236, 614), BRIGHT),
        ("maintenance-facility", (786, 594, 944, 614), DARK),
        ("maintenance-rate", (949, 594, 1014, 614), DARK),
        ("allocation-reserves", (484, 601, 632, 619), DARK),
    ):
        paint(identity, region, colors, "glyph-pixels")
    for index, left in enumerate(range(260, 516, 42)):
        paint(f"report-icon-{index}", (left, 711, left + 36, 751), ICONS, "painted-icon")
    for identity, region, ink in (
        ("datalinks", (262, 508, 512, 534), (342, 512, 430, 529)),
        ("close", (513, 508, 761, 534), (606, 512, 668, 529)),
    ):
        paint(identity, region, spatial.CONTROL_FILL, "painted-control")
        text(f"{identity}-label", ink, {(0, 0, 0)}, identity.upper())
    return {"budget_values": values, "elements": elements}


def settled(driver, path, vision, world, balances, visible):
    previous = object()
    last_error = "waiting for original energy report"
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            with vision.Image.open(path) as image:
                if visible:
                    panel = read_panel(image, vision.vision, balances["1"])
                else:
                    vision.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
                    panel = None
            if original.native(driver) != world or read_savings(driver) != balances:
                raise ProtocolError("Original budget navigation changed the settled native world or reserves")
            if panel == previous:
                return panel
            previous = panel
            last_error = "Original Energy Banks locations have not settled"
        except VisionError as error:
            previous = object()
            last_error = str(error)
        time.sleep(.25)
    raise VisionError(f"Original Energy Banks observation {path.name} timed out: {last_error}")


def capture(driver, observer, vision, case, directory):
    maps = driver.work / "game/maps"
    for old_map in maps.iterdir():
        if old_map.is_file() and old_map.suffix.lower() == ".mp":
            old_map.unlink()
    map_data = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)
    world = original.setup(driver, observer, vision, directory, case["input"]["seed"])
    reserves = read_savings(driver)
    trace = []
    for stage in case["input"]["steps"]:
        identity, action, turn = stage["id"], stage.get("action"), stage["turn"]
        if action == "hold":
            original.timing.hold_units(driver)
            opening.wait_turn_complete(driver, vision, directory / "hold-ready.png")
            world = original.stable(driver, vision, directory / "hold-native.png", 35, turn)
            reserves = read_savings(driver)
        elif action == "advance":
            world = opening.next_turn(driver, vision, directory, "actual-turn-advance", turn)
            reserves = read_savings(driver)
        for xy in stage.get("clicks", []):
            driver.click(*xy)
        if world["turn"] != turn:
            raise ProtocolError("Original Energy Banks advanced beyond the declared turn")
        report = settled(driver, directory / f"{identity}.png", vision, world, reserves, stage["visible"])
        trace.append({"id": identity, "world": world, "reserves": reserves, "report": report})
    return {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "trace": trace}, hashlib.sha256(map_data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Energy Banks location case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original energy captures: {directory}", file=sys.stderr, flush=True)
    sources = (Path(__file__), CASES, Path(spatial.__file__), Path(lab.__file__), Path(social.__file__))
    fingerprint = hashlib.sha256(b"".join(source.read_bytes() for source in sources)
                                 + opening.fingerprint().encode()).hexdigest()
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        try:
            output, map_hash = capture(driver, observer, vision, case, directory)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint, map_sha256=map_hash,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    finally:
        vision.vision.close()
        observer.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
