#!/usr/bin/env python3
"""Observe the original Workshop research sequence with automatic design disabled."""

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
CASES = HERE / "cases/design-workshop-research-auto-design-off.json"
PAIR = HERE / "observations/smacx-gog-2.0-design-workshop-research-auto-design.json"
PAIR_SHA256 = "071a53272476975cfb758946fa4a91b62dcd6abc3a2027c37e31412847cfe5f4"
START = enabled.START


def paired_sources(fixture):
    record = read_json(PAIR)
    if hashlib.sha256(PAIR.read_bytes()).hexdigest() != PAIR_SHA256 or record["repeat"] != 2:
        raise ProtocolError("The independently recorded Auto Design enabled reference differs")
    pair_cases = read_json(enabled.CASES)
    source, = pair_cases["cases"]
    if fixture["paired_case"] != source["id"] or source["input"] != dict(
        {key: value for key, value in fixture.items() if key != "paired_case"}, auto_design=True,
    ):
        raise ProtocolError("The two research fixtures must differ by the Auto Design option alone")
    reference = validate_observations(record, pair_cases)[source["id"]]
    keyed = {item["action"]: item for item in reference["trace"]}
    return record["reference"], keyed


def current_preferences(state, expected):
    settings = {row["label"]: row["selected"] for row in state["locations"]["elements"] if row["role"] == "checkbox"}
    if settings[enabled.AUTO_DESIGN] is not expected or settings[enabled.AUTO_PRUNE] is not True:
        raise ProtocolError(f"Original Auto Design setting did not settle at {expected} with Auto-prune enabled")


def capture(driver, observer, vision, directory, fixture, paired):
    source = enabled.install_fixture(driver, fixture)
    enabled.setup(driver, observer, vision, directory, fixture["seed"])
    points = []
    previous = None

    def step(action, control, screen, turn, variant=None, prior_keys=()):
        nonlocal previous
        for key in prior_keys:
            START.base.raw_key(driver, key)
        if isinstance(control, str):
            START.base.raw_key(driver, control)
        elif control is not None:
            driver.click(*control)
        point = enabled.observe(driver, vision, directory / f"{action}.png", screen, turn, variant)
        world = point["world"]
        if previous is not None and previous["world"]["turn"] == turn:
            allowances = ("research_target", "research_accumulated") if action in {
                "choose-physics", "choose-mobility", "close-monuments", "choose-flexibility",
            } else ()
            for before, after in zip(previous["world"]["players"], world["players"], strict=True):
                if any(after[key] != value for key, value in before.items() if not before["is_human"] or key not in allowances):
                    raise ProtocolError(f"Original player changed unexpectedly at {action}")
            if any(previous["world"][key] != world[key] for key in ("units", "bases", "map")):
                raise ProtocolError(f"Original entities changed unexpectedly at {action}")
        if action in paired and world != paired[action]["world"]:
            raise ProtocolError(f"The all-player world differs from the enabled case at {action}")
        input_ = list(control) if isinstance(control, (tuple, list)) else control
        state = dict(point, action=action, control=input_)
        points.append(state)
        (directory / "trace-progress.json").write_text(json.dumps(points, indent=2) + "\n")
        print(f"Captured {action}", file=sys.stderr, flush=True)
        previous = state
        return state

    def replay(action, variant=None, prior_keys=()):
        point = paired[action]
        return step(action, point["control"], point["screen"], point["world"]["turn"], variant, prior_keys)

    current_preferences(replay("stock-auto-settings"), True)
    current_preferences(replay("draft-auto-off"), False)
    current_preferences(replay("pause-for-turns"), False)
    current_preferences(replay("disable-tutorials"), False)
    replay("accept-settings")
    committed = step("reopen-committed-settings", "ctrl+p", "preferences", 1)
    current_preferences(committed, False)
    step("close-committed-settings", (300, 520), "map", 1)
    replay("research-goals", 0)
    replay("choose-physics")
    replay("stock-workshop")
    replay("stock-weapon")
    replay("close-stock-workshop", prior_keys=("Escape",))
    for action in ("stock-city", "stock-production", "cancel-stock-production", "close-stock-city"):
        replay(action)
    for turn in (2, 3, 4):
        replay(f"end-turn-to-{turn}", prior_keys=("h",) if turn == 2 else ())
    replay("physics-breakthrough", 0)
    replay("next-goals", 1)
    replay("choose-mobility", "BACK")
    replay("monument-gallery", "CLOSE")
    replay("close-monuments")
    replay("physics-workshop")
    replay("physics-weapon")
    replay("close-physics-workshop", prior_keys=("Escape",))
    for action in ("physics-city", "physics-production", "cancel-physics-production", "close-physics-city"):
        replay(action)
    replay("mobility-breakthrough", 1)

    step("acknowledge-mobility", paired["auto-design-proposal"]["control"], "goals", 6, 2)
    replay("choose-flexibility")
    replay("mobility-workshop")
    # The disabled roster leaves the new Laser draft open. Use Cancel so this
    # inspection does not create a manual design when leaving the Workshop.
    step("close-mobility-workshop", (725, 524), "map", 6)
    for action in ("mobility-city", "mobility-production", "cancel-mobility-production", "close-mobility-city"):
        replay(action)
    current_preferences(replay("final-auto-settings"), False)
    replay("finish")
    return source, {"pair_sha256": PAIR_SHA256, "trace": points}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Auto Design disabled fixture")
    case, = request["cases"]
    reference, paired = paired_sources(case["input"])
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-auto-design-off-", dir=args.artifacts))
    print(f"Private original Workshop Auto Design disabled captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        source, output = capture(driver, observer, vision, directory, case["input"], paired)
        for key in ("assets_sha256", "executable_sha256", "engine_version"):
            if driver.metadata[key] != reference[key]:
                raise ProtocolError(f"Original pair differs in {key}")
        if any(source[key] != reference[key] for key in source):
            raise ProtocolError("Original pair fixture transport differs")
        fingerprint = hashlib.sha256()
        for path in (Path(__file__), CASES, Path(enabled.__file__), PAIR):
            fingerprint.update(path.read_bytes())
        metadata = dict(driver.metadata, contract=case["algorithm"], **source,
                        adapter_sha256=fingerprint.hexdigest(), pair_adapter_sha256=reference["adapter_sha256"],
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original Workshop Auto Design disabled capture failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
