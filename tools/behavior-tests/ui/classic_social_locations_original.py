#!/usr/bin/env python3
"""Observe Social Engineering in classic terran.exe through rendered original controls."""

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

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_landing_locations_original as landing
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-social-locations.json"
LANDING = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
FRAME = {(35, 59, 34), (49, 78, 44)}
DARK = (0, 0, 0)
TEAL = (77, 156, 176)
BODY = (71, 144, 161)
BLUE = (92, 124, 188)
ICON = {(104, 140, 196), (120, 164, 212), (92, 124, 188), (216, 224, 235)}
LOCK_IDLE = {(17, 63, 87), (14, 37, 75)}
LOCK_CHECKED = {(232, 64, 20), (212, 24, 24)}
ARROW = {(16, 45, 79), (53, 61, 115), (17, 50, 79), (69, 122, 130), (116, 116, 200)}
TRACK = ({(35, 59, 34), (11, 29, 17)}, {(52, 29, 9), (82, 66, 12)}, {(13, 18, 15), (42, 49, 48)})
FILL = ({(73, 108, 61), (116, 156, 56)}, {(228, 104, 24), (193, 173, 26)}, {(137, 166, 166), (202, 220, 211)})
ALLOCATIONS = ("ECONOMY", "PSYCH", "LABS")
POLICIES = (("POLITICS", "FRONTIER"), ("ECONOMICS", "SIMPLE"), ("VALUES", "SURVIVAL"), ("FUTURE SOCIETY", "NONE"))
RATINGS = (("ECONOMY", "0"), ("EFFIC", "+2"), ("SUPPORT", "0"), ("MORALE", "-1"), ("POLICE", "-1"),
           ("GROWTH", "0"), ("PLANET", "+1"), ("PROBE", "0"), ("INDUSTRY", "0"), ("RESEARCH", "0"))


def fingerprint():
    sources = (Path(__file__), CASES, LANDING, landing.CASES, Path(landing.__file__),
               *(Path(module.__file__) for module in (landing.rules, landing.faction, landing.classic, landing.drivers,
                                                       hud, pixels, spatial, vision)))
    digest = hashlib.sha256()
    for source in sources:
        digest.update(source.read_bytes())
    return digest.hexdigest()


def bounds(image, region, colors):
    return spatial.measure_bounds(image, region, colors.__contains__)


def glyph(image, ocr, region, color, label):
    return landing.caption(image, ocr, pixels, region, label, color, compact=True)


def bands(image, region, colors):
    left, top, right, bottom = region
    active = []
    for y in range(top, bottom):
        if any(image.getpixel((x, y)) in colors for x in range(left, right)):
            if active and active[-1][-1] == y:
                active[-1][1] = y + 1
            else:
                active.append([y, y + 1])
    return [bounds(image, (left, y1, right, y2), colors) for y1, y2 in active]


def button(image, ocr, face, ink, label):
    return landing.button(image, ocr, pixels, face, ink, label)


def tutorial(image, ocr):
    opening = (22, 592, 628, 614)
    text = pixels.text(image, opening, BLUE, ocr)
    if not text.startswith("ON THE") or "FUTURE UTOPIA" not in text:
        raise vision.VisionError("Classic Social Engineering introduction is not open")
    return {
        "dialog_frame": bounds(image, (3, 570, 643, 761), {(73, 108, 61)}),
        "message_lines": bands(image, (20, 592, 630, 712), {BLUE, (132, 192, 200)}),
        "pointer": bounds(image, (320, 232, 444, 574), {(116, 192, 160)}),
        "controls": [
            button(image, ocr, (22, 722, 324, 749), (125, 728, 215, 743), "TOUR"),
            button(image, ocr, (325, 722, 627, 749), (429, 728, 521, 743), "CONTINUE"),
        ],
    }


