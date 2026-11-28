#!/usr/bin/env python3
"""Observe recreation of an original Workshop design retired from two cities."""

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
from ui import spatial, workshop_coastal_foil_original as weapon
from ui import workshop_two_base_retirement_original as retire
from ui import workshop_two_base_upgrade_original as two_base
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-retired-design-recreation.json"
REFERENCE = HERE / "observations/smacx-gog-2.0-design-workshop-two-base-retirement.json"
START = two_base.START
WORKSHOP = two_base.WORKSHOP
MODAL = {"map": 0, "workshop": 1, "weapon": 2, "city": 0, "queue": 1}


def retirement_prefix(checkpoint):
    suite = read_json(retire.CASES)
    reference = read_json(REFERENCE)
    output, = validate_observations(reference, suite).values()
    case, = suite["cases"]
    if reference["repeat"] != 2 or checkpoint != "return-to-map" or output["trace"][-1]["action"] != checkpoint:
        raise ProtocolError("Original recreation requires the verified two-city retirement through the map return")
    return case["input"], output["trace"], reference["reference"]


def observe(driver, vision, directory, step):
    frame = directory / f"{step['id']}.png"
    screen = step["screen"]
    previous, diagnostic = None, None
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            state, footer = two_base.all_native(driver, step)
            if (state["world"]["turn"], state["modal_state"], state["workshop_open"]) != (
                    5, MODAL[screen], screen in ("workshop", "weapon"),
            ):
                raise VisionError("Original recreation view has not settled")
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
            if image.size != (1024, 768):
                raise VisionError("Original recreation requires the unscaled viewport")
            preview = None
            if screen == "workshop":
                items, preview = WORKSHOP.workshop_layout(driver, frame, image, vision)
                cost, = [row for row in items if row["id"] == "draft-cost"]
                if cost["label"] == "COST: &" and preview["cost_minerals"] == 8:
                    cost["label"] = "COST: 8"
                locations = {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": items}
            elif screen == "weapon":
                items = WORKSHOP.weapon_layout(image, vision.vision, state["draft"])
                for row in items:
                    row["label"] = weapon.WEAPON_OCR_ALIASES.get(row["label"], row["label"])
                locations = {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": items}
            else:
                locations = retire.render(driver, frame, image, vision, state, footer, step)
            point = dict(state, action=step["id"], screen=screen, city=step.get("city"),
                         controls=step["controls"], locations=locations, workshop_preview=preview)
        except (VisionError, ValueError) as failure:
            previous, diagnostic = None, failure
        else:
            if point == previous:
                return point
            previous = point
        time.sleep(.25)
    raise ProtocolError(f"Original recreation checkpoint {step['id']} did not settle: {diagnostic}")


def capture(driver, observer, vision, directory, config):
    prefix, expected, before = retirement_prefix(config["start_checkpoint"])
    preparation = directory / "retirement-preparation"
    preparation.mkdir()
    terrain, source, _, _, prepared = retire.capture(driver, observer, vision, preparation, prefix)
    if prepared != expected:
        raise ProtocolError("Fresh original Retire preparation differs from the frozen reference")
    initial = dict(prepared[-1], workshop_preview=None)
    trace = [initial]
    for step in config["steps"]:
        for control in step["controls"]:
            if isinstance(control, str):
                START.base.raw_key(driver, control)
            else:
                driver.click(*control)
        two_base.funded.pointer.move(driver, [20, 20])
        point = observe(driver, vision, directory, step)
        trace.append(point)
        (directory / "recreation-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    return terrain, source, before, trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Workshop recreation case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-retired-design-recreation-", dir=args.artifacts))
    print(f"Private original recreation captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        terrain, source, before, trace = capture(driver, observer, vision, directory, case["input"])
        digest = hashlib.sha256(terrain).hexdigest()
        if (digest != before["map_sha256"] or source != before["gaian_source"]
                or any(driver.metadata[key] != before[key]
                       for key in ("executable_sha256", "assets_sha256", "engine_version"))):
            raise ProtocolError("Fresh original recreation differs from the recorded retirement fixture")
        fingerprint = hashlib.sha256(before["adapter_sha256"].encode("ascii"))
        for path in (Path(__file__), CASES, REFERENCE, retire.CASES, Path(retire.__file__), Path(WORKSHOP.__file__), Path(weapon.__file__)):
            fingerprint.update(path.read_bytes())
        metadata = dict(driver.metadata, adapter_sha256=fingerprint.hexdigest(), contract=case["algorithm"],
                        map_sha256=digest, gaian_source=source, paired_adapter_sha256=before["adapter_sha256"],
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": {"trace": trace}}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original Workshop recreation failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
