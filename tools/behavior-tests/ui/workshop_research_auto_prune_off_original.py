#!/usr/bin/env python3
"""Observe original Workshop research while only Auto-prune is disabled."""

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
CASES = HERE / "cases/design-workshop-research-auto-prune-off.json"
PAIR = HERE / "observations/smacx-gog-2.0-design-workshop-research-auto-design.json"
PAIR_SHA256 = "071a53272476975cfb758946fa4a91b62dcd6abc3a2027c37e31412847cfe5f4"
START = enabled.START
VARIANT = {
    "research-goals": 0, "physics-breakthrough": 0, "next-goals": 1,
    "choose-mobility": "BACK", "monument-gallery": "CLOSE", "mobility-breakthrough": 1,
    "focus-show-proposals": "yes", "focus-decline-proposals": "no", "post-mobility-goals": 2,
}
PREPARATORY_KEY = {"close-stock-workshop": "Escape", "close-physics-workshop": "Escape", "end-turn-to-2": "h"}


def paired_sources(fixture):
    record = read_json(PAIR)
    if hashlib.sha256(PAIR.read_bytes()).hexdigest() != PAIR_SHA256 or record["repeat"] != 2:
        raise ProtocolError("The independently recorded default automation reference differs")
    suite = read_json(enabled.CASES)
    case, = suite["cases"]
    automated = {key: value for key, value in fixture.items() if key != "paired_case"}
    if fixture["paired_case"] != case["id"] or case["input"] != dict(automated, auto_prune=True):
        raise ProtocolError("The two research fixtures must differ by the Auto-prune option alone")
    result = validate_observations(record, suite)[case["id"]]
    return record["reference"], result["trace"]


def preferences(point, prune):
    checks = {row["label"]: row["selected"] for row in point["locations"]["elements"] if row["role"] == "checkbox"}
    if checks[enabled.AUTO_DESIGN] is not True or checks[enabled.AUTO_PRUNE] is not prune:
        raise ProtocolError("Original settings do not preserve Auto Design and the declared Auto-prune state")


def dispatch(driver, control):
    if isinstance(control, str):
        START.base.raw_key(driver, control)
    else:
        driver.click(*control)


def continuation(driver, vision, frame):
    def read(source):
        image = source.convert("RGB")
        try:
            enabled.research_layout(image, vision.vision, 2)
        except VisionError:
            enabled.proposals_layout(image, vision.vision, "no")
            return "proposals"
        return "goals"

    return vision.wait(driver, read, frame, 40)


def capture(driver, observer, vision, directory, fixture, paired):
    source = enabled.install_fixture(driver, fixture)
    enabled.setup(driver, observer, vision, directory, fixture["seed"])
    by_action = {point["action"]: point for point in paired}
    points = []

    def step(action, control, screen, turn, variant=None, already_sent=False):
        if not already_sent:
            dispatch(driver, control)
        point = enabled.observe(driver, vision, directory / f"{action}.png", screen, turn, variant)
        reference = by_action.get(action)
        if reference is not None and point["world"] != reference["world"]:
            raise ProtocolError(f"The live all-player world differs from the default automation case at {action}")
        if point["queue"] != by_action["stock-auto-settings"]["queue"]:
            raise ProtocolError(f"The live production queue changed at {action}")
        points.append(dict(point, action=action, control=control))
        (directory / "trace-progress.json").write_text(json.dumps(points, indent=2) + "\n")
        print(f"Captured {action}", file=sys.stderr, flush=True)
        return point

    def replay(action):
        reference = by_action[action]
        if action in PREPARATORY_KEY:
            dispatch(driver, PREPARATORY_KEY[action])
        return step(action, reference["control"], reference["screen"], reference["world"]["turn"], VARIANT.get(action))

    preferences(replay("stock-auto-settings"), True)
    preferences(step("draft-prune-off", [427, 220], "preferences", 1), False)
    for action in ("pause-for-turns", "disable-tutorials"):
        preferences(replay(action), False)
    replay("accept-settings")
    preferences(step("reopen-committed-prune", "ctrl+p", "preferences", 1), False)
    step("close-committed-prune", [300, 520], "map", 1)

    start = next(index for index, point in enumerate(paired) if point["action"] == "research-goals")
    for reference in paired[start:]:
        replay(reference["action"])
        if reference["action"] == "mobility-breakthrough":
            break

    control = by_action["auto-design-proposal"]["control"]
    dispatch(driver, control)
    screen = continuation(driver, vision, directory / "mobility-response.png")
    variant = "no" if screen == "proposals" else 2
    step("acknowledge-mobility", control, screen, 6, variant, already_sent=True)
    if screen == "proposals":
        for action in ("focus-show-proposals", "focus-decline-proposals", "post-mobility-goals"):
            replay(action)

    replay("choose-flexibility")
    roster = replay("mobility-workshop")
    step("close-mobility-workshop", [725, 524], "map", 6)
    for action in ("mobility-city", "mobility-production", "cancel-mobility-production", "close-mobility-city"):
        point = replay(action)
        if point["prototypes"] != roster["prototypes"]:
            raise ProtocolError(f"Viewing city production changed the current design roster at {action}")
    preferences(replay("final-auto-settings"), False)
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
        raise ProtocolError("Expected the declared original Auto-prune disabled fixture")
    case, = request["cases"]
    reference, paired = paired_sources(case["input"])
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-auto-prune-off-", dir=args.artifacts))
    print(f"Private original Workshop Auto-prune disabled captures: {directory}", file=sys.stderr, flush=True)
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
            raise ProtocolError("Original Auto-prune counterfactual changed the source fixture")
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
        print(f"Original Workshop Auto-prune disabled capture failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
