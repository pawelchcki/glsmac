#!/usr/bin/env python3
"""Trace painted original classic Design Workshop, its tour offer and Weapon picker."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_custom_rules_locations_original as rules
from ui import classic_faction_identity_locations_original as faction
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import drivers, map_hud_locations_original as hud, spatial, vision
from ui import save_load_locations_original as paint


CASES = Path(__file__).with_name("cases") / "classic-workshop-locations.json"
FRAME = {(35, 59, 34), (49, 78, 44), spatial.FRAME_GREEN}
TEXT = (120, 164, 212)
LIGHT = (176, 212, 235)
DARK_TEXT = (53, 61, 115)
ROSTER_TEXT = (77, 156, 176)
BLUE_ART = (17, 50, 79)
FILL = {(0, 0, 0), (13, 23, 36), (12, 12, 16), (11, 18, 24)}
HIGHLIGHT = {(14, 34, 67), (27, 33, 31)}
BUTTON = {(103, 91, 181), (28, 80, 99)}
TOUR_INK = {(92, 124, 188), (132, 192, 200)}
TOUR_POINTER = {(116, 192, 160)}
PREVIEW_ORBIT = {(26, 47, 27), (30, 53, 30)}
ROSTER = ("EMPTY SLOT #63", "EMPTY SLOT #64", "* COLONY", "* FORMERS", "* SCOUT",
          "EMPTY SLOT #1", "EMPTY SLOT #2", "EMPTY SLOT #3", "EMPTY SLOT #4", "EMPTY SLOT #5")
PRESETS = (("GARRISON", "AIR ASSAULT"), ("INFANTRY", "AIR DEFENSE"), ("ARTILLERY", "CHOPPER"),
           ("TANK", "MISSILE"), ("SCOUT", "BUSTER"), ("NAVAL", "PARADROP"), ("TRANSPORT", "AMPHIBIOUS"))
ACTIONS = (
    ("apply", "APPLY", (241, 488, 350, 512)),
    ("retire", "RETIRE", (674, 488, 782, 512)),
    ("done", "DONE", (241, 513, 350, 537)),
    ("rename", "RENAME", (350, 513, 459, 537)),
    ("obsolete", "OBSOLETE", (458, 513, 566, 537)),
    ("upgrade", "UPGRADE", (566, 513, 674, 537)),
    ("cancel", "CANCEL", (674, 513, 782, 537)),
)


class Painter:
    """Collect actual palette or silhouette bounds under named parents."""

    def __init__(self, image, ocr):
        self.image = image
        self.ocr = ocr
        self.elements = []

    def add(self, identity, role, label, box, pixels, measurement, parent=None, **fields):
        try:
            bounds = paint.bounds(self.image, box, pixels)
        except vision.VisionError as error:
            raise vision.VisionError(f"Classic Workshop {identity}: {error}") from error
        self.elements.append(paint.element(identity, role, label, bounds, measurement, parent, **fields))

    def glyph(self, identity, label, box, color, parent, verify=False, **fields):
        if verify:
            observed = paint.text(self.image, box, color, self.ocr, compact=True)
            if observed != label.replace(" ", ""):
                raise vision.VisionError(f"Original classic Workshop {identity} read {observed!r}, expected {label!r}")
        self.add(identity, "text", label, box, {color}, "glyph-pixels", parent, **fields)

    def button(self, identity, label, box, parent, verify=False):
        self.add(identity, "button", label, box, BUTTON, "painted-control", parent)
        left, top, right, bottom = box
        self.glyph(f"{identity}-label", label, (left + 4, top + 4, right - 4, bottom - 3),
                   (0, 0, 0), identity, verify)

    def panel(self, identity, label, box, parent=None, **fields):
        self.add(identity, "panel", label, box, FRAME, "painted-frame", parent, **fields)

    def art(self, identity, label, box, parent):
        colors = self.image.crop(box).getcolors(256)
        if colors is None:
            raise vision.VisionError(f"Classic Workshop {identity} has no indexed sprite palette")
        foreground = {color for _, color in colors} - FILL - HIGHLIGHT - FRAME - {TEXT, LIGHT, ROSTER_TEXT}
        self.add(identity, "image", label, box, foreground, "painted-icon", parent)


def draw_footer(p, tutorial):
    p.panel("presets", "Vehicle presets", (776, 564, 1023, 768))
    p.glyph("presets-title", "VEHICLE PRESETS", (811, 577, 989, 595), DARK_TEXT, "presets")
    for row, labels in enumerate(PRESETS):
        for col, label in enumerate(labels):
            x, y = 784 + 115 * col, 597 + 23 * row
            p.button(f"preset-{row}-{col}", label, (x, y, x + 114, y + 23), "presets")

    if tutorial:
        p.panel("footer-visible", "Visible Workshop information pane", (644, 575, 766, 684),
                clipped=True, clip_reason="Tour offer")
        p.glyph("footer-status-remaining", None, (644, 648, 704, 674), TEXT,
                "footer-visible", clipped=True)
        p.panel("roster-visible", "Visible design roster", (644, 699, 766, 763), clipped=True,
                clip_reason="Tour offer")
    else:
        p.panel("context", "Empty Workshop information pane", (2, 564, 246, 701))
        p.panel("footer", "Workshop status", (257, 572, 766, 687))
        p.glyph("title", "DESIGN WORKSHOP", (390, 583, 632, 613), TEXT, "footer", verify=True)
        p.glyph("status", "DESIGNING NEW UNIT (SLOT #1)", (360, 645, 671, 675), TEXT, "footer")
        p.panel("roster", "Design roster", (3, 701, 766, 763))
        p.add("roster-left", "button", "Show earlier roster slots", (9, 709, 27, 755),
              {DARK_TEXT, BLUE_ART}, "painted-icon", "roster")

    roster_parent = "roster-visible" if tutorial else "roster"
    p.add("roster-right", "button", "Show later roster slots", (746, 709, 762, 755),
          {DARK_TEXT, BLUE_ART}, "painted-icon", roster_parent)
    for column, label in enumerate(ROSTER):
        if tutorial and column < 8:
            continue
        x = 26 + 72 * column
        clipped = tutorial and column == 8
        left = 644 if clipped else x
        identity = f"roster-{column}"
        p.add(identity, "option", None if clipped else label, (left, 705, x + 72, 757), FRAME,
              "visible-painted-frame" if clipped else "painted-frame", roster_parent,
              selected=p.image.getpixel((x + 55, 711)) in HIGHLIGHT, clipped=clipped)
        p.glyph(f"{identity}-name", None if clipped else label, (max(x + 3, left), 708, x + 71, 729),
                ROSTER_TEXT, identity, clipped=clipped)
        if column in (2, 3, 4):
            value = "1-1-1" if column == 4 else "0-1-1"
            # The stock card miniature is static over the observed route.
            p.art(f"{identity}-icon", label, (x + 7, 719, x + 70, 744), identity)
            p.glyph(f"{identity}-value", value, (x + 3, 742, x + 70, 754), ROSTER_TEXT, identity)


def draw_tour(p):
    p.add("tour", "dialog", "Workshop guided tour offer", (4, 574, 644, 764), FRAME,
          "painted-frame")
    p.panel("tour-message", "Workshop tour message", (17, 588, 633, 723), "tour")
    for index, (top, bottom) in enumerate(((594, 610), (612, 630), (632, 651), (653, 670), (692, 711)), 1):
        p.add(f"tour-line-{index}", "text", None, (22, top, 631, bottom), TOUR_INK,
              "glyph-pixels", "tour-message")
    p.button("tour-start", "TOUR", (22, 724, 322, 748), "tour", verify=True)
    p.button("tour-continue", "CONTINUE", (325, 724, 626, 748), "tour", verify=True)
    p.add("tour-leader", "indicator", "Tour pointer line", (311, 327, 535, 573),
          TOUR_POINTER, "painted-indicator")


def body(p, picker):
    bottom = 547 if picker else 538
    p.panel("body", "Weapon picker" if picker else "Design Workshop controls",
            (238, 167, 786, bottom))


def card(p, identity, title, x, y, title_lines, lines):
    p.panel(identity, title, (x, y, x + 107, y + 92), "body")
    for index, label in enumerate(title_lines):
        top = y + 3 + index * 14
        p.glyph(f"{identity}-title-{index}", label, (x + 5, top, x + 102, top + 14), TEXT, identity)
    for part, label, top, bottom, color in lines:
        p.glyph(f"{identity}-{part}", label, (x + 3, y + top, x + 104, y + bottom), color, identity)


def draw_draft(p, colony):
    name, cost = ("COLONY POD", 30) if colony else ("SCOUT INFANTRY", 10)
    body(p, False)
    p.panel("preview", "Draft preview", (348, 170, 674, 488), "body")
    p.add("preview-orbit", "image", "Preview orbit", (350, 174, 670, 488), PREVIEW_ORBIT,
          "painted-indicator", "preview")
    p.glyph("draft-name", name, (422, 200, 598, 225), TEXT, "preview", verify=True)
    p.glyph("draft-quote", f"COST: {cost}", (473, 223, 550, 243), TEXT, "preview", verify=True)
    p.glyph("prototype-status", "PROTOTYPE COMPLETE", (433, 242, 594, 256), TEXT, "preview")
    p.glyph("preview-stats", "0-1-1" if colony else "1-1-1", (479, 420, 538, 443), TEXT, "preview")
    for index, label in enumerate(("DATA", "E: 10" if colony else "W: 1", "A: 1", "C: 1", "R: 1", "SP1: -", "SP2: -")):
        y = 270 + index * 15
        p.glyph(f"draft-data-{index}", label, (373, y, 418, y + 15), TEXT, "preview")
    card(p, "chassis", "Chassis", 242, 172, ["CHASSIS"], (
        ("name", "INFANTRY", 63, 76, LIGHT), ("value", "LAND 1", 76, 88, TEXT)))
    card(p, "weapon", "Weapon or equipment", 242, 266, ["EQUIPMENT" if colony else "WEAPON"], (
        ("name", "COLONY MODULE" if colony else "HAND WEAPONS", 65, 78, LIGHT),
        ("value", "EQUIPMENT 10" if colony else "WEAPON 1", 78, 89, TEXT)))
    p.art("weapon-icon", "Colony Module" if colony else "Hand Weapons", (248, 282, 342, 354), "weapon")
    card(p, "armor", "Shielding", 242, 360, ["SHIELDING"], (
        ("name", "NONE", 64, 77, LIGHT), ("value", "LEVEL 1", 77, 89, TEXT)))
    card(p, "reactor", "Reactor", 674, 172, ["REACTOR"], (
        ("name", "FISSION PLANT", 62, 75, LIGHT), ("value", "POWER 1", 75, 88, TEXT)))
    p.art("reactor-icon", "Fission Plant", (680, 190, 774, 234), "reactor")
    card(p, "ability-1", "Special Ability 1", 674, 266, ["SPECIAL", "ABILITY 1"], (
        ("name", "NONE", 53, 69, TEXT),))
    card(p, "ability-2", "Special Ability 2", 674, 360, ["SPECIAL", "ABILITY 2"], (
        ("name", "NONE", 53, 69, TEXT),))
    for identity, caption, box in ACTIONS:
        p.button(identity, caption, box, "body")
    return {"name": name, "cost_minerals": cost}


def picker_art(p, identity, crop, label, available):
    if available:
        p.art(f"{identity}-image", label, crop, identity)
    else:
        p.add(f"{identity}-image", "image", label, crop, {BLUE_ART}, "painted-icon", identity)


def draw_weapon(p, expected_focus):
    body(p, True)
    options = {
        (0, 0): ("HAND WEAPONS", "WEAPON", "1"),
        (2, 4): ("COLONY MODULE", "EQUIPMENT", "10"),
        (3, 0): ("TERRAFORMING UNIT", "EQUIPMENT", "6"),
    }
    highlights = []
    for row in range(4):
        for col in range(5):
            x, y = 242 + 108 * col, 172 + 94 * row
            identity = f"weapon-{row}-{col}"
            option = options.get((row, col))
            title_region = (x + 4, y + 2, x + 102, y + 24)
            visible_label = any(pixel == LIGHT for pixel in p.image.crop(title_region).getdata())
            if visible_label != bool(option):
                raise vision.VisionError(f"Original classic Weapon picker label occupancy changed at {identity}")
            highlighted = p.image.getpixel((x + 9, y + 16)) in HIGHLIGHT
            if highlighted:
                highlights.append(identity)
            p.add(identity, "option", option[0] if option else None, (x, y, x + 107, y + 92),
                  FRAME, "painted-frame", "body", highlighted=highlighted,
                  visible_label=visible_label)
            if option:
                label, field, value = option
                if row == 3:
                    for line, (word, top) in enumerate(zip(label.split(), (3, 14), strict=True)):
                        p.glyph(f"{identity}-name-{line}", word, (x + 4, y + top, x + 102, y + top + 10),
                                LIGHT, identity)
                else:
                    p.glyph(f"{identity}-name", label, (x + 4, y + 2, x + 102, y + 15), LIGHT, identity)
                p.glyph(f"{identity}-type", field, (x + 2, y + 74, x + 75, y + 92), TEXT, identity)
                p.glyph(f"{identity}-value", value, (x + 75, y + 74, x + 104, y + 92), TEXT, identity)
            picker_art(p, identity, (x + 6, y + (23 if row == 3 and option else 3),
                                     x + 102, y + (74 if option else 89)), option[0] if option else None, bool(option))
    if highlights != [expected_focus]:
        raise vision.VisionError(f"Original classic Weapon picker highlight was {highlights}")


def read_workshop(image, ocr, screen):
    p = Painter(image, ocr)
    draft = None
    if screen in ("weapons", "weapons-hover"):
        draw_weapon(p, "weapon-2-4" if screen == "weapons-hover" else "weapon-0-0")
    else:
        draft = draw_draft(p, screen == "colony")
    draw_footer(p, screen == "tour")
    if screen == "tour":
        draw_tour(p)
    return {"elements": p.elements, "draft": draft}


def action(driver, command):
    if isinstance(command, list) and command[0] != "move":
        driver.click(*command)
    elif isinstance(command, list):
        subprocess.run(["xdotool", "mousemove", *map(str, command[1:])], env=driver.env, check=True, timeout=10)
    elif command == "u":
        subprocess.run(["xdotool", "keydown", "--clearmodifiers", "u", "sleep", ".18", "keyup", "u"],
                       env=driver.env, check=True, timeout=10)
    else:
        driver.key(command)


def capture(driver, ocr, artifacts, steps):
    prefix = landing.capture(driver, ocr, artifacts, paint, hud)
    original_map = prefix["trace"][-1]["locations"]
    trace = []
    for step in steps:
        action(driver, step["input"])
        screen = step["screen"]
        if screen == "map":
            def read(image):
                return landing.read_map(image, ocr, paint, hud)
        else:
            def read(image):
                return read_workshop(image, ocr, screen)
        locations = landing.settled(driver, ocr, artifacts / f"{step['id']}.png", read)
        if screen == "map" and locations != original_map:
            raise ProtocolError("Visible classic Scout or map pane geometry changed during the recorded route")
        trace.append({**step, "locations": locations})
    return {"prefix": prefix, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Workshop location input")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private classic Workshop captures: {artifacts}", file=sys.stderr, flush=True)
    modules = (classic, drivers, landing, rules, faction, hud, paint, spatial, vision)
    sources = (Path(__file__), *(Path(module.__file__) for module in modules))
    fingerprint = hashlib.sha256(b"".join(source.read_bytes() for source in sources)).hexdigest()
    ocr = vision.MenuVision()
    try:
        driver = classic.ClassicDriver(args.assets, args.wine, artifacts)
        try:
            output = capture(driver, ocr, artifacts, case["input"]["steps"])
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint, observation="painted-only",
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    finally:
        ocr.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
