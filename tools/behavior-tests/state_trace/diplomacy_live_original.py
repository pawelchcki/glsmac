#!/usr/bin/env python3
"""Trace original Commlink negotiation from a declared known contact."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_opening_original as opening
from state_trace import original
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError, consensus


CASES = Path(__file__).with_name("cases") / "hive-commlink-negotiation.json"
PROFILE = "hive-commlink-negotiation-v1"
ACTIONS = {
    "open-commlink": ((957, 540), "commlink"),
    "hail-yang": ((924, 373), "greeting"),
    "acknowledge-greeting": ((510, 515), "tech-barter"),
    "decline-barter": ("Return", "tech-appeal"),
    "decline-appeal": ("Return", "treaty-offer"),
    "select-treaty-refusal": ("Down", "treaty-refusal-selected"),
    "decline-treaty": ("Return", "further-business"),
    "end-conversation": ("Return", "map"),
}
TOPICS = {
    "greeting": [(138, "CHAIRMAN YANG")],
    "tech-barter": [(138, "CENTAURI ECOLOGY"), (178, "DOCTRINE LOYALTY")],
    "tech-appeal": [(138, "EMERGENCY"), (158, "CENTAURI ECOLOGY")],
    "treaty-offer": [(158, "TREATY"), (178, "OF FRIENDSHIP")],
    "treaty-refusal-selected": [(158, "TREATY"), (178, "OF FRIENDSHIP")],
    "further-business": [(138, "FURTHER BUSINESS")],
}
CHOICES = {
    "greeting": (0, None), "tech-barter": (3, 0), "tech-appeal": (5, 0),
    "treaty-offer": (2, 0), "treaty-refusal-selected": (2, 1), "further-business": (3, 0),
}


FACTION_STATUS = 0x0096C9F8
FACTION_ENERGY = 0x0096CC00
FACTION_STRIDE = 0x20CC
MODAL_STATE = 0x009B7AE4
COMMLINK_STATE = 0x007492CC
DIPLOMACY_STATE = 0x0093FAB4
DIPLOMACY_PEER = 0x0093F7CC
OWNERS = range(1, 8)


def stage_contact(driver, contact):
    memory = original.NativeMemory(driver)
    path = Path(memory.file.name)
    process = path.parent
    pid = int(process.name)
    try:
        with path.open("r+b", buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    status = next(line for line in (process / "status").read_text().splitlines()
                                  if line.startswith("State:"))
                    if status.split()[1] == "T":
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError("original process did not stop for declared contact initialization")
                for pair in contact:
                    address = FACTION_STATUS + pair["from"] * FACTION_STRIDE + pair["to"] * 4
                    if memory.image_word(address) != pair["prior_status"]:
                        raise ProtocolError("original starting contact status differs from fixture")
                    data = struct.pack("<I", pair["initial_status"])
                    if os.pwrite(writer.fileno(), data, memory.address(address)) != len(data):
                        raise ProtocolError("incomplete original contact fixture write")
                    if memory.image_word(address) != pair["initial_status"]:
                        raise ProtocolError("original contact fixture readback failed")
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()


def native_diplomacy(driver):
    memory = original.NativeMemory(driver)
    try:
        rows = {}
        for owner in OWNERS:
            position = memory.address(FACTION_STATUS + owner * FACTION_STRIDE)
            values = struct.unpack("<16I24i8b", memory.read(position, 168))
            rows[f"player:{owner}"] = {
                "energy": memory.image_word(FACTION_ENERGY + owner * FACTION_STRIDE, signed=True),
                "status": list(values[:8]),
                "agenda": list(values[8:16]),
                "friction": list(values[16:24]),
                "last_spoke": list(values[24:32]),
                "native_counter": list(values[32:40]),
                "patience": list(values[40:48]),
            }
        return {"modal": memory.image_word(MODAL_STATE, signed=True),
                "commlink": memory.image_word(COMMLINK_STATE, signed=True),
                "session": memory.image_word(DIPLOMACY_STATE, signed=True),
                "peer_slot": memory.image_word(DIPLOMACY_PEER, signed=True),
                "relationships": rows}
    finally:
        memory.close()


def fingerprint():
    digest = hashlib.sha256(opening.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def text(image, ocr, box, *, orange=False):
    cropped = image.crop(box)
    mask = ocr.Image.new("L", cropped.size, 255)
    mask.putdata([
        0 if ((r > 140 and g > 65 and b < 110) if orange else (b > 80 and b > r + 20)) else 255
        for r, g, b in cropped.getdata()
    ])
    bounds = mask.point(lambda value: 255 - value).getbbox()
    if bounds is None:
        return ""
    mask = ocr.ImageOps.expand(mask.crop(bounds), 8, 255)
    return consensus([
        ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.NEAREST))
        for scale in (3, 4, 5)
    ])


def choice_state(image):
    present, selected = [], []
    for index in range(7):
        y = 307 + 22 * index
        pixels = list(image.crop((767, y, 797, y + 14)).getdata())
        if sum(b > 80 and b > r + 24 for r, g, b in pixels) > len(pixels) // 2:
            present.append(index)
        if sum(g > 110 and b > r + 24 for r, g, b in pixels) > len(pixels) // 2:
            selected.append(index)
    if present != list(range(len(present))) or len(selected) > 1:
        raise VisionError("original diplomacy choice stack is unstable")
    return len(present), (selected[0] if selected else None)


def read_ui(image, ocr, stage, native):
    if image.size != (1024, 768):
        raise ProtocolError("original diplomacy needs a 1024x768 viewport")
    if stage in ("map", "commlink"):
        if native["session"] != 0 or native["modal"] != 0:
            raise VisionError("original diplomatic dialog has not closed")
        contact = text(image, ocr, (883, 359, 962, 384))
        if stage == "commlink":
            if contact != "1. YANG":
                raise VisionError("original Commlink row has not settled")
            return {"stage": stage, "contact": contact}
        button = text(image, ocr, (907, 532, 1012, 548), orange=True)
        if button != "COMMLINK" or contact:
            raise VisionError("original map control has not returned")
        return {"stage": stage, "button": button}
    if (native["session"], native["modal"], native["peer_slot"]) != (1, 1, 2):
        raise VisionError("original Hive diplomacy modal did not open")
    heading = text(image, ocr, (420, 111, 607, 129))
    if heading != "HIVE - NONCOMMITTAL":
        raise VisionError(f"unexpected original Hive header: {heading}")
    count, selected = choice_state(image)
    if (count, selected) != CHOICES[stage]:
        raise VisionError(f"original {stage} choices have not settled: {(count, selected)}")
    topics = []
    for y, phrase in TOPICS[stage]:
        line = text(image, ocr, (345, y, 815, y + 20))
        normalize = lambda value: re.sub(r"[^A-Z0-9]", "", value)
        if normalize(phrase) not in normalize(line):
            raise VisionError(f"original diplomacy did not show {phrase}")
        topics.append(phrase)
    result = {"stage": stage, "heading": heading, "topics": topics,
              "choices": count, "selected": selected}
    if stage == "further-business":
        status = text(image, ocr, (340, 620, 424, 636))
        if status != "TRUCE":
            raise VisionError(f"original diplomatic status has not settled: {status}")
        result["status"] = status
    return result


def observe(driver, vision, identities, frame, stage):
    previous, last_error = None, None
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        diplomacy = native_diplomacy(driver)
        with vision.Image.open(frame) as image:
            try:
                ui = read_ui(image.convert("RGB"), vision.vision, stage, diplomacy)
            except VisionError as error:
                previous, last_error = None, error
                time.sleep(.25)
                continue
        world = original.native(driver)
        if world["turn"] != 1:
            raise ProtocolError("original Hive negotiation advanced past Mission Year 2101")
        state = opening.opening_state(driver, world, identities)
        state["diplomacy"] = diplomacy
        state["diplomacy_ui"] = ui
        if state == previous:
            return state
        previous = state
        time.sleep(.35)
    raise ProtocolError(f"original diplomacy checkpoint did not settle at {frame}: {last_error}")


def capture(case, args, path):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, path)
        maps = driver.work / "game/maps"
        for candidate in maps.glob("*"):
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        fixture = case["input"]["fixture"]
        first = original.setup(driver, observer, vision, path, fixture["reference_rng_seed"])
        identities = original.Identity(first)
        stage_contact(driver, fixture["contact"])
        output = {"checkpoints": []}
        for action in case["input"]["actions"]:
            kind, identifier = action["kind"], action["id"]
            stage = "map"
            if kind != "snapshot":
                control, stage = ACTIONS[kind]
                if isinstance(control, str):
                    original.base.raw_key(driver, control)
                else:
                    driver.click(*control)
            state = observe(driver, vision, identities, path / f"{identifier}.png", stage)
            output["checkpoints"].append({"id": identifier, "after_action": identifier, "state": state})
            (path / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
        validate_reference_output(output, case["input"])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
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
    declared = read_json(CASES)["cases"]
    if any(case not in declared for case in cases):
        raise ProtocolError("undeclared original Hive negotiation input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="commlink-", dir=args.artifacts))
    metadata = None
    results = []
    for case in cases:
        path = root / case["id"]
        path.mkdir()
        current, output = capture(case, args, path)
        if metadata is not None and current != metadata:
            raise ProtocolError("original diplomacy runtime or sources changed across cases")
        metadata = current
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("original diplomacy recorder changed during execution")
    write_response(dict(metadata, contract=PROFILE, algorithm=ALGORITHM, adapter_sha256=initial), results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"original diplomacy capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
