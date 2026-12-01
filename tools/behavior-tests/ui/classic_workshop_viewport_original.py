#!/usr/bin/env python3
"""Record original Classic Workshop controls and map return at 800×600."""

import argparse
from hashlib import sha256
from pathlib import Path
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_menu_viewport_original as small
from ui import classic_workshop_locations_original as workshop


CASES = Path(__file__).with_name("cases") / "classic-workshop-viewport.json"
BODY_X, BODY_Y = 112, 168
ROSTER_WIDTH = 49


def viewport_box(box):
    left, top, right, bottom = box
    return left - BODY_X, top - BODY_Y, right - BODY_X, bottom - BODY_Y


class BodyFrame:
    """Expose the old body reader's search grid over unscaled original pixels."""

    def __init__(self, image):
        self.image = image
        self.pixels = image.load()
        self.width = image.width + BODY_X
        self.height = image.height + BODY_Y

    def crop(self, box):
        left, top, right, bottom = viewport_box(box)
        if not (0 <= left < right <= self.image.width and 0 <= top < bottom <= self.image.height):
            raise workshop.vision.VisionError("Classic body crop lies outside the original viewport")
        return self.image.crop((left, top, right, bottom))

    def load(self):
        return self

    def getpixel(self, point):
        x, y = point[0] - BODY_X, point[1] - BODY_Y
        if 0 <= x < self.image.width and 0 <= y < self.image.height:
            return self.pixels[x, y]
        return None

    __getitem__ = getpixel


def read_body(image, ocr, view):
    reader = workshop.Painter(BodyFrame(image), ocr)
    if view in ("weapons", "weapons-hover"):
        workshop.draw_weapon(reader, "weapon-2-4" if view == "weapons-hover" else "weapon-0-0")
        draft = None
    else:
        draft = workshop.draw_draft(reader, view == "colony")
    for element in reader.elements:
        element["bounds"] = list(viewport_box(element["bounds"]))
    return reader.elements, draft


def read_roster(reader, tutorial):
    if tutorial:
        panel = "roster-visible"
        reader.panel(panel, "Visible design roster", (442, 531, 545, 596), clipped=True)
    else:
        panel = "roster"
        reader.panel(panel, "Design roster", (3, 530, 545, 596))
        reader.add("roster-left", "button", "Show earlier roster slots", (9, 541, 27, 587),
                   {workshop.DARK_TEXT, workshop.BLUE_ART}, "painted-icon", panel)
    reader.add("roster-right", "button", "Show later roster slots", (517, 541, 542, 587),
               {workshop.DARK_TEXT, workshop.BLUE_ART}, "painted-icon", panel)
    for column, label in enumerate(workshop.ROSTER):
        x = 26 + column * ROSTER_WIDTH
        if tutorial and column < 8:
            continue
        left = max(x, 442) if tutorial else x
        clipped = left > x
        identity = f"roster-{column}"
        reader.add(identity, "option", label, (left, 537, x + ROSTER_WIDTH, 589), workshop.FRAME,
                   "visible-painted-frame" if clipped else "painted-frame", panel,
                   selected=reader.image.getpixel((x + 32, 541)) in workshop.HIGHLIGHT, clipped=clipped)
        reader.glyph(f"{identity}-name", None, (max(x + 2, left), 539, x + 48, 561),
                     workshop.ROSTER_TEXT, identity, clipped=clipped)
        if column in (2, 3, 4):
            reader.art(f"{identity}-icon", label, (x + 3, 550, x + 47, 577), identity)
            reader.glyph(f"{identity}-value", None, (x + 2, 575, x + 48, 585), workshop.ROSTER_TEXT, identity)


