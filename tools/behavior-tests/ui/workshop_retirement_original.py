#!/usr/bin/env python3
"""Observe canceling and confirming prototype retirement in the original Workshop."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from protocol import ProtocolError, load_request, write_response
from ui import workshop_creation_original as creation
from ui import workshop_retirement_contract as contract
from ui import starvation_dialog_original as dialog
from ui.vision import VisionError


def fingerprint():
    digest = hashlib.sha256(creation.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__), Path(dialog.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def read_dialog(image, reader):
    active = (120, 164, 212)
    inactive = (103, 91, 181)
    colors = [image.getpixel((800, y)) for y in (437, 453)]
    if colors.count(active) != 1 or colors.count(inactive) != 1:
        raise VisionError("Original retirement dialog choice colors were not observed")
    caption = reader.text(image, (370, 270, 655, 286))
    if caption != "CHIEF ENGINEER":
        raise VisionError("Original retirement dialog caption was not observed")
    body = reader.text(image, (385, 297, 742, 317)).replace("”", '"').replace("“", '"')
    choices = [
        reader.text(image, box, black=True).replace("”", '"').replace("“", '"')
        for box in ((184, 429, 419, 448), (184, 451, 419, 467))
    ]
    return {
        "caption": caption,
        "body": body,
        "choices": choices,
        "selected": colors.index(active),
        "button": reader.text(image, (494, 482, 529, 498), black=True),
    }


def observe_retirement(driver, path, vision, expected_selection):
    deadline = time.monotonic() + 30
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = creation.stock.live_state(driver)
        if not state["workshop_open"] or state["modal_state"] != contract.CONFIRMATION_MODAL:
            previous = None
            time.sleep(.25)
            continue
        with vision.Image.open(path) as image:
            if image.size != (1024, 768):
                raise ProtocolError("The Workshop observer requires a 1024x768 viewport")
            try:
                state["render"] = read_dialog(image.convert("RGB"), dialog.NoticeVision(vision.vision))
                if state["render"]["selected"] != expected_selection:
                    raise VisionError("The retirement highlight has not moved to the requested row")
            except VisionError as error:
                last_error = error
                previous = None
                time.sleep(.25)
                continue
        if state == previous:
            return state
        previous = state
        time.sleep(.35)
    raise ProtocolError(f"Original retirement dialog did not settle at {path}: {last_error}")


def track(action, state, initial_prototypes):
    point = creation.checkpoint(action, state, initial_prototypes)
    point["tracked_design"] = next(
        (row for row in state["prototypes"] if row["slot"] == contract.DESIGN_SLOT), None
    )
    return point


def capture(driver, observer, vision, directory):
    stock = creation.stock
    stock.startup.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    initial = stock.observe(driver, directory / "initial-map.png", 0, vision)
    world = initial["world"]
    human, = [player for player in world["players"] if player["is_human"]]
    if (human["id"], human["owned_tech_ids"]) != (1, [3]):
        raise ProtocolError("The original retirement fixture did not start with Applied Physics only")
    initial_prototypes = initial["prototypes"]
    trace = [track("initial", initial, initial_prototypes)]
    for index, (name, control, modal, selection) in enumerate(contract.ACTIONS, 1):
        if isinstance(control, str):
            stock.startup.base.raw_key(driver, control)
        else:
            driver.click(*control)
        path = directory / f"checkpoint-{index}.png"
        if selection is None:
            state = stock.observe(driver, path, modal, vision)
        else:
            state = observe_retirement(driver, path, vision, selection)
        if state["world"] != world:
            raise ProtocolError(f"All-faction world changed during Workshop retirement action {name}")
        trace.append(track(name, state, initial_prototypes))
        (directory / "trace-progress.json").write_text(json.dumps({"trace": trace}, indent=2) + "\n")
    output = {"world": world, "initial_prototypes": initial_prototypes, "trace": trace}
    contract.validate_output(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        contract.validate_case(case)
    initial_fingerprint = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="retirement-", dir=args.artifacts))
    print(f"Original Workshop retirement artifacts: {root}", file=sys.stderr, flush=True)
    stock = creation.stock
    observer = stock.startup.base.FactionVision()
    vision = stock.startup.transport.base.ContextVision()
    driver = None
    try:
        driver = stock.startup.transport.base.ContextDriver(args.assets, args.wine, root)
        source = creation.apply_source_fixture(driver)
        game_maps = driver.work / "game/maps"
        for candidate in game_maps.glob("*"):
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        terrain = stock.startup.base.arid_map()
        (game_maps / "PLANET.MP").write_bytes(terrain)
        rows = []
        for case in cases:
            directory = root / case["id"]
            directory.mkdir()
            output = capture(driver, observer, vision, directory)
            rows.append({"id": case["id"], "status": "ok", "output": output})
        if fingerprint() != initial_fingerprint:
            raise ProtocolError("Original Workshop retirement recorder changed during recording")
        write_response(dict(
            driver.metadata,
            contract=contract.ALGORITHM,
            adapter_sha256=initial_fingerprint,
            map_sha256=hashlib.sha256(terrain).hexdigest(),
            fixture=contract.FIXTURE,
            gaian_source=source,
            ocr_version=vision.vision.version,
            ocr_model_sha256=vision.vision.model_sha256,
        ), rows)
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop retirement trace failed: {error}", file=sys.stderr)
        raise SystemExit(1)
