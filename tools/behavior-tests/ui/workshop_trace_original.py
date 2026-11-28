#!/usr/bin/env python3
"""Record the actual original Design Workshop with live controls and read-only observations."""

import argparse
import ctypes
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
from ui.vision import VisionError, consensus
from ui import workshop_trace_contract as contract


# GOG Alien Crossfire 2.0 layout, verified against the pinned executable. The
# Workshop visibility flag is the same bit read by the original Win_is_visible.
DESIGN_WINDOW = 0x71F2B0
WINDOW_STATE = 0x9C
DRAFT_FIELDS = 0x141F4
PROTOTYPE_TABLE = 0x9AB868
PROTOTYPE_SIZE = 52
PROTOTYPE_SLOTS = 512
MODAL_STATE = 0x9B7AE4
WORKSHOP_TEXT = (120, 164, 212)
PICKER_LABEL = (176, 212, 235)
ACTIVE_FLAG = 1
PROTOTYPED_FLAG = 4


def fingerprint():
    digest = hashlib.sha256(startup.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def read_name(raw):
    if b"\0" not in raw:
        raise ProtocolError("Original prototype name has no terminator")
    try:
        name = raw.split(b"\0", 1)[0].decode("cp1252")
    except UnicodeDecodeError as error:
        raise ProtocolError("Original prototype name is not CP1252") from error
    if any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise ProtocolError("Original prototype name contains nontext bytes")
    return name


def read_prototypes(memory, faction):
    records = []
    for slot in range(PROTOTYPE_SLOTS):
        raw = memory.read(memory.address(PROTOTYPE_TABLE + PROTOTYPE_SIZE * slot), PROTOTYPE_SIZE)
        flags = struct.unpack_from("<H", raw, 48)[0]
        if not flags & ACTIVE_FLAG:
            continue
        chassis, weapon, armor, reactor, _, stored_cost = raw[36:42]
        records.append({
            "slot": slot,
            "name": read_name(raw[:32]),
            "chassis_id": chassis,
            "weapon_id": weapon,
            "armor_id": armor,
            "reactor_id": reactor,
            "ability_flags": struct.unpack_from("<I", raw, 32)[0],
            "stored_cost": stored_cost,
            "obsolete_for_player": bool(raw[44] & 1 << faction),
            "prototyped": bool(flags & PROTOTYPED_FLAG),
        })
    return records


def read_draft(memory, faction):
    raw = memory.read(memory.address(DESIGN_WINDOW + DRAFT_FIELDS), 76)
    owner, slot, chassis, weapon, armor, abilities, reactor = struct.unpack_from("<iiiiiIi", raw)
    if owner != faction:
        raise ProtocolError("The active Workshop draft has an unexpected owner")
    return {
        "slot": slot,
        "chassis_id": chassis,
        "weapon_id": weapon,
        "armor_id": armor,
        "reactor_id": reactor,
        "ability_flags": abilities,
        "custom_name": read_name(raw[44:76]),
    }


def live_state(driver):
    world = startup.native(driver)
    humans = [player["id"] for player in world["players"] if player["is_human"]]
    if humans != [1] or world["turn"] != 1:
        raise ProtocolError("The Workshop requires the declared MY2101 Gaian world")
    memory = startup.NativeMemory(driver)
    try:
        open_ = bool(memory.image_word(DESIGN_WINDOW + WINDOW_STATE) & 1)
        return {
            "world": world,
            "workshop_open": open_,
            "modal_state": memory.image_word(MODAL_STATE, signed=True),
            "draft": read_draft(memory, humans[0]) if open_ else None,
            "prototypes": read_prototypes(memory, humans[0]),
        }
    finally:
        memory.close()


def label_mask(image, box, color, ocr):
    crop = image.crop(box)
    mask = ocr.Image.new("L", crop.size, 255)
    mask.putdata([0 if pixel == color else 255 for pixel in crop.getdata()])
    bounds = mask.point(lambda shade: 255 - shade).getbbox()
    return None if bounds is None else ocr.ImageOps.expand(mask.crop(bounds), 8, 255)


def read_label(mask, ocr):
    if mask is None:
        raise VisionError("Original Workshop label has no visible glyphs")
    return consensus([
        ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.NEAREST))
        for scale in (3, 4, 5)
    ])


def read_quote(image, ocr):
    set_variable = ocr.tess.TessBaseAPISetVariable
    set_variable.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p)
    set_variable.restype = ctypes.c_int
    if not set_variable(ocr.handle, b"tessedit_char_whitelist", b"0123456789"):
        raise VisionError("Could not configure numeric Workshop OCR")
    ocr.tess.TessBaseAPISetPageSegMode(ocr.handle, 8)
    try:
        return int(read_label(label_mask(image, (522, 225, 550, 241), WORKSHOP_TEXT, ocr), ocr))
    finally:
        set_variable(ocr.handle, b"tessedit_char_whitelist", b"")
        ocr.tess.TessBaseAPISetPageSegMode(ocr.handle, 7)


