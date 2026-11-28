#!/usr/bin/env python3
"""Capture applying an existing classic Workshop recipe from city production."""

import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_production_locations_original as city
from ui import classic_workshop_locations_original as workshop
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui import vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-workshop-stock-apply.json"
LANDING = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
RECIPES = {
    "formers": {"name": "FORMERS", "cost_minerals": 20, "module": "TERRAFORMING UNIT", "equipment": 6},
    "colony": {"name": "COLONY POD", "cost_minerals": 30, "module": "COLONY MODULE", "equipment": 10},
}
ROSTER_STOCK = ("* COLONY", "* FORMERS", "* SCOUT")
PROGRESS = {(231, 235, 231), (176, 212, 235), (120, 164, 212), (92, 124, 188)}


def footer(p, first_empty, status, tour):
    p.panel("presets", "Vehicle presets", (776, 564, 1023, 768))
    p.glyph("presets-title", "VEHICLE PRESETS", (811, 577, 989, 595), workshop.DARK_TEXT, "presets")
    for row, labels in enumerate(workshop.PRESETS):
        for column, label in enumerate(labels):
            x, y = 784 + 115 * column, 597 + 23 * row
            p.button(f"preset-{row}-{column}", label, (x, y, x + 114, y + 23), "presets")
    if tour:
        p.panel("footer", "Visible Workshop information pane", (644, 575, 766, 684), clipped=True)
        p.panel("roster", "Visible design roster", (644, 699, 766, 763), clipped=True)
    else:
        p.panel("context", "Empty Workshop information pane", (2, 564, 246, 701))
        p.panel("footer", "Workshop status", (257, 572, 766, 687))
        p.glyph("title", "DESIGN WORKSHOP", (390, 583, 632, 613), workshop.TEXT, "footer", verify=True)
        p.glyph("status", status, (360, 645, 671, 675), workshop.TEXT, "footer", verify=True)
        p.panel("roster", "Design roster", (3, 701, 766, 763))
        p.add("roster-left", "button", "Show earlier roster slots", (9, 709, 27, 755),
              {workshop.DARK_TEXT, workshop.BLUE_ART}, "painted-icon", "roster")
    p.add("roster-right", "button", "Show later roster slots", (746, 709, 762, 755),
          {workshop.DARK_TEXT, workshop.BLUE_ART}, "painted-icon", "roster")
    empty_before = [f"EMPTY SLOT #{index}" for index in range(first_empty, 65)]
    empty_after = [f"EMPTY SLOT #{index}" for index in range(1, 11 - len(empty_before) - len(ROSTER_STOCK))]
    labels = [*empty_before, *ROSTER_STOCK, *empty_after]
    selected = []
    for column, label in enumerate(labels):
        if tour and column < 8:
            continue
        x = 26 + 72 * column
        identity = f"roster-{column}"
        clipped = tour and column == 8
        left = 644 if clipped else x
        highlighted = p.image.getpixel((x + 55, 711)) in workshop.HIGHLIGHT
        if highlighted:
            read_label = paint.text(p.image, (x + 3, 708, x + 69, 720), workshop.ROSTER_TEXT, p.ocr)
            if read_label != label:
                raise vision.VisionError(f"Original classic Workshop highlighted {read_label!r}, expected {label!r}")
            selected.append(read_label)
        p.add(identity, "option", None if clipped else label, (left, 705, x + 72, 757), workshop.FRAME,
              "visible-painted-frame" if clipped else "painted-frame", "roster",
              selected=highlighted, clipped=clipped)
        p.glyph(f"{identity}-name", None if clipped else label, (max(x + 3, left), 708, x + 71, 729),
                workshop.ROSTER_TEXT, identity, clipped=clipped)
        if label in ROSTER_STOCK:
            p.art(f"{identity}-icon", label, (x + 7, 719, x + 70, 744), identity)
            p.glyph(f"{identity}-value", "1-1-1" if label == "* SCOUT" else "0-1-1",
                    (x + 3, 742, x + 70, 754), workshop.ROSTER_TEXT, identity)
    return selected


