#!/usr/bin/env python3
"""Record original Scoring Datalinks over the Economic Victory score report."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import datalinks_category_sweep_original as sweep
from ui import energy_market_ending_original as ending
from ui import spatial
from ui.vision import VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/score-datalinks.json"
DOCUMENT = UI / "score-datalinks.md"
PRIOR = UI / "observations/smacx-gog-2.0-energy-market-ending.json"
ALGORITHM = "ui.score_datalinks.v1"


def fingerprint():
    digest = sha256(ending.fingerprint().encode() + sweep.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prior_score():
    record = read_json(PRIOR)
    if record["repeat"] != 2 or record["reference"]["adapter_sha256"] != ending.fingerprint():
        raise ProtocolError("Expected repeat-verified original Economic Victory score evidence")
    outputs = validate_observations(record, read_json(ending.CASES))
    score, = [point for point in outputs["original-economic-ending-leave"]["trace"] if point["id"] == "score"]
    return score


def wait_for_epilogue_close(driver, vision, folder):
    time.sleep(2.5)
    driver.click(511, 590)
    previous_absent = False
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        image = ending.credits.snapshot(driver, vision, folder / "credits-entry.png")
        try:
            ending.victory.read_paint(image, vision.vision, "epilogue-page", 2121)
            previous_absent = False
        except VisionError:
            if previous_absent:
                time.sleep(.5)
                driver.click(511, 590)
                return
            previous_absent = True
        time.sleep(.5)
    raise ProtocolError("Original Epilogue remains visible after its background click")


def registry(driver, display, modal):
    tree = sweep.trees.read_registries(driver)
    if tree["modal_state"] != modal:
        raise VisionError(f"Original Datalinks modal count has not reached {modal}")
    # The shared geometry check takes a visible flag. Keep the measured count.
    sweep.trees.compare_geometry(dict(tree, modal_state=int(display is not None)), display)
    return tree


def article(driver, vision, folder, name, expected):
    previous, error = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        try:
            image = ending.credits.snapshot(driver, vision, folder / f"{name}.png")
            paint = sweep.locations(image, vision.vision, False)
            if (paint["library"]["title"], paint["article"]["title"]) != ("ADVANCED CONCEPTS", "SCORING"):
                raise VisionError("Original Score Datalinks has not opened the Scoring article")
            if len(paint["article"]["text_lines"]) != 11 or len(paint["library"]["selected_rows"]) != 1:
                raise VisionError("Original Scoring article or selected list row is incomplete")
            tree = registry(driver, paint, 2)
            live = ending.victory.market.diplomacy.native_diplomacy(driver)
            world = original.native(driver)
            if live != dict(expected["diplomacy"], modal=2) or world != expected["world"]:
                raise ProtocolError("Original Scoring changes an unrelated faction or actor")
            markets = ending.victory.market.market_slots(driver)
            if markets != expected["markets"]:
                raise ProtocolError("Original Scoring changes the market stake or deadline")
            state = {"world": world, "diplomacy": live, "markets": markets, "list": sweep.list_state(driver)}
            point = {"id": name, "paint": paint, "native": state, "registry": tree}
            if point == previous:
                return point
            previous = point
        except VisionError as failure:
            previous, error = None, failure
        time.sleep(.25)
    raise ProtocolError(f"Original score article {name} did not settle: {error}")


def capture(case, args, folder, score_reference, ending_reference):
    points = []
    observe_victory = ending.victory.observe

    def observe(driver, vision, frame, phase, year):
        point = observe_victory(driver, vision, frame, phase, year)
        if phase != "epilogue-page":
            return point
        if {"id": "epilogue-page", **point} != ending_reference["trace"][-1]:
            raise ProtocolError("Original score case starts from a different Epilogue")
        wait_for_epilogue_close(driver, vision, folder)

        def score(name):
            report = ending.settled(driver, vision, folder, name, 21, 1, ending.score)
            if {key: value for key, value in report.items() if key != "id"} != {
                    key: value for key, value in score_reference.items() if key != "id"}:
                raise ProtocolError(f"Original score differs from the recorded Economic Victory at {name}")
            report["registry"] = registry(driver, None, 1)
            points.append(report)
            return report["paint"]

        def click(control):
            ending.victory.market.click(driver, control["bounds"])

        previous_score = score("score")
        for route in ("back", "exit"):
            click(previous_score["datalinks"])
            detail = article(driver, vision, folder, f"scoring-before-{route}", score_reference["native"])
            points.append(detail)
            click(detail["paint"]["footer"][route])
            previous_score = score(f"score-after-{route}")
        (folder / "score-progress.json").write_text(json.dumps(points, indent=2) + "\n")
        return point

    original_case, = read_json(ending.victory.CASES)["cases"]
    with patch.object(ending.victory, "observe", observe):
        metadata, prefix = ending.victory.capture(original_case, args, folder, ending.victory.prior_approval())
    if prefix != ending_reference or [point["id"] for point in points] != case["input"]["checkpoints"]:
        raise ProtocolError("Original score case changed its repeated prefix or declared actions")
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": points}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Scoring Datalinks case")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    case, = request["cases"]
    folder = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
    metadata, output = capture(case, args, folder, prior_score(), ending.prior_ending())
    if fingerprint() != initial:
        raise ProtocolError("Original score Datalinks recorder changed during capture")
    write_response(dict(metadata, contract=ALGORITHM, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
