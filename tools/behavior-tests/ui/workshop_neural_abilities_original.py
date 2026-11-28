#!/usr/bin/env python3
"""Observe the original Neural Grafting Workshop without committing early choices."""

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
from ui import workshop_geometry_original as geometry
from ui import workshop_neural_abilities_contract as contract
from ui import workshop_special_locations_original as special
from ui.save_load_locations_original import bounds, element, union
from ui.vision import VisionError


STOCK = special.STOCK
STARTUP = special.STARTUP
COMPONENT = special.component
CASES = Path(__file__).resolve().parent / "cases/design-workshop-neural-abilities.json"
SELECTED_FILL = {(104, 140, 196), (120, 164, 212)}


def fingerprint():
    digest = hashlib.sha256(special.fingerprint().encode("ascii") + geometry.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prepare_source(driver):
    files = [row for row in (driver.work / "game").iterdir() if row.name.lower() == "gaians.txt"]
    if len(files) != 1:
        raise ProtocolError("Original Gaian source file is missing or ambiguous")
    path, = files
    prior = path.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if prior.count(marker) != 1:
        raise ProtocolError("Original Gaian starting-technology marker differs")
    added = b"".join(b"TECH, " + token.encode("ascii") + b", " for token in contract.FIXTURE["added_starting_technologies"])
    changed = prior.replace(marker, b"TECH, Ecology, " + added + b"SOCIAL,")
    path.write_bytes(changed)
    return {"original_sha256": hashlib.sha256(prior).hexdigest(),
            "overridden_sha256": hashlib.sha256(changed).hexdigest()}


def ability_picker(image, ocr):
    outline = special.dialog_outline(image, (192, 290, 832, 472))
    _, top, _, bottom = outline
    title = special.glyph(image, ocr, "title", (404, top + 9, 612, top + 27), special.BLUE, "title-panel")
    rows = list(special.NESTED.runs(range(top + 35, bottom - 38), lambda y: image.getpixel((213, y)) in
                                  spatial.CONTROL_FILL, (15, 17)))
    if not rows:
        raise VisionError("Original Neural Grafting picker has no visible choices")
    records = [
        element("dialog", "dialog", title["label"], outline, "painted-outline"),
        element("title-panel", "panel", "Dialog title panel",
                bounds(image, (204, top + 4, 820, top + 32), {special.OUTLINE}), "painted-frame", "dialog"),
        title,
        element("choices", "list", "Ability choices",
                bounds(image, (207, rows[0][0] - 4, 815, rows[-1][1] + 3), {special.OUTLINE}),
                "painted-frame", "dialog"),
    ]
    for i, (upper, lower) in enumerate(rows):
        identity = f"option-{i}"
        label = special.glyph(image, ocr, f"{identity}-label", (214, upper + 1, 730, lower), special.BLACK, identity)
        selected = image.getpixel((213, upper)) in SELECTED_FILL
        face = bounds(image, (208, upper, 813, lower), spatial.CONTROL_FILL)
        records.extend((
            element(identity, "option", label["label"], face, "painted-control", "choices", row=i, selected=selected),
            label,
        ))
        cost, ink = COMPONENT.read_ink(image, (747, upper + 1, 807, lower), special.BLACK, ocr)
        if ink is not None:
            records.append(element(f"{identity}-cost", "text", cost, ink, "glyph-pixels", identity))
    controls = (
        ("ok", (208, bottom - 34, 511, bottom - 6), (332, bottom - 27, 382, bottom - 10)),
        ("cancel", (511, bottom - 34, 815, bottom - 6), (617, bottom - 27, 710, bottom - 10)),
    )
    records.extend(special.buttons(image, ocr, controls))
    return records


def workshop_cards(image, ocr, render):
    records = [
        special.glyph(image, ocr, "preview-name", (386, 202, 638, 225), STOCK.WORKSHOP_TEXT, "workshop"),
        element("material-quote", "text", f"COST: {render['cost_minerals']}",
                bounds(image, (470, 225, 551, 241), {STOCK.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
    ]
    cards = sorted((box for box in geometry.painted_cards(image.load()) if box[0] > 650 and box[1] > 265),
                   key=lambda box: box[1])
    if len(cards) != 2:
        raise VisionError("Original Neural Grafting Workshop is missing the painted ability cards")
    for i, frame in enumerate(cards, 1):
        left, top, right, bottom = frame
        identity = f"ability-{i}"
        name_region = (left + 2, top + 49, right - 3, bottom - 4)
        name = special.glyph(image, ocr, f"{identity}-name", name_region, STOCK.WORKSHOP_TEXT, identity)
        records.extend((
            element(identity, "card", f"Special Ability {i}", list(frame), "painted-frame", "workshop"),
            special.glyph(image, ocr, f"{identity}-heading", (left + 15, top + 1, right - 15, top + 18),
                          STOCK.WORKSHOP_TEXT, identity),
            special.glyph(image, ocr, f"{identity}-heading-line-2", (left + 15, top + 17, right - 15, top + 38),
                          STOCK.WORKSHOP_TEXT, identity),
            name,
        ))
        detail = special.NESTED.measure_glyph(image, name_region, STOCK.PICKER_LABEL)
        if detail:
            records.append(element(f"{identity}-detail", "text", f"{name['label'].removesuffix(':')} detail", detail,
                                   "glyph-pixels", identity))
    group = element("workshop", "group", "Measured draft abilities and quote", union([row["bounds"] for row in records]),
                    "visible-element-union")
    return [group, *records]


def locate(image, vision, surface, modal):
    if image.size != tuple(contract.SIZE):
        raise VisionError("Original Neural Grafting Workshop requires the unscaled viewport")
    ocr = vision.vision
    if surface in contract.PICKERS:
        caption, _ = COMPONENT.read_ink(image, (380, 580, 651, 616), STOCK.WORKSHOP_TEXT, ocr)
        if caption != "DESIGN WORKSHOP":
            raise VisionError("Original unlocked Ability picker has no Workshop underneath")
        render = None
        records = ability_picker(image, ocr)
    else:
        render = STOCK.read_render(image, modal, ocr)
        if bool(render) != bool(modal):
            raise VisionError("Original Neural Grafting Workshop rendered an unexpected screen")
        records = workshop_cards(image, ocr, render) if modal else []
    return render, {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, vision, path, step, baseline, committed):
    action, _, surface, _, _ = step
    previous = None
    last_error = None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = STOCK.live_state(driver)
        modal = state["modal_state"]
        if modal != contract.MODALS[surface] or state["workshop_open"] != bool(modal):
            previous = None
            time.sleep(.25)
            continue
        row = next((row for row in state["prototypes"] if row["slot"] == 64), None)
        if baseline:
            other = [record for record in state["prototypes"] if record["slot"] != 64]
            if state["world"] != baseline["world"] or other != baseline["prototypes"]:
                raise ProtocolError("Original Neural Grafting Workshop changed the observed world or unrelated designs")
        try:
            with vision.Image.open(path) as source:
                render, locations = locate(source.convert("RGB"), vision, surface, modal)
            point = {"action": action, "surface": surface, "modal_state": modal, "draft": state["draft"],
                     "committed_design": row, "render": render, "locations": locations}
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
    raise ProtocolError(f"Original Neural Grafting Workshop did not settle at {action}: {last_error}")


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
                raise ProtocolError("Original Neural Grafting starting technologies were not granted")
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
    directory = Path(tempfile.mkdtemp(prefix="neural-abilities-", dir=args.artifacts))
    print(f"Private original Neural Grafting Workshop artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = prepare_source(driver)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original Neural Grafting Workshop observer changed during capture")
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
        print(f"Original Neural Grafting Workshop trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
