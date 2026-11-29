#!/usr/bin/env python3
"""Record original title-menu View Credits motion and dismissal routes."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import credits_motion_original as credits
from ui import multiplayer_locations_original as locations
from ui import spatial
from ui.drivers import OriginalDriver
from ui.probe import adapter_fingerprint, observe
from ui.vision import MenuVision


UI = Path(__file__).resolve().parent
CASES = UI / "cases/title-credits.json"
DOCUMENT = UI / "title-credits.md"
ALGORITHM = "ui.title_credits.v1"
ENTRIES = ["START GAME", "QUICK START", "SCENARIO", "LOAD GAME", "MULTIPLAYER", "VIEW CREDITS", "EXIT GAME"]


def fingerprint():
    digest = sha256(adapter_fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, Path(credits.__file__), Path(locations.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def title(driver, vision, path, selected):
    view, controls = observe(driver, vision, path, 55, startup=True)
    if view["entries"] != ENTRIES or view["selected"] != [selected]:
        raise ProtocolError("Original title menu returned with a different focus")
    paint = locations.locate(vision, path, view)
    return {"surface": view, "locations": paint}, controls


def capture(case, args, directory):
    with ExitStack() as close:
        vision = MenuVision()
        close.callback(vision.close)
        driver = OriginalDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        driver.reset()
        opening, controls = title(driver, vision, directory / "title.png", "START GAME")
        option, = [row for row in controls if row["text"] == "VIEW CREDITS"]
        driver.click(option["x"], option["y"])
        motion = credits.observe(driver, vision, directory, case["input"]["heading_bands"])
        if case["input"]["dismiss"] == "escape":
            driver.key("Escape")
        else:
            driver.click(511, 590)
        returned, _ = title(driver, vision, directory / "returned.png", "VIEW CREDITS")
        metadata = dict(driver.metadata, ocr_version=vision.version, ocr_model_sha256=vision.model_sha256)
    trace = [
        {"id": "title", **opening},
        {"id": "credits-motion", "paint": motion},
        {"id": "return-to-title", **returned},
    ]
    if [point["id"] for point in trace] != case["input"]["checkpoints"]:
        raise ProtocolError("Undeclared original title credits checkpoint plan")
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original title credits cases")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results, reference = [], None
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(case, args, directory)
        if reference is not None and metadata != reference:
            raise ProtocolError("Original title credits runtime changed across cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("Original title credits recorder changed during capture")
    write_response(dict(reference, contract=ALGORITHM, adapter_sha256=initial), results)


if __name__ == "__main__":
    main()
