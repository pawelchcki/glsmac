#!/usr/bin/env python3
"""Observe the original Social Engineering Politics controls from fresh games."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, write_response
from state_trace import original as startup
from ui import workshop_trace_original as render
from ui.startup_inventory_sources import technology_override
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/social-engineering-politics.json"
ALGORITHM = "ui.social_engineering_politics.v1"
SOCIAL_WINDOW = 0x008A6270
WINDOW_FLAGS = 0x9C
WINDOW_OWNER = 0xCF4
FACTION_ENERGY = 0x0096CC00
FACTION_STRIDE = 0x20CC
POLITICS_LABELS = ((152, 231, 274, 249), (299, 231, 421, 249),
                  (447, 231, 569, 249), (595, 231, 717, 249))
ACTIONS = {
    "open": ("e", True),
    "choose-police-state": ((363, 240), True),
    "reset": ((514, 525), True),
    "cancel": ((678, 525), False),
    "confirm": ((346, 525), False),
}


def fingerprint():
    digest = hashlib.sha256(startup.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, Path(technology_override.__code__.co_filename), Path(render.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prepare_game(driver, profile):
    maps = driver.work / "game/maps"
    for path in maps.glob("*"):
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    map_data = startup.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)

    matches = [path for path in (driver.work / "game").iterdir()
               if path.is_file() and path.name.lower() == "gaians.txt"]
    if len(matches) != 1:
        raise ProtocolError("missing or ambiguous original Gaian source file")
    path, = matches
    original = path.read_bytes()
    edited = technology_override(original, "GAIANS", "Ecology", "DocLoy") if profile == "doctrine-loyalty" else original
    lines = edited.splitlines(keepends=True)
    markers = [index for index, line in enumerate(lines) if line.strip() == b"#GAIANS"]
    if len(markers) != 1 or markers[0] + 2 >= len(lines):
        raise ProtocolError("could not identify original Gaian bonus row")
    index = markers[0] + 2
    body = lines[index].rstrip(b"\r\n")
    if b"ENERGY" in body or b";" in body or body.count(b",") != 11 or body.endswith(b","):
        raise ProtocolError("the starting-energy fixture requires stock Gaian bonus pairs")
    lines[index] = body + b", ENERGY, 100" + lines[index][len(body):]
    changed = b"".join(lines)
    path.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(map_data).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(original).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def read_social(driver):
    memory = startup.NativeMemory(driver)
    try:
        native = {}
        for owner in range(1, 8):
            address = memory.address(FACTION_ENERGY + owner * FACTION_STRIDE)
            values = struct.unpack("<33i", memory.read(address, 132))
            native[str(owner)] = {
                "energy": values[0], "pending_models": list(values[2:6]), "models": list(values[6:10]),
                "upheaval_cost_paid": values[10], "pending_ratings": list(values[11:22]),
                "ratings": list(values[22:33]),
            }
        opened = bool(memory.image_word(SOCIAL_WINDOW + WINDOW_FLAGS) & 1)
        draft = None
        if opened:
            values = struct.unpack("<16i", memory.read(memory.address(SOCIAL_WINDOW + WINDOW_OWNER), 64))
            if values[0] != 1:
                raise ProtocolError("original Social Engineering window has an unexpected owner")
            draft = {"models": list(values[1:5]), "ratings": list(values[5:16])}
        return opened, draft, native
    finally:
        memory.close()


def read_politics(image, ocr):
    if image.size != (1024, 768):
        raise ProtocolError("original Social Engineering requires a 1024x768 viewport")
    # Choice cells use blue button backgrounds. Blank unavailable cells retain
    # a dark background across the central band.
    labels = []
    for box in POLITICS_LABELS:
        pixels = image.crop(box).getdata()
        filled = sum(b > 72 and b > r + 24 for r, g, b in pixels)
        if filled < 100:
            labels.append(None)
        elif filled > 650:
            labels.append(render.read_label(render.label_mask(image, box, (0, 0, 0), ocr), ocr))
        else:
            raise VisionError("original Politics choice cell is not stable")
    if labels[0] != "FRONTIER":
        raise VisionError(f"original Politics row was not visible: {labels}")
    return labels


def checkpoint(driver, vision, path, expected_open):
    previous = None
    last_error = None
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        driver.snapshot(path)
        opened, draft, players = read_social(driver)
        if opened != expected_open:
            previous = None
            time.sleep(.25)
            continue
        labels = None
        if opened:
            with vision.Image.open(path) as image:
                try:
                    labels = read_politics(image.convert("RGB"), vision.vision)
                except VisionError as error:
                    last_error = error
                    previous = None
                    time.sleep(.25)
                    continue
        result = {"screen": "social-engineering" if opened else "map", "draft": draft,
                  "politics_labels": labels, "factions": players, "world": startup.native(driver)}
        if result == previous:
            return result
        previous = result
        time.sleep(.35)
    raise ProtocolError(f"original Social Engineering checkpoint did not settle: {path}: {last_error}")


def capture(case, args, path):
    observer = startup.base.FactionVision()
    vision = startup.transport.base.ContextVision()
    driver = None
    try:
        driver = startup.transport.base.ContextDriver(args.assets, args.wine, path)
        profile = case["input"]["profile"]
        source = prepare_game(driver, profile)
        startup.setup(driver, observer, vision, path, startup.FIXTURE["reference_rng_seed"])
        first = checkpoint(driver, vision, path / "initial.png", False)
        human, = [player for player in first["world"]["players"] if player["is_human"]]
        technology = 43 if profile == "doctrine-loyalty" else 6
        if (human["id"], human["owned_tech_ids"], first["factions"]["1"]["energy"]) != (1, [technology], 111):
            raise ProtocolError("original Social Engineering initial technology or funding did not match the fixture")
        points = [dict(first, action="initial")]
        for index, action in enumerate(case["input"]["actions"], 1):
            control, opened = ACTIONS[action]
            if isinstance(control, str):
                startup.base.raw_key(driver, control)
            else:
                driver.click(*control)
            current = checkpoint(driver, vision, path / f"{index}-{action}.png", opened)
            points.append(dict(current, action=action))
            (path / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        return driver.metadata, source, (vision.vision.version, vision.vision.model_sha256), {"checkpoints": points}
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
    declared = json.loads(CASES.read_text())["cases"]
    if any(case not in declared for case in cases):
        raise ProtocolError("undeclared original Social Engineering input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="social-", dir=args.artifacts))
    results, sources = [], {}
    runtime = None
    for case in cases:
        path = root / case["id"]
        path.mkdir()
        metadata, source, ocr, output = capture(case, args, path)
        current = dict(metadata, ocr_version=ocr[0], ocr_model_sha256=ocr[1])
        if runtime is not None and current != runtime:
            raise ProtocolError("original Social Engineering runtime changed between cases")
        runtime = current
        sources[case["input"]["profile"]] = source
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("original Social Engineering recorder changed during capture")
    write_response(dict(runtime, contract=ALGORITHM, adapter_sha256=initial, sources=sources), results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"original Social Engineering capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
