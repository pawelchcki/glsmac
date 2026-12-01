#!/usr/bin/env python3
"""Observe the original Classic load error for a genuine Alien Crossfire save."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import save_load_original as expansion
from ui import classic_conquer_save_resume_original as classic
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/crossfire-to-classic-load.json"
SOURCE = expansion.DIRECTORY / "observations/smacx-gog-2.0-save-load.json"
stock, editor, paint = classic.stock, classic.editor, classic.stock.paint


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint():
    checksum = hashlib.sha256(classic.fingerprint().encode("ascii") + expansion.reference.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, SOURCE, expansion.CASES, Path(expansion.__file__)):
        checksum.update(path.read_bytes())
    return checksum.hexdigest()


def create_original_save(args, origin, spec):
    source_suite = read_json(expansion.CASES)
    expected = validate_observations(read_json(SOURCE), source_suite)[spec["source_case"]]["checkpoints"]
    case, = source_suite["cases"]
    case["input"]["actions"] = case["input"]["actions"][:spec["source_checkpoints"]]
    reference = expansion.reference
    filename = expansion.FILE_NAME
    with ExitStack() as close:
        observer = reference.base.FactionVision()
        close.callback(observer.vision.close)
        vision = reference.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = reference.transport.base.ContextDriver(args.assets, args.wine, origin)
        close.callback(driver.close)
        original = driver.work / "game" / "saves" / filename
        if original.exists():
            raise ProtocolError("expected a private Alien Crossfire copy without a test save")
        observed = expansion.capture(driver, observer, vision, case, origin)["checkpoints"]
        if canonical(observed) != canonical(expected[:spec["source_checkpoints"]]):
            raise ProtocolError("Alien Crossfire save did not match its accepted first-city source checkpoints")
        if not original.is_file() or not original.stat().st_size:
            raise ProtocolError("the original Alien Crossfire Save never created its file")
        stored = origin / filename
        shutil.copyfile(original, stored)
        if original.read_bytes() != stored.read_bytes():
            raise ProtocolError("private copy changed the original Alien Crossfire save")
        source_fingerprint = driver.metadata["executable_sha256"]
    return stored, {
        "case": spec["source_case"],
        "checkpoints": len(observed),
        "executable_sha256": source_fingerprint,
        "observation_sha256": digest(SOURCE),
        "saved_state": observed[-1]["state"],
    }


def error_panel(image, ocr, filename):
    title = editor.label(image, ocr, (459, 299, 565, 318), "LOAD ERROR")
    message = classic.first.label(image, ocr, (420, 344, 596, 370), "ERROR READING FILE")
    _, top, right, bottom = paint.bounds(image, (190, 384, 836, 412), {editor.BLUE})
    suffix = paint.text(image, (right - 88, 384, right + 2, 412), editor.BLUE, ocr, compact=True)
    if suffix.rstrip("\"”’") != filename:
        raise VisionError("waiting for the declared original save filename in the Classic load error")
    return {
        "frame": paint.outer_frame(image, (166, 290, 858, 479)),
        "title_frame": paint.bounds(image, (174, 295, 850, 324), {editor.OUTLINE}),
        "message_frame": paint.bounds(image, (174, 324, 850, 435), {editor.OUTLINE}),
        "title": title,
        "message": message,
        # The centered original's path prefix includes the private temporary directory.
        "path_line": {"basename": filename, "top": top, "bottom": bottom},
        "ok": editor.button(image, ocr, (178, 436, 845, 465), (494, 443, 527, 459), "OK"),
    }


def capture_classic(args, directory, spec, saved):
    with ExitStack() as close:
        ocr = stock.MenuVision()
        close.callback(ocr.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        copied = driver.executable.parent / "saves" / saved.name
        copied.parent.mkdir(exist_ok=True)
        if copied.exists():
            raise ProtocolError("private Classic copy already has the transfer save")
        shutil.copyfile(saved, copied)
        original_bytes = saved.read_bytes()
        driver.start()
        trace = []
        for step in spec["target_steps"]:
            identity, view = step["id"], step["view"]
            classic.first.press(driver, step["actions"])
            frame = directory / f"{identity}.png"
            if view == "title":
                locations = stock.classic.settled(driver, ocr, frame, stock.classic.MAIN_CENTERS, "START GAME", step["focus"])
            else:
                reader = classic.load_selector if view == "load" else error_panel
                locations = stock.landing.settled(driver, ocr, frame, lambda image: reader(image, ocr, saved.name))
            if copied.read_bytes() != original_bytes:
                raise ProtocolError(f"original Classic changed the transferred save at {identity}")
            trace.append({"id": identity, "view": view, "locations": locations})
            (directory / "classic-error-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        metadata = dict(driver.metadata, ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    return trace, metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Alien Crossfire to Classic save case")
    case, = request["cases"]
    spec = case["input"]
    checksum = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="crossfire-to-classic-load-", dir=args.artifacts))
    print(f"Private reverse original save capture: {folder}", file=sys.stderr, flush=True)
    origin, destination = folder / "crossfire", folder / "classic"
    origin.mkdir()
    destination.mkdir()
    save, source = create_original_save(args, origin, spec)
    trace, metadata = capture_classic(args, destination, spec, save)
    if fingerprint() != checksum:
        raise ProtocolError("reverse original save adapter changed during capture")
    lookup = {row["id"]: row for row in trace}
    if lookup["classic-load-selected"]["locations"] != lookup["classic-load-reopened"]["locations"]:
        raise ProtocolError("original Classic did not reopen the same transferred save")
    output = {"size": spec["viewport"], "space": stock.spatial.VIEWPORT_SPACE,
              "source": source, "trace": trace,
              "result": {"filename": save.name, "accepted": False, "error_dialog": "LOAD ERROR",
                         "byte_identical_transfer_and_rejection": True}}
    (folder / "private-transfer-receipt.json").write_text(
        json.dumps({"size": save.stat().st_size, "sha256": digest(save)}, indent=2) + "\n")
    write_response(dict(metadata, adapter_sha256=checksum, contract=case["algorithm"]),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
