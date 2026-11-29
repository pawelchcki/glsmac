#!/usr/bin/env python3
"""Observe duplicate filtering and first-slot clearing in the original Workshop."""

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
from ui import workshop_neural_abilities_original as neural
from ui import workshop_research_auto_design_original as workshop
from ui import workshop_tooltips_original as tooltips
from ui.save_load_locations_original import bounds, element
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-second-ability-eligibility.json"
REFERENCE = HERE / "observations/smacx-gog-2.0-design-workshop-neural-abilities.json"
START = neural.STARTUP
STOCK = neural.STOCK
SPECIAL = neural.special
MODALS = {"map": 0, "workshop": 1, "ability-one": 2, "ability-two": 2}
NEUTRAL = [10, 10]


def prior_record():
    record = read_json(REFERENCE)
    earlier, = validate_observations(record, read_json(neural.CASES)).values()
    if record["repeat"] != 2:
        raise ProtocolError("Original Neural Grafting reference is not an independent repeated run")
    return record["reference"], earlier


def measured_workshop(driver, image, ocr, render):
    observed = neural.workshop_cards(image, ocr, render)
    window, native = neural.geometry.native_bounds(driver)
    origin_x, origin_y, _, _ = window["client_bounds"]
    for row in observed:
        name = row["id"]
        if name in ("ability-1", "ability-2"):
            rectangle = neural.geometry.geometry.translate_rect(native[name], origin_x, origin_y)
            if row["bounds"] != neural.geometry.geometry.card_frame(rectangle):
                raise VisionError(f"Original {name} card painted and native rectangles differ")
            row["measurement"] = "native-rect-and-paint"
    for name in ("apply", "done", "cancel"):
        rectangle = neural.geometry.geometry.translate_rect(native[name], origin_x, origin_y)
        left, top, right, bottom = rectangle
        painted = bounds(image, rectangle, spatial.CONTROL_FILL)
        if painted != rectangle:
            raise VisionError(f"Original {name} button painted and native rectangles differ")
        observed.extend((
            element(name, "button", name.upper(), painted, "native-rect-and-paint", "workshop"),
            SPECIAL.glyph(image, ocr, f"{name}-label", (left + 3, top + 2, right - 3, bottom - 2), SPECIAL.BLACK, name),
        ))
    observed[0]["bounds"] = neural.union([row["bounds"] for row in observed[1:]])
    return observed


def observe(driver, frame, vision, view):
    previous = None
    last_error = None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        state = STOCK.live_state(driver)
        if state["modal_state"] != MODALS[view] or state["workshop_open"] != (view != "map"):
            previous = None
            time.sleep(.25)
            continue
        try:
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
            if image.size != (1024, 768):
                raise VisionError("Original Workshop duplicate filtering requires the unscaled viewport")
            quote = None
            if view in ("ability-one", "ability-two"):
                items = neural.ability_picker(image, vision.vision)
            elif view == "workshop":
                quote = STOCK.read_render(image, 1, vision.vision)
                items = measured_workshop(driver, image, vision.vision, quote)
            else:
                vision.require_text(image, workshop.MAP_MENU, "MENU")
                items = [workshop.glyph(image, vision.vision, "map-menu", workshop.MAP_MENU, (228, 104, 24))]
            point = {
                "draft": state["draft"], "render": quote,
                "locations": {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": items},
            }
            current = state, point
            if current == previous:
                return current
            previous = current
        except (VisionError, ValueError) as failure:
            previous = None
            last_error = failure
        time.sleep(.25)
    raise ProtocolError(f"Original Workshop ability checkpoint {frame.stem} did not settle: {last_error}")


def capture(driver, observer, vision, directory, plan, earlier):
    terrain = START.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.casefold() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    source = neural.prepare_source(driver)
    START.setup(driver, observer, vision, directory, plan["fixture"]["reference_rng_seed"])
    baseline = None
    trace = []
    for step in plan["steps"]:
        command = step.get("control")
        if command is not None:
            neural.COMPONENT.send_control(driver, command)
        if step.get("park"):
            tooltips.move(driver, NEUTRAL)
        state, point = observe(driver, directory / f"{step['id']}.png", vision, step["screen"])
        if baseline is None:
            baseline = {"world": state["world"], "initial_prototypes": state["prototypes"]}
            if baseline != {key: earlier[key] for key in baseline}:
                raise ProtocolError("Fresh original world differs from the earlier Neural Grafting fixture")
        existing = [row for row in state["prototypes"] if row["slot"] != 64]
        if state["world"] != baseline["world"] or existing != baseline["initial_prototypes"]:
            raise ProtocolError(f"Original Workshop changed the all-player world or existing designs at {step['id']}")
        design = next((record for record in state["prototypes"] if record["slot"] == 64), None)
        trace.append(dict(point, action=step["id"], screen=step["screen"], control=command, committed_design=design))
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
        raise ProtocolError("Expected the declared original second ability eligibility case")
    case, = request["cases"]
    if case["input"]["fixture"] != neural.contract.FIXTURE:
        raise ProtocolError("Original second ability case requires the established Neural Grafting fixture")
    reference, earlier = prior_record()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-second-ability-", dir=args.artifacts))
    print(f"Private original second ability captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        terrain, source, output = capture(driver, observer, vision, directory, case["input"], earlier)
        for key in ("executable_sha256", "assets_sha256", "engine_version"):
            if driver.metadata[key] != reference[key]:
                raise ProtocolError(f"Original second ability case differs in {key}")
        digest = hashlib.sha256(neural.fingerprint().encode("ascii"))
        for path in (Path(__file__), CASES, REFERENCE, Path(workshop.__file__), Path(tooltips.__file__)):
            digest.update(path.read_bytes())
        terrain_digest = hashlib.sha256(terrain).hexdigest()
        if source != reference["gaian_source"] or terrain_digest != reference["map_sha256"]:
            raise ProtocolError("Original second ability fixture differs from the proven source")
        metadata = dict(driver.metadata, adapter_sha256=digest.hexdigest(), contract=case["algorithm"],
                        map_sha256=terrain_digest, gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original second ability eligibility failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
