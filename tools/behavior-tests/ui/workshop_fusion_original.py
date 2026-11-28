#!/usr/bin/env python3
"""Capture original researched Fusion Reactor selection and commit."""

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
from ui import workshop_fusion_contract as contract
from ui import workshop_geometry_original as geometry
from ui import workshop_special_locations_original as special
from ui.save_load_locations_original import bounds, element, union
from ui.vision import VisionError


STOCK = special.STOCK
STARTUP = special.STARTUP
COMPONENT = special.component
CASES = Path(__file__).resolve().parent / "cases/design-workshop-fusion-reactor.json"


def fingerprint():
    digest = hashlib.sha256(geometry.fingerprint().encode("ascii") + special.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prepare_source(driver):
    files = [path for path in (driver.work / "game").iterdir() if path.name.lower() == "gaians.txt"]
    if len(files) != 1:
        raise ProtocolError("Original Fusion Workshop Gaian source file is missing or ambiguous")
    path, = files
    prior = path.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if prior.count(marker) != 1:
        raise ProtocolError("Original Gaian starting-technology marker differs")
    tech = contract.FIXTURE["added_starting_technology"].encode("ascii")
    changed = prior.replace(marker, b"TECH, Ecology, TECH, " + tech + b", SOCIAL,")
    path.write_bytes(changed)
    return {"original_sha256": hashlib.sha256(prior).hexdigest(),
            "overridden_sha256": hashlib.sha256(changed).hexdigest()}


def reactor_art(image, box, available):
    def art_pixel(pixel):
        return pixel not in special.REACTOR_BACKGROUND if available else pixel == COMPONENT.SILHOUETTE

    return spatial.measure_bounds(image, box, art_pixel)


def picker(image, ocr, draft):
    pixels = image.load()
    frame = COMPONENT.painted_frame(pixels)
    result = [element("picker-frame", "panel", "Reactor picker", frame, "visible-painted-frame")]
    for row, column, box in COMPONENT.cell_frames(pixels, frame):
        left, top, right, bottom = box
        identity = f"reactor-{column}"
        label, ink = COMPONENT.read_ink(image, (left + 3, top + 2, right - 3, top + 20), STOCK.PICKER_LABEL, ocr)
        result.append(element(identity, "option", label, box, "painted-frame", "picker-frame",
                              row=row, column=column, highlighted=pixels[left + 1, top] == spatial.FRAME_GREEN,
                              selected=column + 1 == draft["reactor_id"]))
        art_region = (left + 3, top + 20, right - 3, bottom - 18)
        result.append(element(f"{identity}-art", "image", label or "Reactor silhouette",
                              reactor_art(image, art_region, label is not None), "painted-illustration-pixels", identity))
        if label is not None:
            result.extend((
                element(f"{identity}-name", "text", label, ink, "glyph-pixels", identity),
                special.glyph(image, ocr, f"{identity}-power", (left + 2, bottom - 18, right - 20, bottom - 2),
                              STOCK.WORKSHOP_TEXT, identity),
                special.glyph(image, ocr, f"{identity}-value", (right - 13, bottom - 18, right - 2, bottom - 2),
                              STOCK.WORKSHOP_TEXT, identity),
            ))
    return result


def workshop_card(image, ocr, render):
    card = [box for box in geometry.painted_cards(image.load()) if box[0] > 650 and box[1] < 220]
    if len(card) != 1:
        raise VisionError("Original Workshop Reactor card frame is missing or ambiguous")
    records = [
        element("reactor-card", "card", "Reactor", list(card[0]), "painted-frame", "workshop"),
        special.glyph(image, ocr, "reactor-heading", (694, 175, 764, 191), STOCK.WORKSHOP_TEXT, "reactor-card"),
        element("reactor-art", "image", "Reactor illustration", reactor_art(image, (679, 191, 776, 235), True),
                "painted-illustration-pixels", "reactor-card"),
        special.glyph(image, ocr, "reactor-name", (679, 230, 777, 247), STOCK.PICKER_LABEL, "reactor-card"),
        special.glyph(image, ocr, "reactor-power", (682, 246, 775, 259), STOCK.WORKSHOP_TEXT, "reactor-card"),
        special.glyph(image, ocr, "preview-name", (386, 202, 638, 225), STOCK.WORKSHOP_TEXT, "workshop"),
        element("material-quote", "text", f"COST: {render['cost_minerals']}",
                bounds(image, (470, 225, 551, 241), {STOCK.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
        special.glyph(image, ocr, "prototype-status", (433, 240, 597, 258), STOCK.WORKSHOP_TEXT, "workshop"),
        special.glyph(image, ocr, "design-stats", (461, 421, 560, 443), STOCK.WORKSHOP_TEXT, "workshop"),
    ]
    group = element("workshop", "group", "Measured Reactor card and design quote", union([row["bounds"] for row in records]),
                    "visible-element-union")
    return [group, *records]


def locate(image, vision, state):
    if image.size != tuple(contract.SIZE):
        raise VisionError("Original Fusion Workshop requires the unscaled viewport")
    ocr = vision.vision
    modal = state["modal_state"]
    render = STOCK.read_render(image, modal, ocr)
    if bool(render) != bool(modal):
        raise VisionError("Original Fusion Workshop paint does not match the modal")
    if modal == 2:
        records = picker(image, ocr, state["draft"])
    elif modal == 1:
        records = workshop_card(image, ocr, render)
    else:
        records = []
    return render, {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, vision, path, step, baseline, committed):
    action, _, expected_modal, _, _ = step
    previous = None
    last_error = None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = STOCK.live_state(driver)
        modal = state["modal_state"]
        if modal != expected_modal or state["workshop_open"] != bool(modal):
            previous = None
            time.sleep(.25)
            continue
        design = next((row for row in state["prototypes"] if row["slot"] == 64), None)
        if baseline:
            other = [row for row in state["prototypes"] if row["slot"] != 64]
            if state["world"] != baseline["world"] or other != baseline["prototypes"]:
                raise ProtocolError("Original Fusion Workshop changed the observed world or unrelated designs")
        try:
            with vision.Image.open(path) as source:
                render, locations = locate(source.convert("RGB"), vision, state)
            point = {"action": action, "modal_state": modal, "draft": state["draft"],
                     "design": design, "render": render, "locations": locations}
            contract.validate_point(point, step, committed)
        except (VisionError, ProtocolError, ValueError) as error:
            last_error = error
            previous = None
            time.sleep(.25)
            continue
        if point == previous:
            return state, point
        previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original Fusion Workshop did not settle at {action}: {last_error}")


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
        committed = committed or action == "apply"
        state, point = observe(driver, vision, directory / f"{action}.png", step, baseline, committed)
        if baseline is None:
            baseline = state
            human, = [row for row in state["world"]["players"] if row["is_human"]]
            if (human["id"], human["owned_tech_ids"]) != (1, contract.TECHNOLOGIES):
                raise ProtocolError("Original Fusion Workshop starting technology was not granted")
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
    directory = Path(tempfile.mkdtemp(prefix="fusion-reactor-", dir=args.artifacts))
    print(f"Private original Fusion Workshop artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = prepare_source(driver)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original Fusion Workshop observer changed during capture")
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
        print(f"Original Fusion Workshop trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