def read_footer(reader, tutorial):
    reader.panel("presets", "Vehicle presets", (552, 396, 800, 600))
    reader.glyph("presets-title", "VEHICLE PRESETS", (561, 409, 789, 428), workshop.DARK_TEXT, "presets",
                 verify=True)
    for row, labels in enumerate(workshop.PRESETS):
        for column, label in enumerate(labels):
            x, y = 561 + 115 * column, 429 + 23 * row
            reader.button(f"preset-{row}-{column}", label, (x, y, x + 114, y + 23), "presets")
    if tutorial:
        reader.panel("footer-visible", "Visible Workshop information pane", (442, 398, 545, 518),
                     clipped=True)
        reader.glyph("footer-status-remaining", None, (442, 478, 541, 506), workshop.TEXT, "footer-visible",
                     clipped=True)
    else:
        reader.panel("context", "Empty Workshop information pane", (2, 394, 246, 534))
        reader.panel("footer", "Workshop status", (256, 396, 545, 519))
        reader.glyph("title", "DESIGN WORKSHOP", (266, 413, 534, 448), workshop.TEXT, "footer", verify=True)
        reader.glyph("status", None, (267, 476, 535, 507), workshop.TEXT, "footer")
    read_roster(reader, tutorial)


def read_workshop_tour(reader):
    reader.add("tour", "dialog", "Workshop guided tour offer", (6, 391, 442, 588), workshop.FRAME, "painted-frame")
    reader.panel("tour-message", "Workshop tour message", (18, 405, 432, 554), "tour")
    reader.add("tour-message-glyphs", "text", None, (23, 415, 426, 550), workshop.TOUR_INK, "glyph-pixels", "tour-message")
    reader.button("tour-start", "TOUR", (22, 557, 224, 578), "tour")
    reader.button("tour-continue", "CONTINUE", (224, 557, 426, 578), "tour")
    reader.add("tour-leader", "indicator", "Tour pointer line", (120, 150, 530, 390),
               workshop.TOUR_POINTER, "painted-indicator")


def read_workshop(image, ocr, view):
    body, draft = read_body(image, ocr, view)
    reader = workshop.Painter(image, ocr)
    tutorial = view == "tour"
    read_footer(reader, tutorial)
    if tutorial:
        read_workshop_tour(reader)
    return {"draft": draft, "elements": [*body, *reader.elements]}


def read_map(image, ocr, year):
    reader = workshop.Painter(image, ocr)
    for identity, label, box in (
        ("menu", "MENU", (22, 359, 108, 379)),
        ("commlink", "COMMLINK", (684, 360, 791, 381)),
        ("turn", "TURN COMPLETE", (606, 403, 783, 424)),
    ):
        reader.glyph(identity, label, box, workshop.hud.ORANGE_TEXT, None, verify=True)
    reader.glyph("year", f"MISSION YEAR {year}", (565, 558, 680, 577), workshop.hud.TEAL_TEXT, None, verify=True)
    return {"elements": reader.elements}


def read_heading(image, ocr, label, box):
    reader = workshop.Painter(image, ocr)
    reader.glyph("heading", label, box, workshop.rules.BLUE_TEXT, None, verify=True)
    return {"elements": reader.elements}


def read_first_base(image, ocr):
    reader = workshop.Painter(image, ocr)
    parent = "first-base-name"
    reader.add(parent, "dialog", "First base name", (225, 84, 575, 388),
               {workshop.spatial.FRAME_GREEN}, "painted-frame")
    reader.glyph("base-name-title", "ENTER A NAME FOR YOUR FIRST BASE.", (230, 89, 570, 113),
                 workshop.rules.BLUE_TEXT, parent, verify=True)
    reader.glyph("base-name-prompt", "NAME:", (238, 120, 300, 152), workshop.TEXT, parent, verify=True)
    reader.add("base-name-selection", "field", "Selected first base name", (282, 119, 385, 151),
               {(100, 81, 63)}, "painted-selection", parent, selected=True)
    reader.glyph("base-name-default", "GAIA'S LANDING", (288, 127, 373, 141),
                 workshop.rules.BLACK, "base-name-selection", verify=True)
    reader.add("base-name-confirm", "button", "OK", (235, 155, 562, 182), workshop.BUTTON,
               "painted-control", parent)
    reader.glyph("base-name-confirm-label", "OK", (350, 159, 449, 177), workshop.rules.BLACK,
                 "base-name-confirm", verify=True)
    return {"elements": reader.elements}


