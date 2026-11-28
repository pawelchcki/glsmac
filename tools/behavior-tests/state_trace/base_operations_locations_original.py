#!/usr/bin/env python3
"""Read the painted and native first-city Base Operations report."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, write_response
from state_trace import original
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import spatial
from ui.vision import VisionError, consensus


CASES = Path(__file__).with_name("cases") / "base-operations-locations.json"
PROFILE = "base-operations-locations-v1"
VIEWPORT = (1024, 768)
OWNERS = set(range(1, 8))
BASE_RECORDS = 0x0097D040
BASE_RECORD_BYTES = 308
BASE_NAME_OFFSET = 19


REPORT_WINDOW = 0x00876478
REPORT_CLIENT_OFFSET = 0x5974
REPORT_FRAME_OFFSET = 0x5984
REPORT_SELECTION_OFFSET = 0x59AC
REPORT_ROW_OFFSET = 0xE258

TEXT_BLUE = (104, 140, 196)
TEXT_GOLD = (232, 212, 140)
TEXT_GREEN = (16, 228, 0)
SELECTED_GREEN = (0, 235, 0)
ACTIVE_FILL = {(104, 140, 196), (120, 164, 212)}
PANE_EDGE = (35, 59, 34)
ROW_EDGE = (59, 90, 51)
BUTTON_TEXT = (0, 0, 0)
TURN_TEXT = (228, 104, 24)
ROW_BACKGROUND = {(0, 0, 0), (13, 28, 48), (13, 25, 42), (27, 33, 31),
                  (14, 34, 67), (14, 30, 54)}
PANES = {
    "heading-and-tabs": ((189, 5, 835, 54), PANE_EDGE),
    "heading-inset": ((190, 6, 834, 30), ROW_EDGE),
    "production-list": ((189, 55, 835, 504), PANE_EDGE),
    "footer-inset": ((261, 506, 763, 533), (49, 78, 44)),
}
CONTROLS = (
    ("production", "tab", (191, 30, 404, 53)),
    ("citizens", "tab", (404, 30, 618, 53)),
    ("garrison", "tab", (618, 30, 833, 53)),
    ("datalinks", "button", (263, 509, 512, 532)),
    ("close", "button", (512, 509, 762, 532)),
)
TITLE_REGION = (410, 10, 611, 28)
ROW_REGION = (190, 56, 835, 101)
MAP_TURN_REGION = (825, 577, 980, 591)



def fingerprint():
    digest = hashlib.sha256(original.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, Path(spatial.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def report_state(driver, raw, state):
    own_base, = [record for record in raw["bases"] if record["owner"] == 1]
    city, = [record for record in state["bases"] if record["owner"] == "player:1"]
    memory = original.NativeMemory(driver)
    try:
        base_address = BASE_RECORDS + own_base["runtime_id"] * BASE_RECORD_BYTES
        city_name = memory.text(memory.address(base_address + BASE_NAME_OFFSET))
        selection = memory.image_word(REPORT_WINDOW + REPORT_SELECTION_OFFSET, signed=True)
        rects = {name: list(struct.unpack("<4i", memory.read(memory.address(REPORT_WINDOW + offset), 16)))
                 for name, offset in (("client", REPORT_CLIENT_OFFSET), ("frame", REPORT_FRAME_OFFSET),
                                      ("focus_row", REPORT_ROW_OFFSET))}
    finally:
        memory.close()
    return {"selection_code": selection, "local_bounds": rects}, city, city_name


def text_geometry(image, ocr, region, color):
    bounds = spatial.measure_bounds(image, region, lambda pixel: pixel == color)
    crop = image.crop(bounds)
    mask = ocr.Image.new("L", crop.size, 255)
    mask.putdata([0 if pixel == color else 255 for pixel in crop.getdata()])
    mask = ocr.ImageOps.expand(mask, 8, 255)
    readings = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS))
                for scale in (3, 4, 5)]
    return {"text": consensus(readings), "bounds": bounds}


def control_geometry(image, ocr, identifier, kind, region):
    bounds = spatial.measure_bounds(image, region, lambda pixel: pixel in spatial.CONTROL_FILL)
    left, top, right, bottom = bounds
    label = text_geometry(image, ocr, (left + 12, top + 3, right - 12, bottom - 3), BUTTON_TEXT)
    result = {"id": identifier, "kind": kind, "bounds": bounds, "label": label}
    if kind == "tab":
        result["selected"] = any(pixel in ACTIVE_FILL for pixel in image.crop(bounds).getdata())
    return result


def report_locations(image, ocr, native, city_entity, city_name, checkpoint):
    if image.size != VIEWPORT:
        raise ProtocolError("original Base Operations locations require a 1024x768 viewport")
    result = {"pixel_space": spatial.VIEWPORT_SPACE, "viewport_size": list(VIEWPORT)}
    if checkpoint in {"first-city-map", "report-closed"}:
        action = text_geometry(image, ocr, MAP_TURN_REGION, TURN_TEXT)
        title_ink = TEXT_BLUE in image.crop(TITLE_REGION).getdata()
        if action["text"] != "TURN COMPLETE" or title_ink:
            raise VisionError("original gameplay map action label is unavailable")
        return dict(result, visible=False, panes={}, title=None, controls=[], production_row=None, native=None)

    title = text_geometry(image, ocr, TITLE_REGION, TEXT_BLUE)
    if title["text"] != "GAIAN BASE OPERATIONS":
        raise VisionError("original Base Operations title is unavailable")
    panes = {name: spatial.measure_bounds(image, region, lambda pixel: pixel == color)
             for name, (region, color) in PANES.items()}
    controls = [control_geometry(image, ocr, *control) for control in CONTROLS]
    if [control["label"]["text"] for control in controls] != [control[0].upper() for control in CONTROLS]:
        raise VisionError("original Base Operations tabs or footer labels did not match the fixture")
    if [control["id"] for control in controls if control.get("selected")] != ["production"]:
        raise VisionError("original Base Operations requires the painted active Production tab")

    selected = SELECTED_GREEN in image.crop(ROW_REGION).getdata()
    if selected != (checkpoint == "production-row-selected"):
        raise VisionError("original Base Operations painted row focus differs from the checkpoint")
    if native["selection_code"] != (1024 if selected else -1):
        raise VisionError("original Base Operations native row focus differs from the painted focus")
    outline_color = SELECTED_GREEN if selected else ROW_EDGE
    outline = spatial.measure_bounds(image, ROW_REGION, lambda pixel: pixel == outline_color)
    city = text_geometry(image, ocr, (235, 61, 361, 78), TEXT_BLUE)
    project = text_geometry(image, ocr, (488, 67, 554, 91), TEXT_GOLD)
    if city["text"] != city_name.upper() or (city_entity["project"], project["text"]) != ("formers", "FORMERS"):
        raise VisionError("original Base Operations row text does not match the native fixture")
    status = text_geometry(image, ocr, (733, 69, 829, 89), TEXT_GREEN)
    icons = {name: spatial.measure_bounds(image, region, lambda pixel: pixel not in ROW_BACKGROUND)
             for name, region in (("city", (194, 62, 231, 96)), ("project", (437, 64, 487, 96)))}
    row = {"entity_id": city_entity["id"], "tile_xy": [city_entity["x"], city_entity["y"]],
           "selected": selected, "outline_bounds": outline, "outline_rgb": list(outline_color),
           "city": city, "project": project, "status": status, "icons": icons}
    return dict(result, visible=True, panes=panes, title=title, controls=controls,
                production_row=row, native=native)


def native_world(identities, raw):
    state = identities.state(raw, "economy-research-v1")
    for field, key in (("players", "id"), ("bases", "owner"), ("units", "owner")):
        records = raw[field]
        if len(records) != 7 or {record[key] for record in records} != OWNERS:
            raise ProtocolError("original Base Operations fixture lost a player, base or unit")
    for unit, record in zip(state["units"], raw["units"], strict=True):
        unit.update({field: record[field] for field in ("damage", "order_code", "movement_spent", "work")})
    for base, record in zip(state["bases"], raw["bases"], strict=True):
        base["resources"]["nutrients"] = record["raw_nutrients"]
        base["worked_tile_mask"] = record["worked_mask"]
    return state


def observe(driver, vision, identities, frame, kind, baseline):
    previous, error = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        raw = original.native(driver)
        if raw != baseline:
            raise ProtocolError("opening, selecting or closing Base Operations changed the observed world")
        state = native_world(identities, raw)
        native, city, city_name = report_state(driver, raw, state)
        with vision.Image.open(frame) as screenshot:
            try:
                report = report_locations(screenshot.convert("RGB"), vision.vision,
                                          native, city, city_name, kind)
            except VisionError as failure:
                previous, error = None, failure
                time.sleep(.25)
                continue
        current = dict(state, base_operations=report)
        if previous == current:
            return current
        previous = current
        time.sleep(.35)
    raise ProtocolError(f"original Base Operations checkpoint did not settle at {frame}: {error}")


def capture(case, args, path):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, path)
        maps = driver.work / "game/maps"
        for candidate in maps.glob("*"):
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        baseline = original.setup(driver, observer, vision, path, case["input"]["fixture"]["reference_rng_seed"])
        identities = original.Identity(baseline)
        output = {"checkpoints": []}
        checkpoints = {row["after_action"]: row["id"] for row in case["input"]["checkpoints"]}
        for action in case["input"]["actions"]:
            kind, identifier = action["kind"], action["id"]
            if kind == "keyboard":
                original.base.raw_key(driver, action["args"]["key"])
            elif kind == "click":
                driver.click(*action["args"]["xy"])
            if identifier in checkpoints:
                state = observe(driver, vision, identities, path / f"{identifier}.png", identifier, baseline)
                output["checkpoints"].append({"id": checkpoints[identifier], "after_action": identifier, "state": state})
                (path / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
        validate_reference_output(output, case["input"])
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output
    finally:
        if driver:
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
    if cases != read_json(CASES)["cases"]:
        raise ProtocolError("undeclared original Base Operations location input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="base-operations-", dir=args.artifacts))
    case, = cases
    path = root / case["id"]
    path.mkdir()
    metadata, output = capture(case, args, path)
    if fingerprint() != initial:
        raise ProtocolError("original Base Operations location recorder changed during execution")
    write_response(dict(metadata, contract=PROFILE, algorithm=ALGORITHM, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError, ProtocolError, subprocess.SubprocessError) as error:
        print(f"original Base Operations capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