def read_render(image, modal, ocr):
    title = label_mask(image, (380, 580, 651, 616), WORKSHOP_TEXT, ocr)
    if modal == 0 and title is None:
        return None
    if read_label(title, ocr) != "DESIGN WORKSHOP":
        raise VisionError("Original Workshop caption not visible")
    status = read_label(label_mask(image, (286, 643, 744, 676), WORKSHOP_TEXT, ocr), ocr)
    if modal == 1:
        name = read_label(label_mask(image, (380, 197, 645, 226), WORKSHOP_TEXT, ocr), ocr)
        return {"status": status, "preview_name": name, "cost_minerals": read_quote(image, ocr)}
    cells = []
    for row in range(4):
        for column in range(5):
            x, y = 242 + 108 * column, 172 + 94 * row
            box = (x + 4, y + 1, x + 104, y + 19)
            if label_mask(image, box, PICKER_LABEL, ocr) is not None:
                cells.append({"row": row, "column": column})
    if not cells:
        raise VisionError("Original Workshop picker labels not visible")
    return {"status": status, "labelled_picker_cells": cells}


def observe(driver, path, modal, vision, previous_state=None):
    deadline = time.monotonic() + 30
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = live_state(driver)
        if state["modal_state"] != modal or state["workshop_open"] != bool(modal):
            previous = None
            time.sleep(.25)
            continue
        if previous_state is not None and modal == 1 and previous_state["modal_state"] == 1:
            if state["draft"] == previous_state["draft"]:
                previous = None
                time.sleep(.25)
                continue
        with vision.Image.open(path) as image:
            if image.size != (1024, 768):
                raise ProtocolError("The Workshop observer requires a 1024x768 viewport")
            try:
                state["render"] = read_render(image.convert("RGB"), modal, vision.vision)
            except (VisionError, ValueError) as error:
                last_error = error
                previous = None
                time.sleep(.25)
                continue
        if state == previous:
            return state
        previous = state
        time.sleep(.35)
    raise ProtocolError(f"Original Workshop checkpoint did not settle at {path}: {last_error}")



def trace_case(driver, observer, vision, case_input, directory):
    startup.setup(driver, observer, vision, directory, contract.SEED)
    initial = observe(driver, directory / "initial-map.png", 0, vision)
    world = initial["world"]
    prototypes = {record["slot"]: record for record in initial["prototypes"]}
    trace = [{
        "action": "initial", "workshop_open": False, "modal_state": 0,
        "draft": None, "render": None, "prototype_changes": {"changed": [], "removed_slots": []},
    }]
    state = initial
    for index, action in enumerate(case_input["actions"], 1):
        control = contract.ACTIONS[action]
        if isinstance(control, str):
            startup.base.raw_key(driver, control)
        else:
            driver.click(*control)
        state = observe(driver, directory / f"checkpoint-{index}.png",
                        contract.MODAL_STATES[action], vision, previous_state=state)
        if state["world"] != world:
            raise ProtocolError(f"All-faction state changed during Workshop action {action}")
        current = {record["slot"]: record for record in state["prototypes"]}
        trace.append({
            "action": action,
            "workshop_open": state["workshop_open"],
            "modal_state": state["modal_state"],
            "draft": state["draft"],
            "render": state["render"],
            "prototype_changes": {
                "changed": [record for slot, record in current.items() if prototypes.get(slot) != record],
                "removed_slots": sorted(prototypes.keys() - current.keys()),
            },
        })
        (directory / "trace-progress.json").write_text(json.dumps({"trace": trace}, indent=2) + "\n")
    output = {"world": world, "initial_prototypes": initial["prototypes"], "trace": trace}
    contract.validate_output(output, case_input)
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
    root = Path(tempfile.mkdtemp(prefix="workshop-", dir=args.artifacts))
    print(f"Original Workshop artifacts: {root}", file=sys.stderr, flush=True)
    observer = startup.base.FactionVision()
    vision = startup.transport.base.ContextVision()
    driver = None
    try:
        driver = startup.transport.base.ContextDriver(args.assets, args.wine, root)
        game_maps = driver.work / "game/maps"
        for path in game_maps.iterdir():
            if path.is_file() and path.suffix.lower() == ".mp":
                path.unlink()
        synthetic_map = startup.base.arid_map()
        (game_maps / "PLANET.MP").write_bytes(synthetic_map)
        rows = []
        for case in cases:
            directory = root / case["id"]
            directory.mkdir()
            output = trace_case(driver, observer, vision, case["input"], directory)
            rows.append({"id": case["id"], "status": "ok", "output": output})
        if fingerprint() != initial_fingerprint:
            raise ProtocolError("Original Workshop recorder changed during recording")
        write_response(dict(
            driver.metadata,
            contract=contract.ALGORITHM,
            adapter_sha256=initial_fingerprint,
            map_sha256=hashlib.sha256(synthetic_map).hexdigest(),
            fixture=contract.FIXTURE,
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
        print(f"Original Workshop trace failed: {error}", file=sys.stderr)
        raise SystemExit(1)