def draft_view(p, recipe):
    workshop.body(p, False)
    p.panel("preview", "Draft preview", (348, 170, 674, 488), "body")
    p.add("preview-orbit", "image", "Preview orbit", (350, 174, 670, 488), workshop.PREVIEW_ORBIT,
          "painted-indicator", "preview")
    p.glyph("draft-name", recipe["name"], (422, 200, 598, 224), workshop.TEXT, "preview", verify=True)
    p.glyph("draft-quote", f"COST: {recipe['cost_minerals']}", (473, 223, 550, 243), workshop.TEXT,
            "preview", verify=True)
    if any(pixel == workshop.TEXT for pixel in p.image.crop((433, 242, 594, 256)).getdata()):
        raise vision.VisionError("Original basic recipe unexpectedly shows a prototype banner")
    p.glyph("preview-stats", "0-1-1", (479, 420, 538, 443), workshop.TEXT, "preview")
    for index, label in enumerate(("DATA", f"E: {recipe['equipment']}", "A: 1", "C: 1", "R: 1", "SP1: -", "SP2: -")):
        y = 270 + index * 15
        p.glyph(f"draft-data-{index}", label, (373, y, 418, y + 15), workshop.TEXT, "preview")
    standard = (
        ("chassis", "Chassis", 242, 172, ["CHASSIS"], (
            ("name", "INFANTRY", 63, 76, workshop.LIGHT), ("value", "LAND 1", 76, 88, workshop.TEXT))),
        ("armor", "Shielding", 242, 360, ["SHIELDING"], (
            ("name", "NONE", 64, 77, workshop.LIGHT), ("value", "LEVEL 1", 77, 89, workshop.TEXT))),
        ("reactor", "Reactor", 674, 172, ["REACTOR"], (
            ("name", "FISSION PLANT", 62, 75, workshop.LIGHT), ("value", "POWER 1", 75, 88, workshop.TEXT))),
        ("ability-1", "Special Ability 1", 674, 266, ["SPECIAL", "ABILITY 1"], (
            ("name", "NONE", 53, 69, workshop.TEXT),)),
        ("ability-2", "Special Ability 2", 674, 360, ["SPECIAL", "ABILITY 2"], (
            ("name", "NONE", 53, 69, workshop.TEXT),)),
    )
    for definition in standard:
        workshop.card(p, *definition)
    p.art("reactor-icon", "Fission Plant", (680, 190, 774, 234), "reactor")
    names = (
        (("name-1", "TERRAFORMING", 54, 66, workshop.LIGHT), ("name-2", "UNIT", 66, 78, workshop.LIGHT))
        if recipe["module"] == "TERRAFORMING UNIT"
        else (("name", "COLONY MODULE", 65, 78, workshop.LIGHT),)
    )
    workshop.card(p, "weapon", "Weapon or equipment", 242, 266, ["EQUIPMENT"], (
        *names, ("value", f"EQUIPMENT {recipe['equipment']}", 78, 89, workshop.TEXT)))
    p.art("weapon-icon", recipe["module"], (248, 282, 342, 354), "weapon")
    for identity, label, bounds in workshop.ACTIONS:
        p.button(identity, label, bounds, "body")


def workshop_view(image, ocr, screen):
    p = workshop.Painter(image, ocr)
    tour = screen == "workshop-tour"
    editing = screen == "colony-draft"
    matched = screen == "colony-basic"
    recipe = None
    if screen == "equipment":
        workshop.draw_weapon(p, "weapon-3-0")
    else:
        recipe = RECIPES["colony" if editing or matched else "formers"]
        draft_view(p, recipe)
    status = "NEW DESIGN BASED ON OLD" if editing else "EXAMINING BASIC UNIT"
    selected = footer(p, 60 if matched else 61, status, tour)
    expected = [] if tour else ["* COLONY" if matched else "* FORMERS"]
    if selected != expected:
        raise vision.VisionError(f"Original classic Workshop roster selected {selected!r}, expected {expected!r}")
    if tour:
        workshop.draw_tour(p)
    return {"view": screen, "elements": p.elements, "recipe": recipe, "selected_roster": selected,
            "status": None if tour else status}


def city_button(p, identity, label, box, parent=None):
    p.add(identity, "button", label, box, workshop.BUTTON, "painted-control", parent)
    left, top, right, bottom = p.elements[-1]["bounds"]
    p.glyph(f"{identity}-label", label, (left + 3, top + 3, right - 3, bottom - 2),
            (0, 0, 0), identity, verify=True)


