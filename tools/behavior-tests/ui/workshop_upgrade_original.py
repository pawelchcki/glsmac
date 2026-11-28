#!/usr/bin/env python3
"""Observe upgrade of a unit built from an original Workshop design."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from protocol import ProtocolError, load_request, write_response
from ui import social_engineering_original as social
from ui import starvation_dialog_original as dialog
from ui import workshop_production_original as production
from ui import workshop_upgrade_contract as contract
from ui.vision import VisionError


def fingerprint():
    digest = hashlib.sha256(production.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__), Path(social.__file__), Path(dialog.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def prepare_source(driver):
    source = production.creation.apply_source_fixture(driver)
    matches = [row for row in (driver.work / "game").iterdir() if row.name.lower() == "gaians.txt"]
    if len(matches) != 1:
        raise ProtocolError("Missing or ambiguous original Gaian source")
    path, = matches
    raw = path.read_bytes()
    marker = b"TECH, Physic, SOCIAL,"
    if raw.count(marker) != 1:
        raise ProtocolError("Missing original Gaian starting technology bonus")
    target = contract.FIXTURE["additional_starting_technology"].encode("ascii")
    energy = str(contract.FIXTURE["energy_bonus"]).encode("ascii")
    changed = raw.replace(marker, b"TECH, Physic, TECH, " + target + b", ENERGY, " + energy + b", SOCIAL,")
    path.write_bytes(changed)
    return dict(source, upgrade_fixture_sha256=hashlib.sha256(changed).hexdigest())


def add_upgrade_state(driver, state):
    stock = production.creation.stock
    state.pop("design")
    memory = stock.startup.NativeMemory(driver)
    try:
        state["energy"] = {
            str(owner): memory.image_word(social.FACTION_ENERGY + owner * social.FACTION_STRIDE, signed=True)
            for owner in range(1, 8)
        }
        state["draft"] = stock.read_draft(memory, 1) if state["workshop_open"] else None
        state["designs"] = [
            record for record in stock.read_prototypes(memory, 1) if record["slot"] in contract.DESIGN_SLOTS
        ]
    finally:
        memory.close()
    return state


def read_quote(image, modal, ocr, selection):
    if modal != 2:
        raise VisionError("Original upgrade quote is not modal")
    active = (120, 164, 212)
    inactive = (103, 91, 181)
    paints = [image.getpixel((800, y)) for y in (437, 453)]
    if paints.count(active) != 1 or paints.count(inactive) != 1 or paints.index(active) != selection:
        raise VisionError("Original upgrade quote highlight was not observed")
    reader = dialog.NoticeVision(ocr)
    caption = reader.text(image, (355, 269, 670, 286))
    lines = [
        reader.text(image, (385, top, 845, bottom))
        for top, bottom in ((297, 317), (317, 338), (337, 358))
    ]
    cost = re.search(r"\bCOST OF ([0-9]+) ENERGY CREDITS", lines[1])
    available = re.search(r"\b([0-9]+) AVAILABLE", lines[2])
    if caption != "OPERATIONS DIRECTOR" or not cost or not available:
        raise VisionError("Original upgrade quote could not be read")
    return {
        "screen": "upgrade-quote",
        "caption": caption,
        "lines": lines,
        "cost_energy": int(cost[1]),
        "available_energy": int(available[1]),
        "selected": paints.index(active),
    }


def read_render(image, name, state, vision):
    ocr = vision.vision
    modal = state["modal_state"]
    if name in contract.UPGRADE_QUOTE_SELECTIONS:
        if not state["workshop_open"]:
            raise VisionError("Original Workshop context is absent behind the upgrade quote")
        quote = read_quote(image, modal, ocr, contract.UPGRADE_QUOTE_SELECTIONS[name])
        if quote["available_energy"] != state["energy"]["1"]:
            raise VisionError("Original upgrade quote does not match native available energy")
        return quote
    if name == "open-weapon-picker":
        if modal != 2 or not state["workshop_open"]:
            raise VisionError("Original Workshop weapon picker is not open")
        return {"screen": "weapon-picker", **production.creation.stock.read_render(image, 2, ocr)}
    if name in ("open-production-picker", "highlight-source-production"):
        if modal != 1 or state["workshop_open"]:
            raise VisionError("Original base production picker is not open")
        selected = [
            column for column in range(5) if image.getpixel((180 + 135 * column, 70)) == (255, 255, 255)
        ]
        expected = 4 if name == "open-production-picker" else 0
        if selected != [expected]:
            raise VisionError("Original upgrade fixture picker highlight was not observed")
        return {
            "screen": "production-picker",
            "source_label": production.read_text(image, (191, 71, 295, 88), (218, 134, 119), ocr),
            "selected_top_row_column": selected[0],
        }
    if name in ("open-base", "confirm-production"):
        return production.read_render(image, name, state, vision)
    if name in ("open-workshop", "select-laser", "apply-source-design", "reopen-workshop",
                "select-built-design", "cancel-default", "confirm-upgrade"):
        return production.read_render(image, "apply-laser", state, vision)
    record = production.read_render(image, "close-base", state, vision)
    if name in ("advance-turn-2104", "return-to-map"):
        record["selected_unit"] = production.read_text(image, (22, 638, 120, 655), (116, 156, 56), ocr)
    return record


def observe(driver, path, name, vision, turn):
    deadline = time.monotonic() + 45
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = add_upgrade_state(driver, production.live_state(driver))
        if state["world"]["turn"] != turn:
            raise ProtocolError(f"Original left MY{2100 + turn} at {name}")
        with vision.Image.open(path) as image:
            if image.size != (1024, 768):
                raise ProtocolError("The Workshop observer requires a 1024x768 viewport")
            try:
                state["render"] = read_render(image.convert("RGB"), name, state, vision)
            except (VisionError, ValueError) as error:
                last_error = error
                previous = None
                time.sleep(.25)
                continue
        if state == previous:
            return state
        previous = state
        time.sleep(.35)
    raise ProtocolError(f"Original Workshop upgrade checkpoint failed at {path}: {last_error}")


def execute_control(driver, vision, directory, name, control, turn):
    startup = production.creation.stock.startup
    if name == "hold-human-units":
        startup.timing.hold_units(driver)
        production.opening.wait_turn_complete(driver, vision, directory / f"{name}-ready.png")
    elif name.startswith("advance-turn-"):
        production.opening.next_turn(driver, vision, directory, name, turn)
    elif isinstance(control, str):
        startup.base.raw_key(driver, control)
    else:
        driver.click(*control)


def capture(driver, observer, vision, directory):
    startup = production.creation.stock.startup
    startup.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    initial = add_upgrade_state(driver, production.observe(driver, directory / "initial-map.png", "initial", vision, 1))
    human, = [row for row in initial["world"]["players"] if row["is_human"]]
    if (human["id"], human["owned_tech_ids"], initial["energy"]["1"]) != (1, [1, 3], 111):
        raise ProtocolError("Original upgrade fixture did not initialize Applied Physics, Industrial Base and energy bonus")
    trace = [dict(initial, action="initial")]
    for name, control, turn in contract.ACTIONS:
        execute_control(driver, vision, directory, name, control, turn)
        path = directory / f"{name}.png"
        state = observe(driver, path, name, vision, turn)
        trace.append(dict(state, action=name))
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
    root = Path(tempfile.mkdtemp(prefix="upgrade-", dir=args.artifacts))
    print(f"Original Workshop upgrade artifacts: {root}", file=sys.stderr, flush=True)
    stock = production.creation.stock
    observer = stock.startup.base.FactionVision()
    vision = stock.startup.transport.base.ContextVision()
    driver = None
    try:
        driver = stock.startup.transport.base.ContextDriver(args.assets, args.wine, root)
        source = prepare_source(driver)
        maps = driver.work / "game/maps"
        for path in maps.glob("*"):
            if path.is_file() and path.suffix.lower() == ".mp":
                path.unlink()
        terrain = stock.startup.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        rows = []
        for case in cases:
            directory = root / case["id"]
            directory.mkdir()
            rows.append({"id": case["id"], "status": "ok", "output": capture(driver, observer, vision, directory)})
        if fingerprint() != initial_fingerprint:
            raise ProtocolError("Original Workshop upgrade recorder changed during recording")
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
        print(f"Original Workshop upgrade trace failed: {error}", file=sys.stderr)
        raise SystemExit(1)
