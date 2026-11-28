#!/usr/bin/env python3
"""Observe non-lethal-method eligibility and draft reset across original chassis."""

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
from ui import workshop_needlejet_original as aircraft
from ui import workshop_research_auto_design_original as workshop
from ui import workshop_tooltips_original as tooltips
from ui.save_load_locations_original import bounds, element
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-police-chassis-eligibility.json"
REFERENCE = HERE / "observations/smacx-gog-2.0-design-workshop-needlejet.json"
START = aircraft.STARTUP
SPECIAL = aircraft.special
STOCK = aircraft.STOCK
HOVER_INK = (144, 184, 228)
MODALS = {"map": 0, "workshop": 1, "chassis": 2, "ability": 2}
NEUTRAL = [10, 10]


def initial_needlejet():
    record = read_json(REFERENCE)
    initial, = validate_observations(record, read_json(aircraft.CASES)).values()
    if record["repeat"] != 2:
        raise ProtocolError("The prior original Needlejet reference is not a repeated run")
    return record["reference"], initial


def ability_picker(image, ocr):
    outline = SPECIAL.dialog_outline(image, (192, 285, 832, 475))
    _, top, _, bottom = outline
    title = SPECIAL.glyph(image, ocr, "title", (404, top + 9, 612, top + 27), SPECIAL.BLUE, "title-panel")
    if title["label"] != "SELECT SPECIAL ABILITY":
        raise VisionError("Original ability picker has not appeared")
    rows = list(SPECIAL.NESTED.runs(range(top + 35, bottom - 38), lambda y: image.getpixel((213, y)) in
                                   spatial.CONTROL_FILL, (15, 17)))
    if not rows:
        raise VisionError("Original ability picker has no visible choices")
    records = [
        element("dialog", "dialog", title["label"], outline, "painted-outline"),
        element("title-panel", "panel", "Dialog title panel",
                bounds(image, (204, top + 4, 820, top + 32), {SPECIAL.OUTLINE}), "painted-frame", "dialog"),
        title,
        element("choices", "list", "Ability choices",
                bounds(image, (207, rows[0][0] - 4, 815, rows[-1][1] + 3), {SPECIAL.OUTLINE}),
                "painted-frame", "dialog"),
    ]
    for index, (upper, lower) in enumerate(rows):
        identity = f"option-{index}"
        scope = (214, upper + 1, 730, lower)
        hovered = SPECIAL.NESTED.measure_glyph(image, scope, HOVER_INK) is not None
        ink = HOVER_INK if hovered else SPECIAL.BLACK
        label = SPECIAL.glyph(image, ocr, f"{identity}-label", scope, ink, identity)
        selected = image.getpixel((610, upper + 4)) in aircraft.abilities.SELECTED_FILL
        face = bounds(image, (208, upper, 813, lower), spatial.CONTROL_FILL)
        records.extend((
            element(identity, "option", label["label"], face, "painted-control", "choices",
                    row=index, selected=selected, hovered=hovered),
            label,
        ))
        cost, painted = aircraft.COMPONENT.read_ink(image, (747, upper + 1, 807, lower), ink, ocr)
        if painted is not None:
            records.append(element(f"{identity}-cost", "text", cost, painted, "glyph-pixels", identity))
    buttons = (
        ("ok", (208, bottom - 34, 511, bottom - 6), (332, bottom - 27, 382, bottom - 10)),
        ("cancel", (511, bottom - 34, 815, bottom - 6), (617, bottom - 27, 710, bottom - 10)),
    )
    records.extend(SPECIAL.buttons(image, ocr, buttons))
    return records