def policies(image, ocr):
    result = []
    for row, (name, selected) in enumerate(POLICIES):
        top = 205 + row * 73
        cells = []
        for index in range(4):
            left = 137 + index * 148
            option_area = (left, top + 24, left + 149, top + 47)
            roster = bounds(image, (left, top + 47, left + 149, top + 69), FRAME)
            if index == 0:
                ink = (left + 5, top + 27, left + 145, top + 43)
                control = glyph(image, ocr, ink, DARK, selected)
                control["plate_bounds"] = bounds(image, option_area, landing.rules.FILL[True])
            else:
                if image.getpixel((left + 9, top + 31)) in spatial.CONTROL_FILL:
                    raise vision.VisionError("Classic neutral policy grid showed another labeled option")
                control = None
            visible = FRAME | landing.rules.FILL[True] if control else FRAME
            cells.append({"slot": index, "option_bounds": bounds(image, option_area, visible),
                          "modifier_frame": roster, "selected_option": control})
        result.append({"heading": glyph(image, ocr, (359, top + 3, 514, top + 22), TEAL, name),
                       "frame": bounds(image, (135, top, 734, top + 71), FRAME), "cells": cells})
    return result


def ratings(image, ocr):
    result = []
    for index, (name, value) in enumerate(RATINGS):
        top = 229 + 22 * index
        result.append({
            "label": glyph(image, ocr, (773, top + 2, 855, top + 20), DARK, name),
            "value": glyph(image, ocr, (858, top + 2, 882, top + 20), DARK, value),
            "icon": bounds(image, (744, top + 1, 772, top + 21), ICON),
            "plate": bounds(image, (737, top, 884, top + 23), spatial.CONTROL_FILL),
        })
    return result


def allocations(image, ocr):
    result = {}
    for index, name in enumerate(ALLOCATIONS):
        left = 14 + 251 * index
        area = (left + 42, 711, left + 200, 728)
        observed = pixels.text(image, area, TEAL, ocr)
        match = re.fullmatch(rf"{name} (\d+)%", observed)
        if not match:
            raise vision.VisionError(f"Classic {name} allocation caption was unreadable: {observed!r}")
        percent = int(match[1])
        lock = (left, 738, left + 24, 754)
        locked = any(pixel in LOCK_CHECKED for pixel in image.crop(lock).getdata())
        bar = (left + 24, 738, left + 242, 754)
        result[name.lower()] = {
            "percent": percent,
            "caption": {"label": observed, "bounds": bounds(image, area, {TEAL})},
            "decrease": bounds(image, (left, 708, left + 20, 730), ARROW),
            "increase": bounds(image, (left + 222, 708, left + 242, 730), ARROW),
            "lock": bounds(image, lock, LOCK_CHECKED if locked else LOCK_IDLE), "locked": locked,
            "bar_track": bounds(image, bar, TRACK[index] | FILL[index]),
            "bar_fill": bounds(image, bar, FILL[index]) if percent else None,
        }
    return result


def information(image, ocr):
    # Turn projections can vary on the classic unseeded random map.
    forecast = ((268, 348, 622, 640, "NET INCOME:"), (268, 355, 640, 655, "BREAKTHROUGHS:"))
    labels = [glyph(image, ocr, (x1, top, x2, bottom), BODY, label) for x1, x2, top, bottom, label in forecast]
    penalty_box = (507, 622, 730, 642)
    penalty = None
    if (255, 0, 0) in set(image.crop(penalty_box).getdata()):
        penalty = {"label": pixels.text(image, penalty_box, (255, 0, 0), ocr),
                   "bounds": bounds(image, penalty_box, {(255, 0, 0)})}
    return {
        "heading": glyph(image, ocr, (401, 582, 625, 601), (168, 212, 220), "SOCIAL ENGINEERING"),
        "budget_labels": labels, "penalty": penalty,
        "panes": [bounds(image, region, FRAME) for region in (
            (5, 568, 244, 703), (260, 574, 765, 687), (779, 567, 1020, 759),
        )],
        "effect_heading": glyph(image, ocr, (825, 571, 984, 593), TEAL, "SOCIAL EFFECTS"),
        "effect_lines": bands(image, (785, 600, 1014, 749), {BODY}),
    }


def social(image, ocr):
    symbols = {(116, 156, 56), (73, 108, 61), (232, 64, 20), (212, 24, 24), (88, 140, 44)}
    return {
        "panel_frame": bounds(image, (132, 201, 891, 503), {(73, 108, 61)}),
        "policies": policies(image, ocr),
        "society": {
            "heading": glyph(image, ocr, (760, 209, 867, 227), TEAL, "SOCIETY"),
            "frame": bounds(image, (734, 204, 885, 452), FRAME),
            "ratings": ratings(image, ocr),
        },
        "faction_effects": {
            "label": glyph(image, ocr, (762, 455, 857, 478), TEAL, "GAIANS"),
            "frame": bounds(image, (734, 452, 886, 504), FRAME),
            "icons": [bounds(image, (x, 479, x + 24, 501), symbols) for x in (742, 769, 796, 823, 851)],
        },
        "footer": [
            button(image, ocr, (263, 513, 429, 538), (322, 516, 372, 533), "OK"),
            button(image, ocr, (429, 513, 595, 538), (467, 516, 551, 533), "RESET"),
            button(image, ocr, (594, 513, 758, 538), (630, 516, 725, 533), "CANCEL"),
        ],
        "lower_panel": information(image, ocr),
        "allocations": allocations(image, ocr),
    }


