#!/usr/bin/env python3
"""Capture the original stock Reactor and Special Ability picker surfaces."""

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
from ui import workshop_component_locations_original as component
from ui import workshop_special_locations_contract as contract
from ui.save_load_locations_original import bounds, element
from ui.vision import VisionError


STOCK = component.stock
STARTUP = STOCK.startup
NESTED = component.nested
CASES = Path(__file__).resolve().parent / "cases/design-workshop-special-locations.json"
OUTLINE = (49, 78, 44)
BLUE = (92, 124, 188)
BLACK = (0, 0, 0)
REACTOR_BACKGROUND = {BLACK, (13, 23, 36), (27, 33, 31), (14, 34, 67)}


def fingerprint():
    digest = hashlib.sha256(component.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def glyph(image, ocr, name, box, color, parent):
    label, ink = component.read_ink(image, box, color, ocr)
    if ink is None:
        raise VisionError(f"Original Workshop glyphs are absent from {name}")
    return element(name, "text", label, ink, "glyph-pixels", parent)


def reactor(image, ocr, draft):
    pixels = image.load()
    frame = component.painted_frame(pixels)
    result = [element("picker-frame", "panel", "Reactor picker", frame, "visible-painted-frame")]
    for row, column, box in component.cell_frames(pixels, frame):
        left, top, right, bottom = box
        identity = f"reactor-{column}"
        label_region = (left + 3, top + 2, right - 3, top + 20)
        label, label_ink = component.read_ink(image, label_region, STOCK.PICKER_LABEL, ocr)
        result.append(element(identity, "option", label, box, "painted-frame", "picker-frame",
                              row=row, column=column, highlighted=pixels[left + 1, top] == spatial.FRAME_GREEN,
                              selected=column == 0 and draft["reactor_id"] == 1))
        if label is not None:
            result.extend((
                element("reactor-name", "text", label, label_ink, "glyph-pixels", identity),
                glyph(image, ocr, "reactor-power", (left + 2, bottom - 18, right - 20, bottom - 2),
                      STOCK.WORKSHOP_TEXT, identity),
                glyph(image, ocr, "reactor-value", (right - 13, bottom - 18, right - 2, bottom - 2),
                      STOCK.WORKSHOP_TEXT, identity),
            ))
        art = spatial.measure_bounds(image, (left + 3, top + 20, right - 3, bottom - 18),
                                     (lambda pixel: pixel not in REACTOR_BACKGROUND) if label else
                                     (lambda pixel: pixel == component.SILHOUETTE))
        result.append(element(f"reactor-art-{column}", "image", label or "Reactor silhouette", art,
                              "painted-illustration-pixels", identity))
    return result


def dialog_outline(image, search):
    left, top, right, bottom = search
    pixels = image.load()
    edges = [(y, x1, x2) for y in range(top, bottom) for x1, x2 in NESTED.runs(
        range(left, right), lambda x: pixels[x, y] == OUTLINE, (.97 * (right - left), right - left)
    )]
    if len(edges) != 2:
        raise VisionError("Original Workshop dialog exterior needs two painted horizontal strokes")
    (y1, x1, x2), (y2, lower_left, lower_right) = edges
    if x1 != lower_left or abs(x2 - lower_right) > 1 or any(
        pixels[x, y] != OUTLINE for x in (x1, x2 - 1) for y in range(y1 + 1, y2)
    ):
        raise VisionError("Original Workshop dialog exterior lacks its continuous side strokes")
    return [x1, y1, max(x2, lower_right), y2 + 1]


def buttons(image, ocr, specs):
    for name, box, ink in specs:
        text = glyph(image, ocr, f"{name}-label", ink, BLACK, name)
        yield element(name, "button", text["label"], bounds(image, box, spatial.CONTROL_FILL), "painted-control", "dialog")
        yield text


def ability_dialog(image, ocr, warning):
    if warning:
        scope, heading, title = (161, 280, 861, 487), (174, 287, 850, 316), (399, 293, 613, 312)
        controls = (("ok", (180, 449, 843, 479), (485, 457, 533, 472)),)
    else:
        scope, heading, title = (192, 330, 832, 438), (204, 338, 820, 366), (404, 343, 612, 361)
        controls = (
            ("ok", (208, 401, 511, 429), (332, 408, 382, 421)),
            ("cancel", (511, 401, 815, 429), (617, 408, 710, 421)),
        )
    caption = glyph(image, ocr, "title", title, BLUE, "title-panel")
    result = [
        element("dialog", "dialog", caption["label"], dialog_outline(image, scope), "painted-outline"),
        element("title-panel", "panel", "Dialog title panel", bounds(image, heading, {OUTLINE}), "painted-frame", "dialog"),
        caption,
    ]
    if warning:
        result.extend((
            element("portrait", "image", "Chief Engineer illustration",
                    bounds(image, (174, 317, 379, 442), {(30, 53, 30)}), "painted-frame", "dialog"),
            element("body-panel", "panel", "Prerequisite text",
                    bounds(image, (379, 317, 850, 369), {OUTLINE}), "painted-frame", "dialog"),
            glyph(image, ocr, "line-1", (383, 321, 833, 342), BLUE, "body-panel"),
            glyph(image, ocr, "line-2", (383, 343, 828, 363), BLUE, "body-panel"),
        ))
    else:
        row = (207, 368, 815, 394)
        label = glyph(image, ocr, "ability-label", (213, 375, 359, 390), BLACK, "ability-row")
        result.extend((
            element("ability-row", "option", label["label"], bounds(image, row, {OUTLINE}), "painted-frame",
                    "dialog", selected=True),
            element("ability-selection", "selection-highlight", label["label"],
                    bounds(image, row, {(104, 140, 196), (120, 164, 212)}), "painted-highlight",
                    "ability-row", selected=True),
            label,
        ))
    result.extend(buttons(image, ocr, controls))
    return result


def locate(image, vision, screen, state):
    if image.size != tuple(contract.SIZE):
        raise VisionError("Original Workshop Reactor and Ability require the unscaled viewport")
    ocr = vision.vision
    modal = state["modal_state"]
    if screen in (contract.SPECIAL_ONE, contract.SPECIAL_TWO):
        caption, _ = component.read_ink(image, (380, 580, 651, 616), STOCK.WORKSHOP_TEXT, ocr)
        if caption != "DESIGN WORKSHOP":
            raise VisionError("Original Special Ability overlay lacks the Workshop beneath")
        records = ability_dialog(image, ocr, screen == contract.SPECIAL_TWO)
    else:
        render = STOCK.read_render(image, modal, ocr)
        if bool(render) != bool(modal):
            raise VisionError("Original Workshop Reactor and Ability screen did not match its native modal")
        records = reactor(image, ocr, state["draft"]) if screen == contract.REACTOR else []
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, path, vision, action, screen, baseline):
    previous = None
    last_error = None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = STOCK.live_state(driver)
        if state["modal_state"] != contract.SCREEN_MODAL[screen] or state["workshop_open"] != (screen != "map"):
            previous = None
            time.sleep(.25)
            continue
        if baseline and (state["world"] != baseline["world"] or state["prototypes"] != baseline["prototypes"]):
            raise ProtocolError("Original Workshop Reactor or Ability changed the world or active prototypes")
        try:
            with vision.Image.open(path) as source:
                locations = locate(source.convert("RGB"), vision, screen, state)
            point = {"action": action, "screen": screen, "modal_state": state["modal_state"],
                     "draft": state["draft"], "locations": locations, "world_and_prototypes_unchanged": True}
            contract.validate_point(point)
        except (VisionError, ProtocolError, ValueError) as error:
            last_error = error
            previous = None
            time.sleep(.25)
            continue
        if point == previous:
            return state, point
        previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original Workshop Reactor or Ability did not settle at {action}: {last_error}")


def capture(driver, observer, vision, directory):
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = STARTUP.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    baseline = None
    trace = []
    for action, control, screen in contract.STEPS:
        component.send_control(driver, control)
        state, point = observe(driver, directory / f"{action}.png", vision, action, screen, baseline)
        if baseline is None:
            baseline = state
            human, = [player for player in state["world"]["players"] if player["is_human"]]
            if (human["id"], human["owned_tech_ids"]) != (1, [6]):
                raise ProtocolError("Original Reactor and Ability fixture did not start with stock Ecology")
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
    directory = Path(tempfile.mkdtemp(prefix="reactor-ability-", dir=args.artifacts))
    print(f"Private original Workshop Reactor and Ability capture: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original Workshop Reactor and Ability observer changed during capture")
        write_response(dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                            map_sha256=hashlib.sha256(terrain).hexdigest(), ocr_version=vision.vision.version,
                            ocr_model_sha256=vision.vision.model_sha256),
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
        print(f"Original Workshop Reactor and Ability trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