def root_workshop(driver, frame, image, vision, draft):
    ocr = vision.vision
    render = STOCK.read_render(image, 1, ocr)
    window, controls = aircraft.geometry.measure_open(driver, frame, vision)
    items = [element("workshop", "window", "Design Workshop", window["client_bounds"], "native-rect")]
    for name in ("chassis", "ability-1", "ability-2", "apply", "done", "cancel"):
        region = controls[name]["painted_bounds"]
        is_card = name in aircraft.geometry.geometry.CARDS
        role = "card" if is_card else "button"
        items.append(element(name, role, name.replace("-", " ").upper(), region, "native-rect-and-paint", "workshop"))
        if not is_card:
            left, top, right, bottom = region
            items.append(SPECIAL.glyph(image, ocr, f"{name}-label", (left + 3, top + 2, right - 3, bottom - 2),
                                        SPECIAL.BLACK, name))

    color = STOCK.WORKSHOP_TEXT
    name, ink = aircraft.chassis_label(image, ocr, (248, 232, 347, 248))
    if ink is None:
        raise VisionError("Original Workshop chassis name has no ink")
    ability_region = (678, 331, 777, 343) if draft["ability_flags"] else (678, 317, 777, 343)
    ability_ink = color if SPECIAL.NESTED.measure_glyph(image, ability_region, color) else STOCK.PICKER_LABEL
    items.extend((
        element("chassis-name", "text", name, ink, "glyph-pixels", "chassis"),
        SPECIAL.glyph(image, ocr, "ability-1-name", ability_region, ability_ink, "ability-1"),
        SPECIAL.glyph(image, ocr, "ability-2-name", (678, 413, 777, 439), color, "ability-2"),
        SPECIAL.glyph(image, ocr, "preview-name", (380, 202, 643, 225), color, "workshop"),
        element("mineral-quote", "text", f"COST: {render['cost_minerals']}",
                bounds(image, (463, 225, 559, 241), {color}), "glyph-pixels", "workshop"),
        SPECIAL.glyph(image, ocr, "draft-status", (303, 646, 719, 675), color, "workshop"),
    ))
    if draft["chassis_id"] == 5:
        items.extend((
            SPECIAL.glyph(image, ocr, "chassis-domain", (284, 248, 300, 260), color, "chassis"),
            SPECIAL.glyph(image, ocr, "chassis-movement", (302, 248, 312, 260), color, "chassis"),
        ))
    else:
        items.append(SPECIAL.glyph(image, ocr, "chassis-movement", (248, 246, 347, 261), color, "chassis"))
    if draft["ability_flags"]:
        detail = SPECIAL.glyph(image, ocr, "ability-1-details", (678, 343, 777, 355), STOCK.PICKER_LABEL, "ability-1")
        if detail["label"] == "A2 POLICE POWERS":
            detail["label"] = "X2 POLICE POWERS"
        items.append(detail)
    for card in SPECIAL.NESTED.roster_cells(image, image.load()):
        left, top, right, _ = card["bounds"]
        identity = f"roster-{card['column']}"
        occupied = SPECIAL.NESTED.measure_glyph(image, (left + 3, top + 34, right - 3, top + 49),
                                                SPECIAL.NESTED.ROSTER_GLYPH)
        label = None
        if occupied:
            label = workshop.glyph(image, ocr, identity + "-label", (left + 3, top + 2, right - 3, top + 13),
                                   SPECIAL.NESTED.ROSTER_GLYPH, identity)
            items.append(label)
        selected = image.getpixel((left + 25, top + 34)) in {(27, 33, 31), (14, 34, 67)}
        items.append(element(identity, "option", label["label"] if label else None, card["bounds"],
                             "painted-frame", selected=selected))
    return items, render


