#!/usr/bin/env python3
"""Observe original production of a Laser Squad authored by the Workshop."""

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
from state_trace import ai_opening_original as opening
from state_trace import ai_production_original as fixture_tools
from ui import workshop_creation_original as creation
from ui import workshop_production_contract as contract
from ui.vision import VisionError, consensus


MAP_MODE = 0x00939288
MAP_SELECTION = 0x0093928C


def fingerprint():
    digest = hashlib.sha256(creation.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__), Path(opening.__file__), Path(fixture_tools.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def gaian_base(world):
    cities = [base for base in world["bases"] if base["owner"] == 1]
    if len(cities) != 1:
        raise ProtocolError("Original production fixture requires one human base")
    return cities[0]


def live_state(driver):
    stock = creation.stock
    world = stock.startup.native(driver)
    fixture_tools.read_home_bases(driver, world["units"])
    m = stock.startup.NativeMemory(driver)
    try:
        designs = stock.read_prototypes(m, 1)
        return {
            "world": world,
            "human_base": gaian_base(world),
            "workshop_open": bool(m.image_word(stock.DESIGN_WINDOW + stock.WINDOW_STATE) & 1),
            "map_selection": {
                "mode": m.image_word(MAP_MODE, signed=True),
                "unit_runtime_id": m.image_word(MAP_SELECTION, signed=True),
            },
            "modal_state": m.image_word(stock.MODAL_STATE, signed=True),
            "design": next((row for row in designs if row["slot"] == contract.DESIGN_SLOT), None),
        }
    finally:
        m.close()


def read_text(image, box, color, ocr):
    stock = creation.stock
    return stock.read_label(stock.label_mask(image, box, color, ocr), ocr)


def read_render(image, phase, state, vision):
    ocr = vision.vision
    modal = state["modal_state"]
    workshop_open = state["workshop_open"]
    if phase in ("open-workshop", "apply-laser"):
        if not workshop_open or modal != 1:
            raise VisionError("Original Workshop is not open")
        return {"screen": "workshop", **creation.stock.read_render(image, 1, ocr)}
    if workshop_open:
        raise VisionError("Original Workshop has not closed")
    if phase in ("open-base", "confirm-production"):
        if modal != 0:
            raise VisionError("A modal overlay obscures the original base panel")
        record = {
            "screen": "base",
            "base_name": read_text(image, (396, 585, 633, 616), (16, 228, 0), ocr),
            "production": read_text(image, (10, 637, 135, 654), (53, 61, 115), ocr),
        }
        if phase == "confirm-production":
            record["turn_estimate_label"] = read_text(image, (28, 724, 113, 744), (68, 100, 160), ocr)
        return record
    if phase in ("open-production-picker", "highlight-laser"):
        if modal != 1:
            raise VisionError("Original production picker is not modal")
        selected = [
            column for column in range(5) if image.getpixel((180 + 135 * column, 70)) == (255, 255, 255)
        ]
        expected = 2 if phase == "open-production-picker" else 0
        if selected != [expected]:
            raise VisionError("Original production picker highlight was not observed")
        return {
            "screen": "production-picker",
            "laser_label": read_text(image, (191, 71, 287, 88), (173, 196, 192), ocr),
            "selected_top_row_column": selected[0],
            "confirm_button": read_text(image, (540, 506, 583, 524), (0, 0, 0), ocr),
        }
    if phase == "advance-turn-2104":
        if modal != 1:
            raise VisionError("Original prototype milestone is not visible")
        mask = creation.stock.label_mask(image, (253, 128, 738, 143), (16, 228, 0), ocr)
        if mask is None:
            raise VisionError("Original prototype milestone has no caption glyphs")
        caption = consensus([
            ocr.text(mask.resize((mask.width * scale, mask.height * scale),
                                 ocr.Image.Resampling.LANCZOS)).partition(":")[2].strip()
            for scale in (2, 3, 4)
        ])
        if not caption.endswith("FIRST VEHICLE PROTOTYPE ON PLANET!"):
            raise VisionError("Original prototype milestone caption was not observed")
        return {"screen": "prototype-milestone", "caption": caption,
                "button": read_text(image, (888, 751, 958, 767), (0, 0, 0), ocr)}
    if phase == "leave-milestone":
        if modal != 1:
            raise VisionError("Original milestone gallery is not visible")
        button = read_text(image, (888, 751, 958, 767), (0, 0, 0), ocr)
        if button != "CLOSE":
            raise VisionError("Original milestone gallery Close control was not observed")
        return {"screen": "milestone-gallery", "button": button}
    if modal != 0:
        raise VisionError("The original map is still modal")
    vision.require_text(image, (16, 526, 105, 551), "MENU")
    if phase == "close-gallery":
        return {
            "screen": "map",
            "selected_unit": read_text(image, (31, 638, 112, 655), (116, 156, 56), ocr),
            "message": read_text(image, (291, 586, 499, 603), (60, 148, 124), ocr),
        }
    return {"screen": "map"}


def observe(driver, path, phase, vision, turn):
    deadline = time.monotonic() + 45
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = live_state(driver)
        if state["world"]["turn"] != turn:
            raise ProtocolError(f"Original left MY{2100 + turn} at {phase}")
        with vision.Image.open(path) as image:
            if image.size != (1024, 768):
                raise ProtocolError("The Workshop observer requires a 1024x768 viewport")
            try:
                state["render"] = read_render(image.convert("RGB"), phase, state, vision)
            except (VisionError, ValueError) as error:
                last_error = error
                previous = None
                time.sleep(.25)
                continue
        if state == previous:
            return state
        previous = state
        time.sleep(.35)
    raise ProtocolError(f"Original production checkpoint did not settle at {path}: {last_error}")


def capture(driver, observer, vision, directory):
    stock = creation.stock
    stock.startup.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    initial = observe(driver, directory / "initial-map.png", "initial", vision, 1)
    human, = [row for row in initial["world"]["players"] if row["is_human"]]
    if (human["id"], human["owned_tech_ids"]) != (1, [3]):
        raise ProtocolError("Original production fixture did not start with Applied Physics only")
    trace = [dict(initial, action="initial")]
    for action, control, turn in contract.ACTIONS:
        path = directory / f"{action}.png"
        if action == "hold-human-units":
            stock.startup.timing.hold_units(driver)
            opening.wait_turn_complete(driver, vision, path)
        elif action.startswith("advance-turn-"):
            opening.next_turn(driver, vision, directory, action, turn)
        elif isinstance(control, str):
            stock.startup.base.raw_key(driver, control)
        else:
            driver.click(*control)
        state = observe(driver, path, action, vision, turn)
        trace.append(dict(state, action=action))
        (directory / "trace-progress.json").write_text(json.dumps({"trace": trace}, indent=2) + "\n")
    output = {"trace": trace}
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
    root = Path(tempfile.mkdtemp(prefix="production-", dir=args.artifacts))
    print(f"Original Workshop production artifacts: {root}", file=sys.stderr, flush=True)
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
            raise ProtocolError("Original Workshop production recorder changed during recording")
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
        print(f"Original Workshop production trace failed: {error}", file=sys.stderr)
        raise SystemExit(1)
