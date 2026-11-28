#!/usr/bin/env python3
"""Measure the original Needlejet choice and Trained Gun Needlejet commit."""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import spatial
from ui import workshop_geometry_original as geometry
from ui import workshop_needlejet_contract as contract
from ui import workshop_neural_abilities_original as abilities
from ui import workshop_special_locations_original as special
from ui.save_load_locations_original import bounds, element, union
from ui.vision import VisionError


STOCK = special.STOCK
STARTUP = special.STARTUP
COMPONENT = special.component
CASES = Path(__file__).resolve().parent / "cases/design-workshop-needlejet.json"


def fingerprint():
    digest = hashlib.sha256(abilities.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prepare_source(driver):
    files = [path for path in (driver.work / "game").iterdir() if path.name.lower() == "gaians.txt"]
    if len(files) != 1:
        raise ProtocolError("Original Needlejet Workshop faction source is missing or ambiguous")
    path, = files
    prior = path.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if prior.count(marker) != 1:
        raise ProtocolError("Original Gaian starting-technology marker differs")
    added = b"".join(b"TECH, " + name.encode("ascii") + b", " for name in contract.FIXTURE["added_starting_technologies"])
    changed = prior.replace(marker, b"TECH, Ecology, " + added + b"SOCIAL,")
    path.write_bytes(changed)
    return {"original_sha256": hashlib.sha256(prior).hexdigest(),
            "overridden_sha256": hashlib.sha256(changed).hexdigest()}


def movement_digit(image, ocr, name, region, parent):
    set_variable = ocr.tess.TessBaseAPISetVariable
    set_variable.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p)
    set_variable.restype = ctypes.c_int
    if not set_variable(ocr.handle, b"tessedit_char_whitelist", b"0123456789"):
        raise VisionError("Could not configure original Chassis movement OCR")
    ocr.tess.TessBaseAPISetPageSegMode(ocr.handle, 8)
    try:
        result = special.glyph(image, ocr, name, region, STOCK.WORKSHOP_TEXT, parent)
    finally:
        set_variable(ocr.handle, b"tessedit_char_whitelist", b"")
        ocr.tess.TessBaseAPISetPageSegMode(ocr.handle, 7)
    if not result["label"].isdigit():
        raise VisionError("Original Chassis movement is not numeric")
    return result


def chassis_label(image, ocr, region):
    label, ink = COMPONENT.read_ink(image, region, STOCK.PICKER_LABEL, ocr)
    # The original compact D reads as C in this label at the captured scale.
    return ("NEEDLEJET" if label == "NEECLEJET" else label), ink


def chassis_picker(image, ocr, draft):
    pixels = image.load()
    frame = COMPONENT.painted_frame(pixels)
    records = [element("picker-frame", "panel", "Chassis picker", frame, "visible-painted-frame")]
    selected = divmod(draft["chassis_id"], 5)
    for row, column, box in COMPONENT.cell_frames(pixels, frame):
        left, top, right, bottom = box
        identity = f"cell-{row}-{column}"
        label, ink = chassis_label(image, ocr, (left + 3, top + 2, right - 3, top + 20))
        records.append(element(identity, "option", label, box, "visible-painted-frame", "picker-frame",
                               row=row, column=column, selected=(row, column) == selected,
                               highlighted=pixels[left + 1, top] == spatial.FRAME_GREEN))
        if ink is not None:
            records.extend((
                element(f"{identity}-label", "text", label, ink, "glyph-pixels", identity),
                special.glyph(image, ocr, f"{identity}-domain", (left + 2, bottom - 18, right - 20, bottom - 2),
                              STOCK.WORKSHOP_TEXT, identity),
                movement_digit(image, ocr, f"{identity}-movement", (right - 13, bottom - 18, right - 2, bottom - 2),
                               identity),
            ))
    return records


