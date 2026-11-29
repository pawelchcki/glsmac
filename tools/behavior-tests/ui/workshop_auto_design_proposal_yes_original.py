#!/usr/bin/env python3
"""Observe original acceptance of the automatic Workshop designs proposal."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import workshop_research_auto_design_original as enabled
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-auto-design-proposal-yes.json"
PAIR = HERE / "observations/smacx-gog-2.0-design-workshop-research-auto-design.json"
PAIR_SHA256 = "071a53272476975cfb758946fa4a91b62dcd6abc3a2027c37e31412847cfe5f4"
START = enabled.START
PAIRED_VARIANT = {
    "research-goals": 0, "physics-breakthrough": 0, "next-goals": 1, "choose-mobility": "BACK",
    "monument-gallery": "CLOSE", "mobility-breakthrough": 1, "auto-design-proposal": "no",
    "focus-show-proposals": "yes",
}
PREPARATORY_KEYS = {"close-stock-workshop": "Escape", "close-physics-workshop": "Escape", "end-turn-to-2": "h"}


def paired_sources(config):
    receipt = PAIR.read_bytes()
    record = read_json(PAIR)
    if hashlib.sha256(receipt).hexdigest() != PAIR_SHA256 or record["repeat"] != 2:
        raise ProtocolError("The previously observed original Auto Design proposal differs")
    suite = read_json(enabled.CASES)
    paired_case, = suite["cases"]
    if config != {"paired_case": paired_case["id"], "diverge_after": "focus-show-proposals"}:
        raise ProtocolError("The proposal case must use the frozen enabled research fixture")
    result = validate_observations(record, suite)[paired_case["id"]]
    return record["reference"], paired_case["input"], result["trace"]


def send(driver, control):
    if isinstance(control, str):
        START.base.raw_key(driver, control)
    else:
        driver.click(*control)


def observe(driver, vision, directory, action, control, screen, turn, variant=None):
    point = enabled.observe(driver, vision, directory / f"{action}.png", screen, turn, variant)
    return dict(point, action=action, control=control)


def pinned_prefix(driver, vision, directory, paired):
    observed = []
    for fixture in paired:
        action = fixture["action"]
        control = fixture["control"]
        if action in PREPARATORY_KEYS:
            send(driver, PREPARATORY_KEYS[action])
        send(driver, control)
        checkpoint = observe(driver, vision, directory, action, control, fixture["screen"],
                             fixture["world"]["turn"], PAIRED_VARIANT.get(action))
        if checkpoint != fixture:
            keys = [key for key in checkpoint if checkpoint[key] != fixture[key]]
            raise ProtocolError(f"Fresh original proposal prefix differs at {action}: {keys}")
        observed.append(checkpoint)
        print(f"Verified original proposal prefix {action}", file=sys.stderr, flush=True)
        if action == "focus-show-proposals":
            break
    if not observed or observed[-1]["action"] != "focus-show-proposals":
        raise ProtocolError("The declared paired original prefix did not reach Yes")
    (directory / "verified-prefix.json").write_text(json.dumps(observed, indent=2) + "\n")
    return observed


def capture(driver, observer, vision, directory, fixture, paired):
    source = enabled.install_fixture(driver, fixture)
    enabled.setup(driver, observer, vision, directory, fixture["seed"])
    prefix = pinned_prefix(driver, vision, directory, paired)
    by_action = {point["action"]: point for point in paired}
    trace = prefix[-2:]

    def step(action, control, screen, variant=None, park_pointer=False):
        send(driver, control)
        if park_pointer:
            subprocess.run(["xdotool", "mousemove", "10", "10"], env=driver.env, check=True, timeout=5)
        point = observe(driver, vision, directory, action, control, screen, 6, variant)
        if point["prototypes"] != trace[0]["prototypes"] or point["queue"] != trace[0]["queue"]:
            raise ProtocolError(f"The original proposal unexpectedly changed the prototype table or queue at {action}")
        expected = by_action["choose-flexibility" if any(p["action"] == "choose-flexibility" for p in trace)
                             or action == "choose-flexibility" else "focus-show-proposals"]["world"]
        if point["world"] != expected:
            raise ProtocolError(f"The original proposal all-player world differs at {action}")
        if park_pointer:
            point["pointer_move"] = [10, 10]
        trace.append(point)
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {action}", file=sys.stderr, flush=True)
        return point

    step("accept-proposal", [509, 401], "workshop")
    step("cancel-recon-proposal", [725, 524], "workshop", park_pointer=True)
    step("cancel-scout-proposal", [725, 524], "goals", 2)
    step("choose-flexibility", by_action["choose-flexibility"]["control"], "map")
    for action in ("mobility-city", "mobility-production", "cancel-mobility-production", "close-mobility-city"):
        expected = by_action[action]
        point = step(action, expected["control"], expected["screen"])
        if point != expected:
            raise ProtocolError(f"The original acceptance branch did not return to the common city state at {action}")
    return source, {"pair_sha256": PAIR_SHA256, "verified_prefix_count": len(prefix), "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original proposal acceptance case")
    case, = request["cases"]
    reference, fixture, paired = paired_sources(case["input"])
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-auto-design-proposal-yes-", dir=args.artifacts))
    print(f"Private original Workshop proposal acceptance captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        source, output = capture(driver, observer, vision, directory, fixture, paired)
        for key in ("assets_sha256", "executable_sha256", "engine_version"):
            if driver.metadata[key] != reference[key]:
                raise ProtocolError(f"Original proposal case changes paired {key}")
        if any(source[key] != reference[key] for key in source):
            raise ProtocolError("Original proposal case differs from its paired source fixture")
        fingerprint = hashlib.sha256()
        for file in (Path(__file__), CASES, Path(enabled.__file__), PAIR):
            fingerprint.update(file.read_bytes())
        metadata = dict(driver.metadata, contract=case["algorithm"], **source, adapter_sha256=fingerprint.hexdigest(),
                        pair_adapter_sha256=reference["adapter_sha256"],
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original automatic design proposal acceptance failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
