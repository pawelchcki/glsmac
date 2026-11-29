#!/usr/bin/env python3
"""Observe the original Alien Crossfire opening movie lookup boundary."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import re
from pathlib import Path
import subprocess
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import spatial, title_credits_original as title
from ui.drivers import OriginalDriver
from ui.vision import MenuVision


UI = Path(__file__).resolve().parent
CASES = UI / "cases/opening-movie-request.json"
DOCUMENT = UI / "opening-movie-request.md"
ALGORITHM = "ui.opening_movie_request.v1"
LOOKUP = re.compile(r'^(?:[\d.]+:)?([a-f\d]+):trace:file:FindFirstFileExW L"([^"\n]+)"', re.I)
FOUND = re.compile(r'^(?:[\d.]+:)?([a-f\d]+):trace:file:FindNextFileW returning L"openingx\.wve"', re.I)
FAULT = re.compile(r'^wine: Unhandled page fault on (\w+) access .*\(thread ([a-f\d]+)\)', re.I)
MOVIE = "movies/openingx.wve"


def fingerprint():
    digest = sha256(title.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def startup_events(lines):
    requesting = set()
    found = set()
    events = []
    for line in lines:
        if lookup := LOOKUP.match(line):
            thread, path = lookup.groups()
            normalized = re.sub(r"\\+", "/", path).lower()
            if normalized.endswith("/game/" + MOVIE) and thread not in requesting:
                events.append({"id": "opening-file-lookup", "path": MOVIE, "api": "FindFirstFileExW"})
                requesting.add(thread)
        elif match := FOUND.match(line):
            thread = match[1]
            if thread in requesting and thread not in found:
                events.append({"id": "opening-file-found", "path": MOVIE, "api": "FindNextFileW"})
                found.add(thread)
        elif (fault := FAULT.match(line)) and fault[2] in found:
            events.append({"id": "opening-runtime-fault", "origin": "wine", "kind": "unhandled-page-fault",
                           "access": fault[1].lower()})
            break
    return events


def start(driver, disabled):
    game = driver.work / "game"
    (game / "Alpha Centauri.Ini").write_text(
        "[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\n"
        f"DisableOpeningMovie={int(disabled)}\nVideo Mode=1024\n"
        "[PREFERENCES]\nForceOldVoxelAlgorithm=1\n")
    driver.env["WINEDEBUG"] = "+timestamp,+file,+seh"
    driver.process = subprocess.Popen([str(driver.wine), str(game / "terranx.exe")], cwd=game,
                                      env=driver.env, stdout=driver.log, stderr=driver.log)


def await_failure(log):
    deadline = time.monotonic() + 55
    while time.monotonic() < deadline:
        with log.open(errors="replace") as stream:
            events = startup_events(stream)
        if len(events) == 3:
            return events
        time.sleep(1)
    raise ProtocolError("Original startup lookup and associated Wine fault did not settle")


def capture(case, args, directory):
    with ExitStack() as close:
        vision = MenuVision()
        close.callback(vision.close)
        driver = OriginalDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        disabled = case["input"]["opening_movie_disabled"]
        log = directory / "original-driver.log"
        start(driver, disabled)
        if disabled:
            main, _ = title.title(driver, vision, directory / "title.png", "START GAME")
            with log.open(errors="replace") as stream:
                if startup_events(stream):
                    raise ProtocolError("The disabled original opening unexpectedly looked up the opening movie")
            trace = [{"id": "title-menu-without-lookup", **main, "opening_file_lookup_count": 0}]
        else:
            trace = await_failure(log)
        movie_sha256 = sha256((driver.work / "game" / MOVIE).read_bytes()).hexdigest()
        metadata = dict(driver.metadata, opening_movie_sha256=movie_sha256,
                        ocr_version=vision.version, ocr_model_sha256=vision.model_sha256)
    if [point["id"] for point in trace] != case["input"]["checkpoints"]:
        raise ProtocolError("Undeclared original opening movie checkpoint plan")
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original opening movie cases")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results, reference = [], None
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(case, args, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original opening movie runtime changed across cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("Original opening movie recorder changed during capture")
    write_response(dict(reference, contract=ALGORITHM, adapter_sha256=initial), results)


if __name__ == "__main__":
    main()
