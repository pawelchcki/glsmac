#!/usr/bin/env python3
"""Capture actual original production of a Workshop-authored Fusion unit."""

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
from ui import workshop_fusion_original as fusion
from ui import workshop_fusion_production_contract as contract
from ui import workshop_production_original as production
from ui.save_load_locations_original import bounds, element, text, union
from ui.vision import VisionError


STARTUP = fusion.STARTUP
STOCK = fusion.STOCK
SPECIAL = fusion.special
CASES = Path(__file__).resolve().parent / "cases/design-workshop-fusion-production.json"
GREEN = (116, 156, 56)
TEAL = (60, 148, 124)
WHITE = (255, 255, 255)


def fingerprint():
    digest = hashlib.sha256(fusion.fingerprint().encode("ascii") + production.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES, Path(production.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def live_state(driver):
    state = production.live_state(driver)
    draft = None
    if state["workshop_open"]:
        memory = STARTUP.NativeMemory(driver)
        try:
            draft = STOCK.read_draft(memory, 1)
        finally:
            memory.close()
    state["draft"] = draft
    built = [row for row in state["world"]["units"] if row["prototype_id"] == contract.DESIGN["slot"]]
    if built and state["design"] is None:
        raise ProtocolError("Original Fusion unit has no active native design to link")
    state["produced_reactor_id"] = state["design"]["reactor_id"] if built else None
    return state


def grouped(items, title, identity):
    group = element(identity, "group", title, union([row["bounds"] for row in items]), "visible-element-union")
    return [group, *items]


def production_picker(image, ocr):
    selected = [column for column in range(5) if image.getpixel((180 + 135 * column, 70)) == WHITE]
    if len(selected) != 1:
        raise VisionError("Original Fusion production picker has no unique highlighted column")
    column = selected[0]
    outline_x = 172 + 135 * column
    selected_bounds = bounds(image, (outline_x + 1, 68, outline_x + 137, 174), {WHITE})
    design = SPECIAL.glyph(image, ocr, "design-label", (180, 70, 295, 90), (218, 134, 119), "design-cell")
    is_selected = column == 0
    cell = bounds(image, (175, 68, 310, 176), {WHITE if is_selected else (35, 59, 34)})
    if is_selected and cell != selected_bounds:
        raise VisionError("Original highlighted Fusion production cell bounds disagree")
    items = [
        element("design-cell", "option", design["label"], cell, "painted-frame", "production-picker",
                selected=is_selected),
        design,
        SPECIAL.glyph(image, ocr, "design-turns", (203, 151, 276, 162), (68, 133, 145), "design-cell"),
        SPECIAL.glyph(image, ocr, "design-stats", (208, 162, 278, 171), (68, 133, 145), "design-cell"),
        element("selected-outline", "selection-highlight", "Selected project", selected_bounds,
                "painted-highlight", "production-picker", selected=True),
        SPECIAL.glyph(image, ocr, "ok-label", (540, 506, 583, 524), (0, 0, 0), "production-picker"),
    ]
    return {"screen": "production-picker", "selected_column": column}, grouped(
        items, "Measured production picker", "production-picker"
    )


def base_panel(image, state, vision, action):
    # Reuse the base and project OCR from the accepted first-production case.
    render = production.read_render(image, "open-base", state, vision)
    items = [
        element("base-name", "text", render["base_name"], bounds(image, (396, 585, 633, 616), {(16, 228, 0)}),
                "glyph-pixels", "base"),
        element("current-project", "text", render["production"], bounds(image, (10, 637, 135, 654), {(53, 61, 115)}),
                "glyph-pixels", "base"),
    ]
    if action == "confirm-production":
        turns = SPECIAL.glyph(image, vision.vision, "turn-estimate", (28, 724, 113, 744), (68, 100, 160), "base")
        items.append(turns)
        render["turn_estimate"] = turns["label"]
    return render, grouped(items, "Measured base production", "base")


def birth_hud(image, ocr):
    items = [SPECIAL.glyph(image, ocr, name, region, color, "birth-hud") for name, region, color in (
        ("selected-unit", (31, 638, 118, 655), GREEN),
        ("unit-stats", (32, 653, 118, 669), GREEN),
        ("home-base", (12, 680, 125, 696), GREEN),
        ("production-notice", (291, 586, 505, 603), TEAL),
        ("mission-year", (784, 726, 901, 741), TEAL),
    )]
    coordinates = (185, 678, 236, 696)
    items.append(element("tile-coordinates", "text", text(image, coordinates, GREEN, ocr, compact=True),
                         bounds(image, coordinates, {GREEN}), "glyph-pixels", "birth-hud"))
    return grouped(items, "Measured Fusion production notification and unit HUD", "birth-hud")


def render_state(image, state, vision, step):
    action, _, screen, _, _ = step
    if image.size != tuple(contract.FIXTURE["viewport"]):
        raise VisionError("Original Fusion production viewport does not match its fixture")
    if screen in ("workshop", "reactor-picker"):
        render, locations = fusion.locate(image, vision, state)
        return {**render, "screen": screen}, locations
    if screen == "production-picker":
        render, records = production_picker(image, vision.vision)
    elif screen == "base":
        render, records = base_panel(image, state, vision, action)
    else:
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        render = {"screen": "map"}
        records = birth_hud(image, vision.vision) if action == "complete-production" else []
    return render, {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, vision, frame, step):
    action, _, _, turn, modal = step
    deadline = time.monotonic() + 35
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        state = live_state(driver)
        if (state["modal_state"], state["world"]["turn"]) != (modal, turn):
            previous = None
            time.sleep(.25)
            continue
        try:
            with vision.Image.open(frame) as source:
                render, locations = render_state(source.convert("RGB"), state, vision, step)
            point = {"action": action, "render": render, "locations": locations, **state}
            contract.validate_point(point, step)
        except (VisionError, ProtocolError, ValueError) as error:
            last_error = error
            previous = None
            time.sleep(.25)
            continue
        if point == previous:
            return point
        previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original Fusion production did not settle at {action}: {last_error}")


def drive(driver, vision, directory, step, previous):
    action, control, _, turn, _ = step
    if control == "hold":
        STARTUP.timing.hold_units(driver)
        production.opening.wait_turn_complete(driver, vision, directory / "ready-for-turn.png")
    elif control == "stage":
        base = previous["human_base"]
        if (base["project_id"], base["raw_minerals"]) != (contract.MINERALS["project_id"], contract.MINERALS["natural"]):
            raise ProtocolError("Original Fusion production stock input needs the native confirmed project")
        production.fixture_tools.stage_minerals(driver, base, contract.MINERALS["natural"], contract.MINERALS["staged"])
    elif control == "next-turn":
        production.opening.next_turn(driver, vision, directory, action, turn)
    else:
        fusion.COMPONENT.send_control(driver, control)


def capture(driver, observer, vision, directory):
    terrain = STARTUP.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    trace = []
    for step in contract.STEPS:
        drive(driver, vision, directory, step, trace[-1] if trace else None)
        trace.append(observe(driver, vision, directory / f"{step[0]}.png", step))
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    output = {"trace": trace}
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
    directory = Path(tempfile.mkdtemp(prefix="fusion-production-", dir=args.artifacts))
    print(f"Private original Fusion production artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = fusion.prepare_source(driver)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original Fusion production observer changed during recording")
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
        print(f"Original Fusion production trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