def read_frame(driver, frame, vision, screen):
    state = STOCK.live_state(driver)
    if state["modal_state"] != MODALS[screen] or state["workshop_open"] != (screen != "map"):
        raise VisionError("Original Workshop did not settle on the declared surface")
    with vision.Image.open(frame) as source:
        image = source.convert("RGB")
    if image.size != (1024, 768):
        raise VisionError("Original Workshop requires an unscaled viewport")
    quote = None
    if screen == "ability":
        items = ability_picker(image, vision.vision)
    elif screen == "chassis":
        items = aircraft.chassis_picker(image, vision.vision, state["draft"])
    elif screen == "workshop":
        items, quote = root_workshop(driver, frame, image, vision, state["draft"])
    else:
        vision.require_text(image, workshop.MAP_MENU, "MENU")
        items = []
    point = {"draft": state["draft"], "render": quote,
             "locations": {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": items}}
    return image, state, point


def observe(driver, frame, vision, screen):
    previous = None
    last_error = None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            _, state, result = read_frame(driver, frame, vision, screen)
            current = state, result
            if current == previous:
                return current
            previous = current
        except (VisionError, ValueError) as failure:
            previous = None
            last_error = failure
        time.sleep(.25)
    raise ProtocolError(f"Original Workshop did not settle at {frame.stem}: {last_error}")


def hover(driver, directory, vision, step, plan):
    point = step["hover"]
    tooltips.move(driver, point)
    time.sleep(plan["initial_wait_ms"] / 1000)
    with vision.Image.open(directory / f"{step['baseline']}.png") as source:
        comparison = source.convert("RGB")
    results = []
    frame = directory / f"{step['id']}.png"
    for index in range(plan["count"]):
        sample = directory / f"{step['id']}-{index}.png"
        driver.snapshot(sample)
        with vision.Image.open(sample) as source:
            image = source.convert("RGB")
        results.append(list(tooltips.tooltip_frames(image, comparison)))
        if index + 1 < plan["count"]:
            time.sleep(plan["between_samples_ms"] / 1000)
    if tooltips.input_position(driver) != point:
        raise ProtocolError("Original hover pointer did not reach the requested ability row")
    state, result = observe(driver, frame, vision, step["screen"])
    if any(results):
        raise ProtocolError(f"Original ability hover displayed a separate tooltip at {step['id']}: {results}")
    return state, dict(result, tooltip=None, sampled_frames=plan["count"])


def capture(driver, observer, vision, directory, fixture, known):
    terrain = START.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.casefold() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    source = aircraft.prepare_source(driver)
    START.setup(driver, observer, vision, directory, fixture["fixture"]["reference_rng_seed"])
    trace = []
    baseline = None
    for step in fixture["steps"]:
        if step.get("park"):
            tooltips.move(driver, NEUTRAL)
        control = step.get("control")
        if control is not None:
            aircraft.COMPONENT.send_control(driver, control)
        if step.get("park_after"):
            tooltips.move(driver, NEUTRAL)
        if "hover" in step:
            state, point = hover(driver, directory, vision, step, fixture["hover_sampling"])
        else:
            state, point = observe(driver, directory / f"{step['id']}.png", vision, step["screen"])
        if baseline is None:
            baseline = {"world": state["world"], "initial_prototypes": state["prototypes"]}
            if baseline != {key: known[key] for key in baseline}:
                raise ProtocolError("Fresh original initial state differs from the Needlejet fixture")
        if state["world"] != baseline["world"] or [row for row in state["prototypes"] if row["slot"] != 65] != baseline["initial_prototypes"]:
            raise ProtocolError(f"Original all-player world or existing design table changed at {step['id']}")
        row = next((row for row in state["prototypes"] if row["slot"] == 65), None)
        trace.append(dict(point, action=step["id"], screen=step["screen"], control=control, pointer=step.get("hover"),
                          committed_design=row))
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    return terrain, source, {**baseline, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Non-Lethal Methods eligibility case")
    case, = request["cases"]
    if case["input"]["fixture"] != aircraft.contract.FIXTURE:
        raise ProtocolError("Original Non-Lethal Methods case must use the established two-tech Needlejet fixture")
    reference, known = initial_needlejet()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-police-chassis-", dir=args.artifacts))
    print(f"Private original Non-Lethal Methods captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        terrain, source, output = capture(driver, observer, vision, directory, case["input"], known)
        for key in ("executable_sha256", "assets_sha256", "engine_version"):
            if driver.metadata[key] != reference[key]:
                raise ProtocolError(f"The original eligibility and Needlejet sources differ in {key}")
        digest = hashlib.sha256(aircraft.fingerprint().encode("ascii"))
        for file in (Path(__file__), CASES, REFERENCE, Path(tooltips.__file__), Path(workshop.__file__)):
            digest.update(file.read_bytes())
        terrain_digest = hashlib.sha256(terrain).hexdigest()
        if source != reference["gaian_source"] or terrain_digest != reference["map_sha256"]:
            raise ProtocolError("Original Non-Lethal Methods eligibility changed the proven fixture")
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=digest.hexdigest(),
                        map_sha256=terrain_digest, gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original Non-Lethal Methods eligibility failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
