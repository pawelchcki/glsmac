#!/usr/bin/env python3
"""Trace real Transport cargo commands and a Scout returning to Gaia's Landing."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import ingame_menu_locations_original as menus
from ui import spatial
from ui import workshop_naval_launch_original as launch
from ui import workshop_transport_cargo_contract as contract
from ui.vision import VisionError


CASES = Path(__file__).resolve().parent / "cases/design-workshop-transport-cargo.json"
STARTUP = launch.STARTUP
SPECIAL = launch.SPECIAL
UNIT_TABLE = launch.PRODUCTION.fixture_tools.UNIT_TABLE
UNIT_STRIDE = launch.PRODUCTION.fixture_tools.UNIT_STRIDE
BOARDING_WORD_OFFSET = 20
STACK_EDGE = (28, 80, 99)


def fingerprint():
    digest = hashlib.sha256(launch.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__), CASES, Path(menus.__file__), Path(menus.glyphs.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def observe_menu(image, reader):
    state = menus.observe(image, reader)
    if not state["headers"]:
        return []
    action, = [row for row in state["headers"] if row["label"] == "ACTION"]
    element = launch.element
    result = [
        element("main-menu", "menu", "Main menu", state["menu_bounds"], "painted-menu"),
        element("action-header", "option", action["label"], action["bounds"], "painted-control", "main-menu",
                selected=action["active"]),
        element("action-label", "text", action["label"], action["glyph_bounds"], "glyph-pixels", "action-header"),
    ]
    child = state["child"]
    if child is not None:
        if child["parent_index"] != 4:
            raise VisionError("Original Transport cargo opened another submenu")
        result.append(element("action-menu", "menu", "Action", child["bounds"], "painted-menu"))
        identities = {contract.BOARD_LABEL: "command-board", contract.UNLOAD_LABEL: "command-unload"}
        for row in child["rows"]:
            if row.get("label") not in identities:
                continue
            identity = identities[row["label"]]
            key_box = row["right_glyph_bounds"]
            if key_box is None:
                raise VisionError("Original Transport cargo command has no shortcut glyphs")
            key_color = next(color for color, tone in menus.glyphs.IngameMenuVision.FONTS.items() if tone == row["tone"])
            key = launch.text(image, tuple(key_box), key_color, reader.vision, compact=True)
            result.extend((
                element(identity, "option", row["label"], row["bounds"], "painted-control", "action-menu", tone=row["tone"]),
                element(f"{identity}-glyphs", "text", row["label"], row["glyph_bounds"], "glyph-pixels", identity),
                element(f"{identity}-shortcut", "text", key, key_box, "glyph-pixels", identity),
            ))
    return result


def hud(image, ocr, native):
    scout = native["map_selection"]["unit_runtime_id"] == 0
    selected, = [u for u in native["world"]["units"] if u["runtime_id"] == native["map_selection"]["unit_runtime_id"]]
    water = selected["x"] == 21
    green = launch.geometry.GREEN
    keys = (
        ("selected-unit", (29, 638, 118, 655), green),
        ("unit-stats", (32, 652, 118, 669), green),
        ("support", (12, 680, 125, 696), green),
        ("moves", (12, 696, 100, 710), green),
        ("orders", (12, 710, 100, 724) if scout else (12, 724, 100, 738), green),
        ("tile-terrain", (144, 621, 238, 636) if water else (144, 635, 238, 651), green),
        ("tile-height", (144, 635, 238, 651) if water else (144, 621, 238, 636), green),
        ("city-label", (429, 328, 595, 343), launch.MAP_NAME),
        ("year", (784, 726, 901, 741), launch.geometry.TEAL),
    )
    items = [SPECIAL.glyph(image, ocr, key, box, color, "cargo-hud") for key, box, color in keys]
    item_fields = [("tile-coordinates", (185, 678, 236, 696), True)]
    if not scout:
        item_fields.append(("cargo", (12, 710, 100, 724), False))
    for identity, box, compact in item_fields:
        label = launch.text(image, box, green, ocr, compact=compact)
        items.append(launch.element(identity, "text", label, launch.bounds(image, box, {green}), "glyph-pixels", "cargo-hud"))
    pixels = image.load()
    origins = [x for x in (143, 209, 275) if all(pixels[col, 707] == STACK_EDGE for col in range(x, x + 65))]
    if len(origins) != 1:
        raise VisionError("Original Transport cargo tile stack lacks a unique painted focus")
    left, = origins
    card_box = launch.bounds(image, (left, 706, left + 65, 756), {STACK_EDGE})
    items.append(launch.element("selected-stack-card", "option", selected["prototype_name"], card_box,
                                "painted-outline", "cargo-hud", selected=True))
    return launch.geometry.grouped(items, "Measured coastal unit and cargo HUD", "cargo-hud")


def live_state(driver):
    state, _ = launch.live_state(driver, "map")
    scout, = [row for row in state["world"]["units"] if row["owner"] == 1 and row["prototype_id"] == 2]
    memory = STARTUP.NativeMemory(driver)
    try:
        address = memory.address(UNIT_TABLE + scout["runtime_id"] * UNIT_STRIDE + BOARDING_WORD_OFFSET)
        state["scout_boarding_word"], = struct.unpack("<h", memory.read(address, 2))
    finally:
        memory.close()
    return state


def observe(driver, path, vision, menu_reader, phase):
    previous = None
    error = None
    deadline = time.monotonic() + 38
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            native = live_state(driver)
            with vision.Image.open(path) as frame:
                image = frame.convert("RGB")
            if image.size != tuple(launch.contract.FIXTURE["viewport"]):
                raise VisionError("Original Transport cargo requires the unscaled viewport")
            records = hud(image, vision.vision, native) + observe_menu(image, menu_reader)
            point = {"action": phase.action, "locations": {"space": spatial.VIEWPORT_SPACE,
                     "size": list(image.size), "elements": records}, **native}
            contract.validate_point(point, phase)
        except (ValueError, ProtocolError, VisionError) as failure:
            previous = None
            error = failure
        else:
            if point == previous:
                return point
            previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original Transport cargo checkpoint {phase.action} did not settle: {error}")


def drive(driver, step, previous):
    action = step.control
    if action in (contract.BOARD_LABEL, contract.UNLOAD_LABEL):
        commands = [r for r in previous["locations"]["elements"] if r["role"] == "option" and r["label"] == action
                    and r.get("tone") == "light"]
        if len(commands) != 1:
            raise ProtocolError(f"Original Transport cargo command is unavailable: {action}")
        left, top, right, bottom = commands[0]["bounds"]
        driver.click((left + right) // 2, (top + bottom) // 2)
    else:
        launch.coastal.COMPONENT.send_control(driver, action)


def prepare_dock(driver, observer, vision, directory):
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = launch.coastal.coastal_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, launch.contract.FIXTURE["reference_rng_seed"])
    last = None
    baseline = None
    for step in launch.contract.STEPS[:-1]:
        launch.drive(driver, vision, directory, step, last)
        last, designs = launch.observe(driver, directory / f"{step[0]}.png", vision, step, baseline)
        if baseline is None:
            baseline = designs
            coast = launch.coastal.coast_state(driver, last["world"])
    return terrain, coast


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    case, = load_request()["cases"]
    contract.validate_case(case)
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="transport-cargo-", dir=args.artifacts))
    print(f"Private original Transport cargo artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    menu_reader = menus.glyphs.IngameMenuVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = launch.coastal.prepare_source(driver)
        terrain, coast = prepare_dock(driver, observer, vision, directory)
        trace = []
        for step in contract.STEPS:
            drive(driver, step, trace[-1] if trace else None)
            trace.append(observe(driver, directory / f"{step.action}.png", vision, menu_reader, step))
            (directory / "cargo-trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        output = {"coast": coast, "trace": trace}
        contract.validate_output(output)
        if fingerprint() != initial:
            raise ProtocolError("Original Transport cargo observer changed during capture")
        metadata = dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        map_sha256=hashlib.sha256(terrain).hexdigest(), gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()
        menu_reader.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Transport cargo failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
