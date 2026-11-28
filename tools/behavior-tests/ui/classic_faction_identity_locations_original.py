#!/usr/bin/env python3
"""Measure the classic original faction roster, profile and name field."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_custom_rules_locations_original as rules
from ui import classic_menu_locations_original as classic
from ui import drivers, spatial, vision


CASES = Path(__file__).with_name("cases") / "classic-faction-identity-locations.json"
STEPS = (
    ("faction-gaian", "Enter", 0),
    ("faction-hive", "ArrowDown", 1),
    ("faction-gaian-restored", "ArrowUp", 0),
    ("identity-name-open", "Enter", None),
    ("identity-canceled", "Escape", 0),
)
ROSTER = (
    "GAIA'S STEPDAUGHTERS", "HUMAN HIVE", "UNIVERSITY OF PLANET", "MORGAN INDUSTRIES",
    "SPARTAN FEDERATION", "THE LORD'S BELIEVERS", "PEACEKEEPING FORCES",
)


def title(ocr, image, region, expected):
    glyph = rules.measure(image, region, {rules.BLUE_TEXT})
    label = classic.masked_text(ocr, image, glyph, rules.BLUE_TEXT)
    if label != expected:
        raise vision.VisionError(f"waiting for the original {expected} heading")
    return {"label": label, "glyph_bounds": glyph}


def footers(ocr, image, positions, width, names):
    buttons = []
    for x, name in zip(positions, names, strict=True):
        bounds = rules.measure(image, (x - 2, 725, x + width + 2, 750), rules.FILL[False])
        glyph = rules.measure(image, (x + 14, 732, x + width - 14, 745), {rules.BLACK})
        label = classic.masked_text(ocr, image, glyph, rules.BLACK)
        if label != name:
            raise vision.VisionError("original faction or identity footer label is absent")
        buttons.append({"label": label, "plate_bounds": bounds, "glyph_bounds": glyph})
    return buttons


def profile(image):
    return {
        "frame": spatial.measure_modal_outline(image, (43, 48, 713, 261)),
        "portrait_frame": rules.measure(image, (54, 60, 187, 222), {(30, 53, 30)}),
        "text_glyph_bounds": rules.measure(image, (194, 64, 697, 233), {rules.BLUE_TEXT}),
    }


def read_roster(ocr, image, focus):
    heading = title(ocr, image, (605, 553, 895, 568), "CHOOSE A FACTION")
    rows = []
    for top, expected in zip(range(583, 698, 19), ROSTER, strict=True):
        selected = image.getpixel((810, top)) in rules.FILL[True]
        fill = rules.FILL[selected]
        if not all(image.getpixel((810, y)) in fill for y in range(top, top + 16)):
            raise vision.VisionError("original faction row fill is incomplete")
        label_bounds = rules.measure(image, (482, top + 1, 807, top + 16), {rules.BLACK})
        label = classic.masked_text(ocr, image, label_bounds, rules.BLACK).strip("_ ").replace("’", "'")
        if label != expected:
            raise vision.VisionError("original faction roster label differs")
        rows.append({"label": label, "selected": selected,
                     "row_bounds": rules.measure(image, (481, top, 1008, top + 16), fill),
                     "label_glyph_bounds": label_bounds,
                     "epithet_glyph_bounds": rules.measure(image, (813, top + 1, 1007, top + 16), {rules.BLACK})})
    if [index for index, row in enumerate(rows) if row["selected"]] != [focus]:
        raise vision.VisionError("waiting for original faction focus")
    return {"faction_frame": spatial.measure_modal_outline(image, (468, 541, 1024, 765)),
            "title": heading, "rows": rows, "profile": profile(image),
            "buttons": footers(ocr, image, (482, 659, 836), 171, ("OTHER", "OK", "CANCEL"))}


def read_name(ocr, image):
    heading = title(ocr, image, (550, 659, 812, 677), "ENTER YOUR NAME")
    prompt_color = (120, 164, 212)
    prompt = rules.measure(image, (350, 689, 460, 703), {prompt_color})
    highlighted = rules.measure(image, (420, 682, 580, 719), {(100, 81, 63)})
    x1, y1, x2, y2 = highlighted
    name = rules.measure(image, (x1 + 2, y1 + 1, x2 - 2, y2 - 2), {rules.BLACK})
    prompt_text = classic.masked_text(ocr, image, prompt, prompt_color)
    name_text = classic.masked_text(ocr, image, name, rules.BLACK)
    if "FEMALE" not in prompt_text or name_text != "DEIRDRE":
        raise vision.VisionError("waiting for original Gaian name prompt and selection")
    return {"identity_frame": spatial.measure_modal_outline(image, (329, 642, 1024, 765)),
            "title": heading, "profile": profile(image),
            "field_outline": rules.measure(image, (344, 677, 1013, 717), {(49, 78, 44)}),
            "prompt_glyph_bounds": prompt, "name_glyph_bounds": name, "name_selection_bounds": highlighted,
            "selected_name": name_text,
            "buttons": footers(ocr, image, (348, 569, 791), 215, ("CHANGE GENDER", "OK", "CANCEL"))}


def settled(driver, ocr, path, focus):
    previous = None
    deadline = time.monotonic() + 40
    last_error = "no screenshot"
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            with ocr.Image.open(path) as screenshot:
                image = screenshot.convert("RGB")
                if image.size != (1024, 768):
                    raise vision.VisionError("classic faction screenshot used the wrong viewport")
                info = read_name(ocr, image) if focus is None else read_roster(ocr, image, focus)
            if info == previous:
                return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), **info}
            previous = info
            last_error = "classic faction or identity geometry has not settled"
        except vision.VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(0.2)
    raise vision.VisionError(f"classic faction observation {path.name} timed out: {last_error}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared classic faction identity case")
    case, = request["cases"]
    keys = [key for _, key, *_ in (*rules.SETUP, rules.RULES[0], *STEPS) if key]
    if case["input"]["keys"] != keys:
        raise ProtocolError("classic faction input does not match the recorder route")
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private classic faction captures: {artifacts}", file=sys.stderr, flush=True)
    modules = (rules, classic, drivers, spatial, vision)
    sources = (Path(__file__), *(Path(module.__file__) for module in modules))
    fingerprint = hashlib.sha256(b"".join(source.read_bytes() for source in sources)).hexdigest()
    ocr = vision.MenuVision()
    try:
        driver = classic.ClassicDriver(args.assets, args.wine, artifacts)
        try:
            driver.start()
            route = []
            for identity, key, centers, first, focus in rules.SETUP:
                if key:
                    driver.key(key)
                frame = classic.settled(driver, ocr, artifacts / f"{identity}.png", centers, first, focus)
                route.append({"id": identity, "locations": frame})
            identity, key, view, focus = rules.RULES[0]
            driver.key(key)
            frame = rules.settled(driver, ocr, artifacts / f"{identity}.png", view, focus)
            route.append({"id": identity, "locations": frame})
            trace = []
            for identity, key, focus in STEPS:
                driver.key(key)
                frame = settled(driver, ocr, artifacts / f"{identity}.png", focus)
                trace.append({"id": identity, "locations": frame})
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    finally:
        ocr.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": {"route": route, "trace": trace}}])


if __name__ == "__main__":
    main()
