#!/usr/bin/env python3
"""Measure the original classic game rules menu and live checkbox changes."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_menu_locations_original as classic
from ui import drivers, spatial, vision


CASES = Path(__file__).with_name("cases") / "classic-custom-rules-locations.json"
CENTERS = classic.MAIN_CENTERS
SETUP = (
    ("main", None, CENTERS, "START GAME", 0),
    ("map-type", "Enter", CENTERS[2:], "MAKE RANDOM MAP", 0),
    ("planet-size", "Enter", CENTERS[1:], "TINY PLANET", 2),
    ("difficulty", "Enter", CENTERS[1:], "CITIZEN", 0),
)
RULES = (
    ("rules-standard-focused", "Enter", "menu", 0),
    ("rules-current-focused", "ArrowDown", "menu", 1),
    ("rules-custom-focused", "ArrowDown", "menu", 2),
    ("custom-rules-open", "Enter", "panel", True),
    ("survey-unchecked", [361, 569], "panel", False),
    ("rules-canceled", [899, 739], "menu", 2),
    ("custom-rules-reopened", "Enter", "panel", True),
    ("survey-unchecked-again", [361, 569], "panel", False),
    ("standard-rules-restored", [443, 739], "panel", True),
)
BLACK = (0, 0, 0)
BLUE_TEXT = (92, 124, 188)
FILL = {
    True: {(120, 164, 212), (104, 140, 196)},
    False: {(103, 91, 181), (28, 80, 99)},
}
CHECKBOX = {
    True: {(53, 61, 115), (17, 50, 79)},
    False: {(11, 18, 24), (13, 28, 48)},
}
RULE_LABELS = ("PLAY WITH STANDARD RULES", "PLAY WITH CURRENT RULES", "CUSTOMIZE RULES")
FOOTER_LABELS = ("STANDARD RULES", "OK", "CANCEL")


def measure(image, region, palette):
    return spatial.measure_bounds(image, region, lambda pixel: pixel in palette)


def read_rules_menu(ocr, image, focus):
    buttons = []
    for center in CENTERS[-3:]:
        glyph = measure(image, (685, center - 9, 978, center + 10), {classic.INACTIVE, classic.ACTIVE})
        colors = {color: count for count, color in image.crop(glyph).getcolors() or ()}
        selected = colors.get(classic.ACTIVE, 0) > 500
        palette = classic.ACTIVE if selected else classic.INACTIVE
        other = classic.INACTIVE if selected else classic.ACTIVE
        if colors.get(palette, 0) < 500 or colors.get(other, 0) > 0:
            raise vision.VisionError("classic rules menu label paint is incomplete")
        plate = measure(image, (680, center - 23, 981, center + 22), classic.PLATE)
        buttons.append({"label": classic.masked_text(ocr, image, glyph, palette), "selected": selected,
                        "plate_bounds": plate, "glyph_bounds": glyph})
    if tuple(button["label"] for button in buttons) != RULE_LABELS:
        raise vision.VisionError("waiting for original rules menu labels")
    if [index for index, button in enumerate(buttons) if button["selected"]] != [focus]:
        raise vision.VisionError("waiting for original rules menu focus")
    return {"buttons": buttons}


def read_custom_rules(ocr, image, survey_checked):
    glyph = measure(image, (540, 285, 845, 305), {BLUE_TEXT})
    title = classic.masked_text(ocr, image, glyph, BLUE_TEXT)
    if title != "CUSTOMIZE GAME RULES":
        raise vision.VisionError("waiting for original Customize Game Rules panel")
    rows = []
    for index, top in enumerate(range(318, 693, 22)):
        known = [checked for checked, palette in FILL.items()
                 if all(image.getpixel((981, y)) in palette for y in range(top, top + 19))]
        if len(known) != 1:
            raise vision.VisionError("classic rule row fill has no unique checked state")
        checked, = known
        row = {"index": index, "checked": checked,
               "row_bounds": measure(image, (374, top, 1010, top + 19), FILL[checked]),
               "checkbox_bounds": measure(image, (350, top, 374, top + 19), CHECKBOX[checked]),
               "glyph_bounds": measure(image, (375, top + 1, 960, top + 18), {BLACK})}
        rows.append(row)
    survey = rows[11]
    label = classic.masked_text(ocr, image, survey["glyph_bounds"], BLACK).split(":", 1)[0]
    if label != "NO UNITY SURVEY" or survey["checked"] != survey_checked:
        raise vision.VisionError("waiting for original survey checkbox and its intended checked state")
    buttons = []
    for x in (350, 571, 792):
        plate = measure(image, (x - 2, 724, x + 216, 750), FILL[False])
        label_bounds = measure(image, (x + 20, 732, x + 195, 745), {BLACK})
        buttons.append({"label": classic.masked_text(ocr, image, label_bounds, BLACK),
                        "plate_bounds": plate, "glyph_bounds": label_bounds})
    if tuple(button["label"] for button in buttons) != FOOTER_LABELS:
        raise vision.VisionError("original custom rules footer labels do not match")
    return {"title": title, "title_glyph_bounds": glyph, "survey_label": label, "rows": rows, "buttons": buttons,
            "list_frame": measure(image, (338, 276, 1024, 728), {(35, 59, 34), (49, 78, 44)})}


def settled(driver, ocr, path, view, expected):
    previous = None
    last_error = "no screenshot"
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            with ocr.Image.open(path) as screenshot:
                image = screenshot.convert("RGB")
                if image.size != (1024, 768):
                    raise vision.VisionError("classic rules screenshot used the wrong viewport")
                payload = (read_rules_menu if view == "menu" else read_custom_rules)(ocr, image, expected)
            if payload == previous:
                return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), **payload}
            previous = payload
            last_error = "classic rules geometry has not settled"
        except vision.VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(0.2)
    raise vision.VisionError(f"classic rules observation {path.name} timed out: {last_error}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared classic custom rules case")
    case, = request["cases"]
    if case["input"]["actions"] != [action for _, action, *_ in (*SETUP, *RULES) if action]:
        raise ProtocolError("classic custom rules input does not match the recorder route")
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private classic rules captures: {artifacts}", file=sys.stderr, flush=True)
    sources = (Path(__file__), *(Path(module.__file__) for module in (classic, drivers, spatial, vision)))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in sources)).hexdigest()
    ocr = vision.MenuVision()
    try:
        driver = classic.ClassicDriver(args.assets, args.wine, artifacts)
        try:
            driver.start()
            route = []
            for identity, key, centers, first, focus in SETUP:
                if key:
                    driver.key(key)
                frame = classic.settled(driver, ocr, artifacts / f"{identity}.png", centers, first, focus)
                route.append({"id": identity, "locations": frame})
            trace = []
            for identity, action, view, expected in RULES:
                if isinstance(action, str):
                    driver.key(action)
                else:
                    driver.click(*action)
                frame = settled(driver, ocr, artifacts / f"{identity}.png", view, expected)
                trace.append({"id": identity, "action": action, "view": view, "locations": frame})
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