def read_first_tour(image, ocr):
    reader = workshop.Painter(image, ocr)
    reader.button("first-tour-start", "TOUR", (22, 557, 173, 578), None)
    reader.button("first-tour-close", "CLOSE", (173, 557, 325, 578), None)
    text = workshop.paint.text(image, (223, 560, 274, 574), workshop.rules.BLACK, ocr)
    if text != "CLOSE":
        raise workshop.vision.VisionError("Original Classic first-tour Close is not visible")
    reader.add("first-tour-message", "text", None, (26, 375, 324, 555), workshop.TOUR_INK, "glyph-pixels")
    return {"elements": reader.elements}


def read_standard_rules(image, ocr):
    reader = workshop.Painter(image, ocr)
    for i, (center, label) in enumerate(zip(workshop.rules.CENTERS[-3:], workshop.rules.RULE_LABELS, strict=True)):
        y = center - BODY_Y
        selected = i == 0
        reader.glyph(f"rule-{i}", label, (455, y - 10, 760, y + 12),
                     small.classic.ACTIVE if selected else small.classic.INACTIVE, None, verify=True,
                     selected=selected)
    return {"elements": reader.elements}


def settle(driver, ocr, frame, read):
    deadline = time.monotonic() + 45
    previous, last = None, None
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            with ocr.Image.open(frame) as source:
                if source.size != small.SIZE:
                    raise ProtocolError(f"Expected Classic 800×600 viewport, got {source.size}")
                locations = read(source.convert("RGB"))
            if locations == previous:
                return {"space": workshop.spatial.VIEWPORT_SPACE, "size": list(small.SIZE), **locations}
            previous = locations
        except workshop.vision.VisionError as error:
            last, previous = error, None
        time.sleep(.2)
    raise ProtocolError(f"Original Classic 800px Workshop did not settle at {frame.stem}: {last}")


def launch(driver, ocr, folder):
    small.start(driver)
    prefix = []
    for phase, key, centers, first, selected in workshop.rules.SETUP:
        if key:
            driver.key(key)
        location = small.settled(driver, ocr, folder / f"{phase}.png", centers, first, selected)
        prefix.append({"id": phase, "locations": location})
    for phase, command, reader in (
        ("standard-rules", "Enter", lambda image: read_standard_rules(image, ocr)),
        ("faction", "Enter", lambda image: read_heading(image, ocr, "CHOOSE A FACTION", (370, 389, 740, 404))),
        ("identity", "Enter", lambda image: read_heading(image, ocr, "ENTER YOUR NAME", (330, 496, 700, 513))),
        ("planetfall", "Enter", lambda image: read_heading(image, ocr, "PLANETFALL!", (240, 404, 700, 420))),
        ("first-base-name", "Enter", lambda image: read_first_base(image, ocr)),
        ("first-tour", "Enter", lambda image: read_first_tour(image, ocr)),
        ("first-tour-closed", [250, 568], lambda image: read_map(image, ocr, 2101)),
    ):
        workshop.action(driver, command)
        location = settle(driver, ocr, folder / f"{phase}.png", reader)
        prefix.append({"id": phase, "locations": location})
    return prefix


def capture(args, folder, steps):
    ocr = workshop.vision.MenuVision()
    try:
        driver = small.classic_800(args.assets, args.wine, folder)
        try:
            prefix = launch(driver, ocr, folder)
            trace = []
            for step in steps:
                phase, view = step["id"], step["view"]
                workshop.action(driver, step["action"])

                def read(image):
                    return read_map(image, ocr, 2101) if view == "map" else read_workshop(image, ocr, view)

                locations = settle(driver, ocr, folder / f"{phase}.png", read)
                trace.append({"id": phase, "locations": locations})
            metadata = dict(driver.metadata, ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
            return metadata, {"space": workshop.spatial.VIEWPORT_SPACE, "size": list(small.SIZE),
                              "prefix": prefix, "trace": trace}
        finally:
            driver.close()
    finally:
        ocr.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic 800px Workshop case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-workshop-800-", dir=args.artifacts))
    metadata, result = capture(args, folder, case["input"]["steps"])
    modules = (small, small.classic, workshop, workshop.rules, workshop.drivers, workshop.spatial, workshop.vision)
    sources = (Path(__file__), CASES, *(Path(module.__file__) for module in modules))
    digest = sha256(b"".join(source.read_bytes() for source in sources)).hexdigest()
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=digest),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
