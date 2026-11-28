#!/usr/bin/env python3
"""Trace original pending social policy through one normal owner turn."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_opening_original as opening
from state_trace import original
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import social_engineering_original as social
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "social-politics-activation.json"
PROFILE = "social-politics-activation-v1"


def fingerprint():
    digest = hashlib.sha256(social.fingerprint().encode("ascii"))
    digest.update(opening.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def point(driver, observation, identities, action):
    state = opening.opening_state(driver, observation["world"], identities)
    state["social_engineering"] = {
        f"player:{owner}": fields for owner, fields in observation["factions"].items()
    }
    state["social_engineering_ui"] = {
        field: observation[field] for field in ("screen", "draft", "politics_labels")
    }
    return {"id": action["id"], "after_action": action["id"], "state": state}


def capture(case, args, path):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, path)
        sources = social.prepare_game(driver, "doctrine-loyalty")
        original.setup(driver, observer, vision, path, original.FIXTURE["reference_rng_seed"])
        initial = social.checkpoint(driver, vision, path / "initial.png", False)
        identities = original.Identity(initial["world"])
        human, = [player for player in initial["world"]["players"] if player["is_human"]]
        if (human["id"], human["owned_tech_ids"], initial["factions"]["1"]["energy"]) != (1, [43], 111):
            raise ProtocolError("original Social Engineering activation fixture did not initialize")
        turn = 1
        output = {"checkpoints": []}
        for action in case["input"]["actions"]:
            kind, identifier = action["kind"], action["id"]
            frame = path / f"{identifier}.png"
            opened = False
            if kind == "initial-snapshot":
                observed = initial
            else:
                if kind == "hold-all-ready-human-units":
                    original.timing.hold_units(driver)
                    opening.wait_turn_complete(driver, vision, frame)
                elif kind == "end-turn":
                    turn += 1
                    opening.next_turn(driver, vision, path, identifier, turn)
                else:
                    control, opened = social.ACTIONS[kind]
                    if isinstance(control, str):
                        original.base.raw_key(driver, control)
                    else:
                        driver.click(*control)
                observed = social.checkpoint(driver, vision, frame, opened)
            if observed["world"]["turn"] != turn:
                raise ProtocolError(f"unexpected original turn at {identifier}")
            output["checkpoints"].append(point(driver, observed, identities, action))
            (path / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
        validate_reference_output(output, case["input"])
        metadata = dict(driver.metadata, sources=sources, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    cases = load_request()["cases"]
    declared = read_json(CASES)["cases"]
    if any(case not in declared for case in cases):
        raise ProtocolError("undeclared original Social Engineering activation input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="activation-", dir=args.artifacts))
    metadata = None
    results = []
    for case in cases:
        path = root / case["id"]
        path.mkdir()
        current, output = capture(case, args, path)
        if metadata is not None and current != metadata:
            raise ProtocolError("original Social Engineering runtime or sources changed across cases")
        metadata = current
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("original Social Engineering activation recorder changed during execution")
    write_response(dict(metadata, contract=PROFILE, algorithm=ALGORITHM, adapter_sha256=initial), results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"original Social Engineering activation capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