def city_view(image, ocr, project):
    p = workshop.Painter(image, ocr)
    title = city.glyph(image, ocr, (396, 585, 633, 618), city.city.TITLE, city.BASE_NAME)
    p.panel("project-pane", "Current project", (4, 567, 136, 762))
    p.glyph("project", project, (20, 640, 128, 657), workshop.DARK_TEXT, "project-pane", verify=True)
    p.art("project-icon", project, (20, 578, 123, 640), "project-pane")
    p.add("project-progress", "indicator", "Visible production bar", (15, 657, 131, 724),
          PROGRESS, "painted-indicator", "project-pane")
    turn_box, turn_color = (28, 723, 110, 742), (68, 100, 160)
    turns = paint.text(image, turn_box, turn_color, ocr)
    p.glyph("project-turns", turns, turn_box, turn_color, "project-pane")
    p.panel("queue-pane", "Production queue", (139, 570, 242, 713))
    for index, y in enumerate(range(600, 699, 14), 1):
        p.glyph(f"queue-row-{index}", f"{index}. EMPTY SLOT", (147, y, 234, y + 14),
                (36, 91, 110), "queue-pane", verify=True)
    city_button(p, "queue", "QUEUE", (140, 572, 240, 599), "queue-pane")
    # Change and Hurry are painted below the queue pane.
    city_button(p, "change-production", "CHANGE", (138, 712, 239, 735))
    city_button(p, "hurry-production", "HURRY", (138, 734, 239, 760))
    city_button(p, "ok", "OK", (528, 511, 772, 537))
    return {"view": "city", "title": title, "elements": p.elements, "project": project}


def read_view(image, ocr, step):
    screen = step["screen"]
    if screen == "city-tour":
        return city.city_view(image, ocr, tour=True)
    if screen == "city":
        return city_view(image, ocr, step["project"])
    if screen == "production":
        view = city.production_view(image, ocr, step["focus"])
        project = city.glyph(image, ocr, (20, 640, 128, 657), workshop.DARK_TEXT, step["project"])
        return {**view, "project": project}
    if screen == "map":
        return {"view": "map", **landing.read_map(image, ocr, paint, hud)}
    return workshop_view(image, ocr, screen)


def target_box(previous, identity):
    if "elements" in previous:
        return next(record["bounds"] for record in previous["elements"] if record["id"] == identity)
    return city.allowed_click(previous, identity)


def capture(driver, ocr, artifacts, config):
    prefix = landing.capture(driver, ocr, artifacts, paint, hud)
    baseline, = read_json(LANDING)["observations"]
    if baseline["id"] != config["prefix"] or canonical(prefix) != canonical(baseline["output"]):
        raise ProtocolError("Fresh classic landing does not match the original first-base evidence")
    trace = []
    for step in config["steps"]:
        if "target" in step:
            left, top, right, bottom = target_box(trace[-1]["locations"], step["target"])
            x, y = step["input"]
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError(f"Classic original input falls outside its painted target at {step['id']}")
        workshop.action(driver, step["input"])
        result = landing.settled(driver, ocr, artifacts / f"{step['id']}.png",
                                 lambda image: read_view(image, ocr, step))
        trace.append({"id": step["id"], "locations": result})
    points = {row["id"]: row["locations"] for row in trace}
    if points["close-city"] != {"view": "map", **prefix["trace"][-1]["locations"]}:
        raise ProtocolError("The original classic map HUD did not return to the same visible Scout and year")
    if points["production-before"] != points["production-after"]:
        raise ProtocolError("Original Done did not restore the same production picker and focused option")
    if points["confirm-colony"] != points["cancel-picker"]:
        raise ProtocolError("Cancel after reopening changed the visible city project or queue")
    return {"prefix_case": baseline["id"], "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Workshop stock Apply case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="classic-apply-", dir=args.artifacts))
    print(f"Private classic Workshop stock Apply captures: {artifacts}", file=sys.stderr, flush=True)
    inputs = (Path(__file__), CASES, LANDING, *(Path(module.__file__) for module in
              (workshop, city, city.city, city.picker, classic, landing, hud, paint, vision)))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in inputs)).hexdigest()
    with ExitStack() as close:
        ocr = vision.MenuVision()
        close.callback(ocr.close)
        driver = classic.ClassicDriver(args.assets, args.wine, artifacts)
        close.callback(driver.close)
        output = capture(driver, ocr, artifacts, case["input"])
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=fingerprint,
                        observation="painted-only", ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