def workshop_cards(image, ocr, render, draft):
    cards = geometry.painted_cards(image.load())
    chassis, = [box for box in cards if box[0] < 350 and box[1] < 250]
    ability, = [box for box in cards if box[0] > 650 and 250 < box[1] < 350]
    name, ink = chassis_label(image, ocr, (248, 232, 347, 248))
    if ink is None:
        raise VisionError("Original Needlejet Workshop chassis label has no paint")
    ability_region = (677, 315, 777, 343)
    ability_color = STOCK.WORKSHOP_TEXT if special.NESTED.measure_glyph(
        image, ability_region, STOCK.WORKSHOP_TEXT
    ) else STOCK.PICKER_LABEL
    items = [
        element("chassis", "card", "Chassis", list(chassis), "painted-frame", "workshop"),
        special.glyph(image, ocr, "chassis-heading", (261, 175, 328, 192), STOCK.WORKSHOP_TEXT, "chassis"),
        element("chassis-name", "text", name, ink, "glyph-pixels", "chassis"),
        element("ability", "card", "Special Ability 1", list(ability), "painted-frame", "workshop"),
        special.glyph(image, ocr, "ability-name", ability_region, ability_color, "ability"),
        special.glyph(image, ocr, "ability-details", (677, 343, 777, 355), STOCK.PICKER_LABEL, "ability"),
        special.glyph(image, ocr, "preview-name", (386, 202, 638, 225), STOCK.WORKSHOP_TEXT, "workshop"),
        element("material-quote", "text", f"COST: {render['cost_minerals']}",
                bounds(image, (470, 225, 551, 241), {STOCK.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
        special.glyph(image, ocr, "design-stats", (433, 419, 601, 444), STOCK.WORKSHOP_TEXT, "workshop"),
    ]
    if draft["chassis_id"] == 5:
        items.extend((
            special.glyph(image, ocr, "chassis-domain", (284, 248, 300, 260), STOCK.WORKSHOP_TEXT, "chassis"),
            special.glyph(image, ocr, "chassis-movement", (302, 248, 312, 260), STOCK.WORKSHOP_TEXT, "chassis"),
        ))
    else:
        items.append(special.glyph(image, ocr, "chassis-movement", (248, 246, 347, 261), STOCK.WORKSHOP_TEXT, "chassis"))
    return [element("workshop", "group", "Measured aircraft design",
                    union([row["bounds"] for row in items]), "visible-element-union"), *items]


def locate(image, vision, screen, state):
    if image.size != tuple(contract.SIZE):
        raise VisionError("Original Needlejet Workshop requires the unscaled viewport")
    ocr = vision.vision
    if screen == "ability":
        caption, _ = COMPONENT.read_ink(image, (380, 580, 651, 616), STOCK.WORKSHOP_TEXT, ocr)
        if caption != "DESIGN WORKSHOP":
            raise VisionError("Original aircraft ability picker lacks the Workshop beneath")
        render, records = None, abilities.ability_picker(image, ocr)
    else:
        render = STOCK.read_render(image, state["modal_state"], ocr)
        if bool(render) != bool(state["modal_state"]):
            raise VisionError("Original Needlejet Workshop paint differs from its modal")
        if screen == "chassis":
            records = chassis_picker(image, ocr, state["draft"])
        elif screen == "workshop":
            records = workshop_cards(image, ocr, render, state["draft"])
        else:
            records = []
    return render, {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, path, vision, step, baseline, committed):
    action, _, screen, _ = step
    modal = contract.MODALS[screen]
    deadline = time.monotonic() + 35
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = STOCK.live_state(driver)
        if state["modal_state"] != modal or state["workshop_open"] != bool(modal):
            previous = None
            time.sleep(.25)
            continue
        design = next((row for row in state["prototypes"] if row["slot"] == contract.DESIGN["slot"]), None)
        other = [row for row in state["prototypes"] if row["slot"] != contract.DESIGN["slot"]]
        if baseline and (state["world"] != baseline["world"] or other != baseline["prototypes"]):
            raise ProtocolError("Original Needlejet Workshop changed the observed world or existing designs")
        try:
            with vision.Image.open(path) as source:
                render, locations = locate(source.convert("RGB"), vision, screen, state)
            point = {"action": action, "screen": screen, "modal_state": modal, "draft": state["draft"],
                     "design": design, "render": render, "locations": locations}
            contract.validate_point(point, step, committed)
        except (VisionError, ProtocolError, ValueError) as error:
            previous = None
            last_error = error
            time.sleep(.25)
            continue
        if previous == point:
            return state, point
        previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original Needlejet Workshop did not settle at {action}: {last_error}")


def capture(driver, observer, vision, directory):
    terrain = STARTUP.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    baseline = None
    committed = False
    trace = []
    for step in contract.STEPS:
        action, control, *_ = step
        COMPONENT.send_control(driver, control)
        committed = committed or action == "apply-design"
        state, point = observe(driver, directory / f"{action}.png", vision, step, baseline, committed)
        if baseline is None:
            baseline = state
            human, = [row for row in state["world"]["players"] if row["is_human"]]
            if (human["id"], human["owned_tech_ids"]) != (1, contract.TECHNOLOGIES):
                raise ProtocolError("Original aircraft starting technologies differ")
        trace.append(point)
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    output = {"world": baseline["world"], "initial_prototypes": baseline["prototypes"], "trace": trace}
    contract.validate_output(output)
    return terrain, output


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
    directory = Path(tempfile.mkdtemp(prefix="needlejet-", dir=args.artifacts))
    print(f"Private original Needlejet Workshop artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = prepare_source(driver)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original Needlejet Workshop observer changed during capture")
        write_response(dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                            map_sha256=hashlib.sha256(terrain).hexdigest(), gaian_source=source,
                            ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256),
                       [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Needlejet Workshop trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