def summary(image, ocr):
    return {
        "caption": glyph(image, ocr, (398, 261, 627, 282), BLUE, "DIFFICULTY LEVEL: CITIZEN"),
        "leader": glyph(image, ocr, (463, 290, 697, 310), BLUE, "LADY DEIRDRE OF THE GAIANS"),
        "year": glyph(image, ocr, (492, 309, 666, 329), BLUE, "MISSION YEAR 2101"),
        "portrait": bounds(image, (196, 284, 335, 448), {(30, 53, 30)}),
        "controls": pixels.buttons(image, ocr, True),
    }


def dispatch(driver, step):
    if "key" in step:
        key = step["key"]
        subprocess.run(["xdotool", "keydown", "--clearmodifiers", key, "sleep", ".18", "keyup", key],
                       env=driver.env, check=True, timeout=10)
    if "type" in step:
        subprocess.run(["xdotool", "type", "--clearmodifiers", "--delay", "90", step["type"]],
                       env=driver.env, check=True, timeout=10)
    for x, y in step.get("clicks", []):
        driver.click(x, y)
        if len(step["clicks"]) > 1:
            time.sleep(.35)


def capture(driver, ocr, directory, spec, reference_prefix):
    prefix = json.loads(json.dumps(landing.capture(driver, ocr, directory, pixels, hud)))
    if prefix != reference_prefix:
        raise ProtocolError("Classic Social Engineering landing prefix differs from its accepted trace")
    background = None
    trace = []
    saved = driver.work / "game" / "saves" / spec["filename"]
    if saved.exists():
        raise ProtocolError("Classic Social Engineering already has the declared private save")
    saved_hash = None
    for step in spec["steps"]:
        dispatch(driver, step)
        panel = step["view"]

        def read(image):
            if panel == "tutorial":
                return tutorial(image, ocr)
            if panel == "social":
                state = social(image, ocr)
                rates = [row["percent"] for row in state["allocations"].values()]
                if rates != step["rates"] or state["allocations"]["labs"]["locked"] != step["labs_lock"]:
                    raise vision.VisionError(f"Classic allocation has not matched the expected original checkpoint: {rates}")
                return state
            if panel == "map":
                return landing.read_map(image, ocr, pixels, hud)
            if panel == "load-summary":
                return summary(image, ocr)
            return pixels.locate(image, background, panel, ocr)

        path = directory / f"{step['id']}.png"
        data = landing.settled(driver, ocr, path, read)
        if panel == "map":
            with ocr.Image.open(path) as screenshot:
                background = screenshot.convert("RGB")
        if step["id"] == "saved":
            if not saved.is_file() or saved.stat().st_size == 0:
                raise ProtocolError("Classic Social Engineering save did not produce the declared file")
            saved_hash = hashlib.sha256(saved.read_bytes()).digest()
        if saved_hash and hashlib.sha256(saved.read_bytes()).digest() != saved_hash:
            raise ProtocolError("Classic Social Engineering route did not preserve the same save")
        trace.append({"id": step["id"], "view": panel, "locations": data, "save_present": saved.is_file()})
        with (directory / "progress.log").open("a") as log:
            print(step["id"], file=log)
    return {"prefix": prefix, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Social Engineering route")
    case, = request["cases"]
    prefix = validate_observations(read_json(LANDING), read_json(landing.CASES))[case["input"]["prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="classic-social-", dir=args.artifacts))
    print(f"Private classic Social Engineering evidence: {directory}", file=sys.stderr, flush=True)
    ocr = vision.MenuVision()
    try:
        driver = landing.classic.ClassicDriver(args.assets, args.wine, directory)
        try:
            output = capture(driver, ocr, directory, case["input"], prefix)
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
    if fingerprint() != initial:
        raise ProtocolError("Classic Social Engineering recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
