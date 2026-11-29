#!/usr/bin/env python3
"""Trace original Workshop Done and Cancel with no Apply on a new draft."""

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
from ui import workshop_creation_original as creation
from ui import workshop_research_auto_design_original as workshop
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-done-cancel.json"
CREATION_CASES = HERE / "cases/design-workshop-creation.json"
CREATION_REFERENCE = HERE / "observations/smacx-gog-2.0-design-workshop-creation.json"
START = workshop.START
SEED = creation.contract.FIXTURE["reference_rng_seed"]


def seeded_creation_reference():
    suite = read_json(CREATION_CASES)
    record = read_json(CREATION_REFERENCE)
    result, = validate_observations(record, suite).values()
    if record["repeat"] != 2:
        raise ProtocolError("Expected the independently repeated Applied Physics research fixture")
    return record["reference"], result


def install_fixture(driver):
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.casefold() == ".mp":
            path.unlink()
    terrain = START.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(), "gaian_source": creation.apply_source_fixture(driver)}


def render(driver, frame, image, vision, screen, state):
    ocr = vision.vision
    if image.size != (1024, 768):
        raise VisionError("Original Workshop exit requires the unscaled viewport")
    if screen == "map":
        vision.require_text(image, workshop.MAP_MENU, "MENU")
        items = [workshop.glyph(image, ocr, "map-menu", workshop.MAP_MENU, (228, 104, 24))]
        return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": items}, None
    location, quote = workshop.render(driver, frame, image, vision, screen, state, None)
    if screen == "city":
        for name, box, color in (
            ("current-project", (12, 638, 130, 654), (53, 61, 115)),
            ("turns", (28, 727, 113, 743), (68, 100, 160)),
        ):
            item = workshop.glyph(image, ocr, name, box, color)
            location["elements"].append(item)
    return location, quote


def observe(driver, vision, directory, step):
    frame = directory / f"{step['id']}.png"
    end = time.monotonic() + 35
    previous = None
    last = None
    while time.monotonic() < end:
        driver.snapshot(frame)
        try:
            state = workshop.current_state(driver, step["screen"])
            with vision.Image.open(frame) as image:
                locations, quote = render(driver, frame, image.convert("RGB"), vision, step["screen"], state)
            point = dict(state, workshop_quote=quote, locations=locations)
            if previous == point:
                return point
            previous = point
        except (VisionError, ValueError) as failure:
            previous = None
            last = failure
        time.sleep(.25)
    raise ProtocolError(f"Original Workshop exit did not settle at {step['id']}: {last}")


def capture(driver, observer, vision, directory, steps, known):
    source = install_fixture(driver)
    START.setup(driver, observer, vision, directory, SEED)
    initial = None
    trace = []
    for step in steps:
        control = step.get("control")
        if isinstance(control, str):
            START.base.raw_key(driver, control)
        elif control:
            driver.click(*control)
        state = observe(driver, vision, directory, step)
        world = state.pop("world")
        roster = state.pop("prototypes")
        if initial is None:
            if world != known["world"] or roster != known["initial_prototypes"]:
                raise ProtocolError("Original starting city/roster differs from the Applied Physics reference")
            initial = {"world": world, "initial_prototypes": roster, "queue": state["queue"]}
        if world != initial["world"] or state["queue"] != initial["queue"]:
            raise ProtocolError(f"Original all-player world or city queue changed at {step['id']}")
        changes = creation.prototype_changes(initial["initial_prototypes"], roster)
        trace.append(dict(state, action=step["id"], screen=step["screen"], control=control, prototype_changes=changes))
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    if initial is None:
        raise ProtocolError("Original Workshop exit sequence is empty")
    return source, {**initial, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Workshop exit case")
    case, = request["cases"]
    if case["input"]["fixture"] != creation.contract.FIXTURE:
        raise ProtocolError("Original Workshop exit requires the established Applied Physics fixture")
    reference, known = seeded_creation_reference()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-done-cancel-", dir=args.artifacts))
    print(f"Private original Workshop Done and Cancel captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        source, output = capture(driver, observer, vision, directory, case["input"]["steps"], known)
        for key in ("executable_sha256", "assets_sha256", "engine_version"):
            if driver.metadata[key] != reference[key]:
                raise ProtocolError(f"The original Workshop exit and creation sources differ in {key}")
        if any(source[key] != reference[key] for key in source):
            raise ProtocolError("The original Workshop exit changed the proven source fixture")
        fingerprint = hashlib.sha256(creation.fingerprint().encode("ascii"))
        for path in (Path(__file__), CASES, CREATION_CASES, CREATION_REFERENCE, Path(workshop.__file__)):
            fingerprint.update(path.read_bytes())
        metadata = dict(driver.metadata, contract=case["algorithm"], **source, adapter_sha256=fingerprint.hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original Workshop exit recording failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
