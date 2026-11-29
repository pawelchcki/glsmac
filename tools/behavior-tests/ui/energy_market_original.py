#!/usr/bin/env python3
"""Observe the original Economic Victory market command and the first elapsed year."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_opening_original as opening
from state_trace import diplomacy_live_original as diplomacy
from state_trace import original
from ui import laboratory_locations_original as labels
from ui import map_hud_locations_original as hud
from ui import spatial
from ui.vision import VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/energy-market.json"
DOCUMENT = UI / "energy-market.md"
ALGORITHM = "ui.energy_market.v1"
MARKET_DEADLINE = 0x0096EA5C
ECONOMIST_TITLE = (420, 261, 605, 280)
DIALOG_INK = {(92, 124, 188)}
PANEL_OUTLINE = {(49, 78, 44)}
TURN_BOX = (783, 572, 1016, 596)


def fingerprint():
    digest = sha256(diplomacy.fingerprint().encode() + opening.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, Path(labels.__file__), Path(spatial.__file__), Path(hud.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def setup_source(driver):
    game = driver.work / "game"
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.casefold() == ".mp":
            path.unlink()
    terrain = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.casefold() == "gaians.txt")
    stock = gaia.read_bytes()
    prefix = b"TECH, Ecology, SOCIAL,"
    if stock.count(prefix) != 1:
        raise ProtocolError("Unexpected original faction starting technology source")
    adjusted = stock.replace(prefix, b"TECH, Ecology, TECH, PlaEcon, SOCIAL,")
    gaia.write_bytes(adjusted)
    return {"map_sha256": sha256(terrain).hexdigest(), "gaian_stock_sha256": sha256(stock).hexdigest(),
            "gaian_fixture_sha256": sha256(adjusted).hexdigest()}


def fund(driver, balance):
    memory = original.NativeMemory(driver)
    try:
        address = memory.address(diplomacy.FACTION_ENERGY + diplomacy.FACTION_STRIDE)
        if memory.word(address, signed=True) != 11:
            raise ProtocolError("Original funded market fixture requires the stock Gaian treasury")
        with open(memory.file.name, "r+b", buffering=0) as owned:
            if os.pwrite(owned.fileno(), struct.pack("<i", balance), address) != 4:
                raise ProtocolError("Incomplete original market treasury staging")
        if memory.word(address, signed=True) != balance:
            raise ProtocolError("Original market treasury fixture failed direct readback")
    finally:
        memory.close()


def market_slots(driver):
    memory = original.NativeMemory(driver)
    try:
        slots = {}
        for owner in range(1, 8):
            address = memory.address(MARKET_DEADLINE + owner * diplomacy.FACTION_STRIDE)
            deadline, stake = struct.unpack("<ii", memory.read(address, 8))
            slots[f"player:{owner}"] = {"deadline_turn": deadline, "stake": stake}
        return slots
    finally:
        memory.close()


def glyph(image, ocr, bounds, colors=DIALOG_INK):
    label, measured = labels.text_from_palette(image, ocr, bounds, colors, (2, 3, 4))
    return {"label": label, "glyph_bounds": measured}


def market_popup(image, ocr, selected=None, resolved=False):
    caption = glyph(image, ocr, ECONOMIST_TITLE)
    if caption["label"] != "CHIEF ECONOMIST":
        raise VisionError("The original Chief Economist caption is absent")
    frames = {"caption_frame": spatial.measure_bounds(image, (174, 255, 847, 285), PANEL_OUTLINE.__contains__),
              "illustration_frame": spatial.measure_bounds(image, (175, 286, 380, 409),
                                                           {(30, 53, 30), (26, 47, 27)}.__contains__)}
    if resolved:
        message = glyph(image, ocr, (388, 288, 840, 310))
        year = re.search(r"(?<!\d)(21\d{2})(?!\d)", message["label"])
        if year is None:
            raise VisionError("The original market completion estimate is absent")
        text = {"message": [message], "expected_mission_year": int(year[1])}
        rows = []
        bottom = (180, 417, 842, 446)
    else:
        messages = [glyph(image, ocr, (387, y, 842, y + 19)) for y in (289, 310, 330)]
        cost = re.search(r"(\d[\d,]*)\s+ENERGY\b", messages[1]["label"])
        if cost is None:
            raise VisionError("The original market price is absent")
        text = {"message": messages, "quoted_credits": int(cost[1].replace(",", ""))}
        rows = []
        for index, (name, center) in enumerate((("NO", 430), ("YES", 452))):
            bounds = spatial.measure_bounds(image, (182, center - 10, 840, center + 10),
                                            spatial.CONTROL_FILL.__contains__)
            x1, y1, x2, y2 = bounds
            ink_box = (x1 + 2, y1 + 2, x2 - 2, y2 - 2)
            text_box = ink_box if index == 0 else (220, 444, 386, 460)
            entry = glyph(image, ocr, text_box, {(0, 0, 0)})
            entry["glyph_bounds"] = spatial.measure_bounds(image, ink_box, lambda pixel: pixel == (0, 0, 0))
            highlighted = image.getpixel((818, center))[1] > 125
            expected_label = "NO" if index == 0 else "INITIATE OUR MASTER PLAN"
            if not entry["label"].startswith(expected_label) or highlighted != (index == selected):
                raise VisionError("Original market response choice has not settled")
            rows.append(dict(entry, id=name.lower(), bounds=bounds, selected=highlighted))
        bottom = (180, 467, 842, 497)
    ok_bounds = spatial.measure_bounds(image, bottom, spatial.CONTROL_FILL.__contains__)
    x1, y1, x2, y2 = ok_bounds
    ok = glyph(image, ocr, (x1 + 2, y1 + 1, x2 - 2, y2 - 1), {(0, 0, 0)})
    if ok["label"] != "OK":
        raise VisionError("Original market OK control is absent")
    return {"caption": caption, "frames": frames, **text, "choices": rows, "ok": dict(ok, bounds=ok_bounds)}


def paint_map(image, ocr):
    turn = glyph(image, ocr, TURN_BOX, {(228, 104, 24)})
    year = glyph(image, ocr, (784, 725, 901, 741), {hud.TEAL_TEXT})
    treasury = glyph(image, ocr, (783, 740, 900, 756), {hud.TEAL_TEXT})
    value = re.fullmatch(r"(?:ENERGY|ENEROY):\s*(\d+)", treasury["label"])
    if turn["label"] != "TURN COMPLETE" or "MISSION YEAR" not in year["label"] or value is None:
        raise VisionError("Original market map HUD has not settled")
    treasury.update(label="ENERGY", value=int(value[1]))
    return {"turn_complete": turn, "mission_year": year, "displayed_energy": treasury}


def observe(driver, vision, frame, mode, selected=None):
    deadline = time.monotonic() + 35
    previous, error = None, None
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            live = diplomacy.native_diplomacy(driver)
            if live["session"] or live["modal"] != (mode != "map"):
                raise VisionError("Original market context has not settled")
            with vision.Image.open(frame) as screenshot:
                view = screenshot.convert("RGB")
            if view.size != (1024, 768):
                raise ProtocolError("Original market viewport outside the declared size")
            painting = paint_map(view, vision.vision) if mode == "map" else market_popup(
                view, vision.vision, selected, mode == "approved")
            point = {"world": original.native(driver), "diplomacy": live, "markets": market_slots(driver),
                     "surface": mode, "paint": painting}
            if point == previous:
                return point
            previous = point
        except VisionError as failure:
            error = failure
            previous = None
        time.sleep(.25)
    raise ProtocolError(f"Original market observation {frame.stem} did not settle: {error}")


def click(driver, bounds):
    x1, y1, x2, y2 = bounds
    driver.click((x1 + x2) // 2, (y1 + y2) // 2)


def capture(case, args, directory):
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = setup_source(driver)
        config = case["input"]
        original.setup(driver, observer, vision, directory, config["seed"])
        trace = []

        def checkpoint(name, mode, selected=None):
            point = observe(driver, vision, directory / f"{name}.png", mode, selected)
            trace.append({"id": name, **point})
            (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
            return point

        first = checkpoint("opening", "map")
        if first["world"]["players"][0]["owned_tech_ids"] != [6, 61]:
            raise ProtocolError("Original PlaEcon fixture has the wrong Gaian research ownership")
        fund(driver, config["balance"])
        funded = checkpoint("treasury-staged", "map")
        expected = deepcopy(first["diplomacy"])
        expected["relationships"]["player:1"]["energy"] = config["balance"]
        if funded["diplomacy"] != expected or funded["world"] != first["world"] or funded["markets"] != first["markets"]:
            raise ProtocolError("Original market funding changed undeclared state")
        original.base.raw_key(driver, "comma")
        if config["choice"] == "below-threshold":
            blocked = checkpoint("shortcut-stays-on-map", "map")
            if blocked != funded:
                raise ProtocolError("Original below-threshold command changed the measured map")
        else:
            quote = checkpoint("quote", "quote", 0)
            if quote["paint"]["quoted_credits"] != 1000:
                raise ProtocolError("Original opening market price differs from the declared paired case")
            if config["choice"] == "approve":
                click(driver, quote["paint"]["choices"][1]["bounds"])
                selected = checkpoint("approve-selected", "quote", 1)
                click(driver, selected["paint"]["ok"]["bounds"])
                approved = checkpoint("market-approved", "approved")
                if approved["paint"]["expected_mission_year"] != 2121:
                    raise ProtocolError("Original market estimate differs from the declared turn range")
                click(driver, approved["paint"]["ok"]["bounds"])
                active = checkpoint("active-on-map", "map")
                original.timing.hold_units(driver)
                opening.next_turn(driver, vision, directory, "normal-next-year", 2)
                following = checkpoint("market-after-year", "map")
                before = funded["diplomacy"]["relationships"]["player:1"]["energy"]
                after = active["diplomacy"]["relationships"]["player:1"]["energy"]
                stake = active["markets"]["player:1"]
                if before - after != 1000 or stake != {"deadline_turn": 21, "stake": 1000}:
                    raise ProtocolError("Original Economic Victory did not spend the quoted price and schedule the market")
                if active["world"] != funded["world"] or following["markets"] != active["markets"]:
                    raise ProtocolError("Original market scheduling changed an actor or failed to persist across the turn")
            else:
                click(driver, quote["paint"]["ok"]["bounds"])
                declined = checkpoint("declined-on-map", "map")
                if declined != funded:
                    raise ProtocolError("Declining the original market proposal changed the measured map")
        if [point["id"] for point in trace] != config["checkpoints"]:
            raise ProtocolError("Undeclared original Economic Victory checkpoint plan")
        metadata = dict(driver.metadata, **sources, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Economic Victory cases")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference = None
    results = []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(case, args, directory)
        if reference is not None and metadata != reference:
            raise ProtocolError("Original Economic Victory runtime changed across cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("Original Economic Victory recorder changed during capture")
    write_response(dict(reference, contract=ALGORITHM, adapter_sha256=initial), results)


if __name__ == "__main__":
    main()
