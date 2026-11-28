#!/usr/bin/env python3
"""Measure rendered locations of the original Save, Load, and Load Summary."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from protocol import ProtocolError, load_request, write_response
from state_trace import save_load_original as persistence
from ui import save_load_locations_contract as contract
from ui import spatial
from ui.vision import VisionError, consensus


BLUE = (92, 124, 188)
NAVY = (13, 23, 36)
TEAL = (71, 144, 161)
BLACK = (0, 0, 0)
FRAME = (73, 108, 61)
INNER_FRAME = (49, 78, 44)
SELECTOR_TITLE_FRAME = (35, 59, 34)
ICON = {(28, 80, 99), (183, 204, 198), (78, 131, 135), (116, 144, 144)}
SELECTED_FILL = {(120, 164, 212), (104, 140, 196)}


def fingerprint():
    digest = hashlib.sha256(persistence.reference.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), Path(spatial.__file__), Path(persistence.__file__),
                 contract.SOURCE_CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def element(identity, role, label, bounds, measurement, parent=None, **extra):
    return {"id": identity, "role": role, "label": label, "bounds": bounds,
            "measurement": measurement, "parent": parent, **extra}


def bounds(image, box, colors):
    return spatial.measure_bounds(image, box, lambda pixel: pixel in colors)


def text(image, box, color, ocr, compact=False):
    crop = image.crop(box)
    mask = ocr.Image.new("L", crop.size)
    mask.putdata([0 if pixel == color else 255 for pixel in crop.getdata()])
    ink = mask.point(lambda value: 255 - value).getbbox()
    if ink is None:
        raise VisionError("Original Save/Load label has no rendered ink")
    image = ocr.ImageOps.expand(mask.crop(ink), 8, 255)
    readings = [
        ocr.text(image.resize((image.width * scale, image.height * scale), ocr.Image.Resampling.LANCZOS))
        for scale in (2, 3, 4)
    ]
    return consensus([value.replace(" ", "") for value in readings] if compact else readings)


def union(boxes):
    return [min(box[0] for box in boxes), min(box[1] for box in boxes),
            max(box[2] for box in boxes), max(box[3] for box in boxes)]


def shell(image, prior, search):
    from PIL import ImageChops

    delta = ImageChops.difference(image, prior).crop(search).getbbox()
    if delta is None:
        raise VisionError("Original Save/Load modal did not paint a visible shell")
    actual = [value + search[index % 2] for index, value in enumerate(delta)]
    if any(bound == edge for bound, edge in zip(actual, search, strict=True)):
        raise VisionError("Original Save/Load shell reaches its measurement search boundary")
    return actual


def outer_frame(image, window):
    frame_scan = []
    for y in range(window[1], window[1] + 6):
        start = window[0]
        for x in range(window[0], window[2] + 1):
            if x < window[2] and image.getpixel((x, y)) == FRAME:
                continue
            frame_scan.append((x - start, start, x, y))
            start = x + 1
    length, start, end, y = max(frame_scan)
    left, right = start - 1, end
    if length < .75 * (window[2] - window[0]) or left < window[0] or right >= window[2]:
        raise VisionError("Original Save/Load frame lacks the visible top stroke")
    bottoms = []
    for x in (left, right):
        bottom = y + 1
        while bottom < window[3] and image.getpixel((x, bottom)) == FRAME:
            bottom += 1
        if bottom - y < (window[3] - window[1]) * .9:
            raise VisionError("Original Save/Load frame lacks its continuous visible side")
        bottoms.append(bottom)
    return [left, y, right + 1, max(bottoms)]


def file_entries(image, screen, ocr):
    rows = [("parent", 186, ".."), ("auto", 208, "AUTO")]
    if screen == "load":
        rows.append(("file", 230, persistence.FILE_NAME))
    records = []
    selection_count = 0
    for identity, top, expected_label in rows:
        selected = image.getpixel((650, top + 6)) in SELECTED_FILL
        icon = bounds(image, (363, top - 1, 381, top + 17), ICON)
        label_color = NAVY if selected else BLUE
        label_box = (383 if identity != "file" else 382, top + 1, 456, top + 16)
        ink = bounds(image, label_box, {label_color})
        label = expected_label if identity == "parent" else text(
            image, label_box, label_color, ocr, compact=identity == "file")
        if label != expected_label:
            raise VisionError("Original Save/Load visible file entry does not match its readback")
        row = f"entry-{identity}"
        if selected:
            row_box = bounds(image, (357, top - 2, 666, top + 18), SELECTED_FILL)
            measurement = "painted-highlight"
        else:
            row_box = union([icon, ink])
            measurement = "visible-content-union"
        group = [
            element(row, "option", label, row_box, measurement, "visible-file-entries", selected=selected),
            element(f"{row}-icon", "image", f"{label} icon", icon, "painted-icon", row),
            element(f"{row}-label", "text", label, ink, "glyph-pixels", row),
        ]
        if selected:
            selection_count += 1
            group.append(element("file-row-highlight", "selection-highlight", label, row_box,
                                 "painted-highlight", row, selected=True))
        records.append(group)
    expected_selection = "entry-file" if screen == "load" else "entry-parent"
    if selection_count != 1 or not any(group[0]["id"] == expected_selection and group[0]["selected"] for group in records):
        raise VisionError("Original Save/Load did not show the declared selected file entry")
    parent = element("visible-file-entries", "list", "Visible file entries",
                     union([group[0]["bounds"] for group in records]), "visible-row-union", "visible-outline")
    return [parent, *(row for group in records for row in group)]


def filename(image, checkpoint, ocr):
    field = bounds(image, (359, 473, 666, 498), {BLUE})
    # The caret is a one-pixel stroke that extends below the selection/fill.
    # Exclude its observed column so capture does not depend on blink phase.
    caret = [x for x in range(field[0] + 1, field[2] - 1) if image.getpixel((x, 493)) == BLUE]
    if len(caret) > 1:
        raise VisionError("Original filename has an ambiguous caret")
    right = caret[0] if caret else field[2] - 1
    records = [element("filename", "textbox", "Filename", field, "painted-frame", "visible-outline")]
    if checkpoint != "named-save":
        selection = bounds(image, (365, 479, right, 493), {BLUE})
        box = (selection[0], 481, selection[2], 492)
        color = NAVY
        records.append(element("filename-selection", "text-selection", "Filename selection", selection,
                               "painted-highlight", "filename", selected=True))
    else:
        box = (365, 481, right, 492)
        color = BLUE
    label = "Default Gaian filename" if checkpoint in ("save-dialog", "reopened-save") else text(
        image, box, color, ocr, compact=True)
    if checkpoint in ("named-save", "load-dialog") and label != persistence.FILE_NAME:
        raise VisionError("Original Save/Load filename does not match its observed file")
    records.append(element("filename-ink", "text", label, bounds(image, box, {color}), "glyph-pixels", "filename"))
    return records


def buttons(image, ocr, summary):
    if summary:
        rectangles = ((202, 456, 510, 482), (513, 456, 819, 482))
        glyphs = ((333, 461, 378, 478), (622, 461, 708, 478))
    else:
        rectangles = ((360, 500, 511, 526), (512, 500, 665, 526))
        glyphs = ((414, 505, 461, 521), (546, 505, 623, 521))
    result = []
    for button, ink, expected in zip(rectangles, glyphs, ("OK", "CANCEL"), strict=True):
        label = text(image, ink, BLACK, ocr)
        if label != expected:
            raise VisionError("Original Save/Load dialog button label differs")
        identity = label.lower()
        result.append(element(identity, "button", label, bounds(image, button, spatial.CONTROL_FILL),
                              "painted-control", "visible-outline"))
        result.append(element(f"{identity}-label", "text", label, bounds(image, ink, {BLACK}),
                              "glyph-pixels", identity))
    return result


def locate(image, before, checkpoint, ocr):
    if image.size != (1024, 768) or before.size != image.size:
        raise ProtocolError("Original Save/Load locations require the declared viewport")
    screen, _ = contract.CHECKPOINTS[checkpoint]
    summary = screen == "load-summary"
    if summary:
        search = (156, 237, 867, 566)
        title_box, title_frame, title_ink, title_palette = (
            (398, 261, 627, 282), (196, 256, 827, 285), BLUE, INNER_FRAME
        )
    else:
        search = (327, 131, 703, 565)
        title_box, title_frame, title_ink, title_palette = (
            (478, 162, 545, 178), (357, 158, 668, 182), TEAL, SELECTOR_TITLE_FRAME
        )
    window = shell(image, before, search)
    title = text(image, title_box, title_ink, ocr)
    expected = "DIFFICULTY LEVEL: CITIZEN" if summary else screen.upper()
    if title != expected:
        raise VisionError("Original Save/Load caption differs from its live checkpoint")
    records = [
        element("dialog", "dialog", title, window, "painted-composite-difference"),
        element("visible-outline", "frame", "Visible outline", outer_frame(image, window),
                "contiguous-visible-frame", "dialog"),
        element("title-panel", "panel", "Title panel", bounds(image, title_frame, {title_palette}),
                "painted-frame", "visible-outline"),
        element("caption", "caption", title, bounds(image, title_box, {title_ink}), "glyph-pixels", "title-panel"),
    ]
    if summary:
        records.append(element("portrait", "image", "Leader portrait", bounds(image, (196, 284, 335, 448), {(30, 53, 30)}),
                               "painted-frame", "visible-outline"))
        records.append(element("summary-info", "panel", "Loaded game details", bounds(image, (334, 285, 827, 337), {INNER_FRAME}),
                               "painted-frame", "visible-outline"))
        for identity, box in (("leader-and-faction", (448, 290, 698, 309)), ("mission-year", (492, 308, 666, 329))):
            records.append(element(identity, "text", text(image, box, BLUE, ocr), bounds(image, box, {BLUE}),
                                   "glyph-pixels", "summary-info"))
    else:
        records.extend(file_entries(image, screen, ocr))
        records.extend(filename(image, checkpoint, ocr))
    records.extend(buttons(image, ocr, summary))
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    case, = load_request()["cases"]
    source_case = contract.validate_case(case)
    first_fingerprint = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="save-load-locations-", dir=args.artifacts))
    print(f"Private original Save/Load location captures: {root}", file=sys.stderr, flush=True)
    reference = persistence.reference
    observer = reference.base.FactionVision()
    vision = reference.transport.base.ContextVision()
    driver = None
    try:
        driver = reference.transport.base.ContextDriver(args.assets, args.wine, root)
        trace = {point["id"]: point["state"] for point in persistence.capture(
            driver, observer, vision, source_case, root)["checkpoints"]}
        checkpoints = []
        for name, (screen, before) in contract.CHECKPOINTS.items():
            actual = trace[name]["persistence"]
            if actual["screen"] != screen:
                raise ProtocolError("Original Save/Load location checkpoint does not match its screen")
            with vision.Image.open(root / f"{name}.png") as frame, vision.Image.open(root / f"{before}.png") as prior:
                locations = locate(frame.convert("RGB"), prior.convert("RGB"), name, vision.vision)
            checkpoints.append({"checkpoint": name, "screen": screen, "save_present": actual["save_present"],
                                "locations": locations})
        result = {"checkpoints": checkpoints}
        contract.validate_output(result)
        if fingerprint() != first_fingerprint:
            raise ProtocolError("Original Save/Load location recorder changed during recording")
        (root / "measured-locations.json").write_text(json.dumps(result, indent=2) + "\n")
        write_response(dict(
            driver.metadata,
            adapter_sha256=first_fingerprint,
            contract=contract.ALGORITHM,
            ocr_version=vision.vision.version,
            ocr_model_sha256=vision.vision.model_sha256,
        ), [{"id": case["id"], "status": "ok", "output": result}])
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Save/Load locations failed: {error}", file=sys.stderr)
        raise SystemExit(1)
