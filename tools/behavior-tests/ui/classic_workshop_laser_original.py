#!/usr/bin/env python3
"""Observe a genuinely new classic Workshop Laser Squad through the painted UI."""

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
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import classic_workshop_locations_original as workshop
from ui import classic_workshop_stock_apply_original as apply
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as paint
from ui import spatial, startup_inventory_sources as sources, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-workshop-laser.json"
LASER = {"name": "LASER SQUAD", "cost_minerals": 20, "prototype_quote_minerals": 20,
         "weapon": "LASER", "combat_display": "2-1-1"}
PRESETS = workshop.PRESETS
ROSTERS = {
    "new": ("EMPTY SLOT #62", "EMPTY SLOT #63", "EMPTY SLOT #64", "* COLONY", "* SCOUT",
            "EMPTY SLOT #1", "EMPTY SLOT #2", "EMPTY SLOT #3", "EMPTY SLOT #4", "EMPTY SLOT #5"),
    "applied": ("EMPTY SLOT #62", "EMPTY SLOT #63", "EMPTY SLOT #64", "* COLONY", "* SCOUT",
                "1. LASER", "EMPTY SLOT #2", "EMPTY SLOT #3", "EMPTY SLOT #4", "EMPTY SLOT #5"),
    "reopened": ("EMPTY SLOT #63", "EMPTY SLOT #64", "* COLONY", "* SCOUT", "1. LASER",
                 "EMPTY SLOT #2", "EMPTY SLOT #3", "EMPTY SLOT #4", "EMPTY SLOT #5", "EMPTY SLOT #6"),
}
STATS = {"* COLONY": "0-1-1", "* SCOUT": "1-1-1", "1. LASER": "2-1-1"}


def fixture(driver, config):
    path, = [path for path in (driver.work / "game").iterdir() if path.name.lower() == config["file"]]
    original = path.read_bytes()
    base, selected = config["from"], config["to"]
    updated = sources.technology_override(original, "GAIANS", base, selected)
    if sources.technology_override(updated, "GAIANS", selected, base) != original:
        raise ProtocolError("The classic Workshop tech fixture changed another part of the faction source")
    path.write_bytes(updated)
    return {"original_sha256": hashlib.sha256(original).hexdigest(),
            "fixture_sha256": hashlib.sha256(updated).hexdigest(),
            "change": config}


def status_and_roster(p, stage, status, selected, tour):
    p.panel("presets", "Vehicle presets", (776, 564, 1023, 768))
    p.glyph("presets-title", "VEHICLE PRESETS", (811, 577, 989, 595), workshop.DARK_TEXT, "presets")
    for row, labels in enumerate(PRESETS):
        for column, label in enumerate(labels):
            x, y = 784 + 115 * column, 597 + 23 * row
            p.button(f"preset-{row}-{column}", label, (x, y, x + 114, y + 23), "presets")
    if tour:
        p.panel("footer", "Visible Workshop information pane", (644, 575, 766, 684), clipped=True)
        p.glyph("footer-status-visible", None, (644, 648, 704, 674), workshop.TEXT, "footer", clipped=True)
        p.panel("roster", "Visible design roster", (644, 699, 766, 763), clipped=True)
    else:
        p.panel("context", "Workshop information pane", (2, 564, 246, 701))
        p.panel("footer", "Workshop status", (257, 572, 766, 687))
        p.glyph("title", "DESIGN WORKSHOP", (390, 583, 632, 613), workshop.TEXT, "footer", verify=True)
        p.glyph("status", status, (360, 645, 671, 675), workshop.TEXT, "footer", verify=True)
        p.panel("roster", "Design roster", (3, 701, 766, 763))
        p.add("roster-left", "button", "Show earlier roster slots", (9, 709, 27, 755),
              {workshop.DARK_TEXT, workshop.BLUE_ART}, "painted-icon", "roster")
    p.add("roster-right", "button", "Show later roster slots", (746, 709, 762, 755),
          {workshop.DARK_TEXT, workshop.BLUE_ART}, "painted-icon", "roster")
    highlighted = []
    for column, label in enumerate(ROSTERS[stage]):
        if tour and column < 8:
            continue
        x = 26 + 72 * column
        identity = f"roster-{column}"
        clipped = tour and column == 8
        left = 644 if clipped else x
        focus = p.image.getpixel((x + 55, 711)) in workshop.HIGHLIGHT
        if focus:
            highlighted.append(label)
        p.add(identity, "option", None if clipped else label, (left, 705, x + 72, 757), workshop.FRAME,
              "visible-painted-frame" if clipped else "painted-frame", "roster", selected=focus, clipped=clipped)
        # Slot 1 is the new row. Read its number and actual painted short name
        # independently whenever the complete caption is visible.
        p.glyph(f"{identity}-name", None if clipped else label, (max(x + 3, left), 708, x + 71, 729),
                workshop.ROSTER_TEXT, identity, verify=label == "1. LASER", clipped=clipped)
        if label in STATS:
            p.art(f"{identity}-icon", label, (x + 7, 719, x + 70, 744), identity)
            p.glyph(f"{identity}-value", STATS[label], (x + 3, 742, x + 70, 754),
                    workshop.ROSTER_TEXT, identity)
    if highlighted != selected:
        raise vision.VisionError(f"Original classic Workshop highlighted {highlighted!r}, expected {selected!r}")
    return highlighted


def body_region(image, picker=False):
    pixels = image.load()
    edge = (35, 59, 34) if picker else spatial.FRAME_GREEN
    top = [y for y in range(164, 172) if
           sum(pixels[x, y] == edge for x in range(238, 786)) > 500]
    if len(top) != 1:
        raise vision.VisionError("Original classic Workshop has no single long top frame stroke")
    return (238, top[0], 786, 547 if picker else 538)


def laser_draft(p):
    p.panel("body", "Design Workshop controls", body_region(p.image))
    p.panel("preview", "Draft preview", (348, 170, 674, 488), "body")
    p.add("preview-orbit", "image", "Preview orbit", (350, 174, 670, 488), workshop.PREVIEW_ORBIT,
          "painted-indicator", "preview")
    p.glyph("draft-name", LASER["name"], (422, 200, 598, 224), workshop.TEXT, "preview", verify=True)
    p.glyph("draft-quote", "COST: 20", (473, 225, 550, 243), workshop.TEXT, "preview", verify=True)
    p.glyph("prototype-quote", "PROTOTYPE COST: 20", (433, 242, 594, 256), workshop.TEXT, "preview", verify=True)
    p.glyph("preview-stats", "2-1-1", (479, 420, 538, 443), workshop.TEXT, "preview")
    p.glyph("preview-bonus", "+25% INFANTRY VS. BASE", (436, 449, 586, 464), workshop.TEXT, "preview")
    for index, label in enumerate(("DATA", "W: 2", "A: 1", "C: 1", "R: 1", "SP1: -", "SP2: -")):
        y = 270 + index * 15
        p.glyph(f"draft-data-{index}", label, (373, y, 418, y + 15), workshop.TEXT, "preview")
    for identity, title, x, y, header, texts in (
        ("chassis", "Chassis", 242, 172, ["CHASSIS"], (("name", "INFANTRY", 63, 76, workshop.LIGHT),
                                                    ("value", "LAND 1", 76, 88, workshop.TEXT))),
        ("weapon", "Weapon", 242, 266, ["WEAPON"], (("name", "LASER", 65, 78, workshop.LIGHT),
                                                 ("value", "WEAPON 2", 78, 89, workshop.TEXT))),
        ("armor", "Shielding", 242, 360, ["SHIELDING"], (("name", "NONE", 64, 77, workshop.LIGHT),
                                                     ("value", "LEVEL 1", 77, 89, workshop.TEXT))),
        ("reactor", "Reactor", 674, 172, ["REACTOR"], (("name", "FISSION PLANT", 62, 75, workshop.LIGHT),
                                                   ("value", "POWER 1", 75, 88, workshop.TEXT))),
        ("ability-1", "Special Ability 1", 674, 266, ["SPECIAL", "ABILITY 1"], (
            ("name", "NONE", 53, 69, workshop.TEXT),)),
        ("ability-2", "Special Ability 2", 674, 360, ["SPECIAL", "ABILITY 2"], (
            ("name", "NONE", 53, 69, workshop.TEXT),)),
    ):
        workshop.card(p, identity, title, x, y, header, texts)
    p.art("weapon-icon", "Laser", (246, 273, 345, 355), "weapon")
    p.art("reactor-icon", "Fission Plant", (680, 190, 774, 234), "reactor")
    for identity, title, bounds in workshop.ACTIONS:
        p.button(identity, title, bounds, "body")


def laser_picker(p):
    p.panel("body", "Weapon picker", body_region(p.image, picker=True))
    options = {(0, 0): ("HAND WEAPONS", "WEAPON", "1"), (0, 1): ("LASER", "WEAPON", "2"),
               (2, 4): ("COLONY MODULE", "EQUIPMENT", "10")}
    highlighted = []
    for row in range(4):
        for col in range(5):
            x, y = 242 + 108 * col, 172 + 94 * row
            identity = f"weapon-{row}-{col}"
            option = options.get((row, col))
            title_box = (x + 4, y + 2, x + 102, y + 15)
            label_ink = any(pixel == workshop.LIGHT
                            for pixel in p.image.crop((x + 4, y + 2, x + 102, y + 24)).getdata())
            if label_ink != bool(option):
                raise vision.VisionError(f"Classic Laser fixture has unexpected Weapon picker label at {identity}")
            focus = p.image.getpixel((x + 1, y + 5)) == spatial.FRAME_GREEN
            if focus:
                highlighted.append(identity)
            p.add(identity, "option", option[0] if option else None, (x, y, x + 107, y + 92),
                  workshop.FRAME, "painted-frame", "body", highlighted=focus, visible_label=label_ink)
            if focus:
                p.add(f"{identity}-highlight", "indicator", "Highlighted component", (x, y, x + 107, y + 92),
                      {spatial.FRAME_GREEN}, "painted-indicator", identity)
            if option:
                label, field, number = option
                p.glyph(f"{identity}-name", label, title_box, workshop.LIGHT, identity, verify=label == "LASER")
                p.glyph(f"{identity}-type", field, (x + 2, y + 74, x + 75, y + 92), workshop.TEXT, identity)
                p.glyph(f"{identity}-value", number, (x + 75, y + 74, x + 104, y + 92), workshop.TEXT, identity)
            workshop.picker_art(p, identity, (x + 6, y + 3, x + 102, y + (74 if option else 89)),
                                option[0] if option else None, bool(option))
    if highlighted != ["weapon-0-1"]:
        raise vision.VisionError(f"Original classic Weapon picker highlighted {highlighted!r}")


def workshop_view(image, ocr, screen):
    p = workshop.Painter(image, ocr)
    draft = None
    if screen == "weapon":
        laser_picker(p)
    elif screen == "reopened":
        draft = workshop.draw_draft(p, False)
        # Read the exterior stroke of the reused Scout draft too. This excludes
        # matching terrain pixels that can appear just above the Workshop.
        frame = p.elements[0]
        if frame["id"] != "body":
            raise ProtocolError("The reused Scout draft no longer begins with the Workshop frame")
        frame["bounds"] = paint.bounds(image, body_region(image), workshop.FRAME)
    else:
        laser_draft(p)
        draft = LASER
    stage, status, selected = {
        "tour": ("new", None, []),
        "draft": ("new", "DESIGNING NEW UNIT (SLOT #1)", ["EMPTY SLOT #1"]),
        "weapon": ("new", "DESIGNING NEW UNIT (SLOT #1)", ["EMPTY SLOT #1"]),
        "applied": ("applied", "EXAMINING PREVIOUS DESIGN", ["1. LASER"]),
        "reopened": ("reopened", "DESIGNING NEW UNIT (SLOT #2)", ["EMPTY SLOT #2"]),
        "reselected": ("reopened", "EXAMINING PREVIOUS DESIGN", ["1. LASER"]),
    }[screen]
    selection = status_and_roster(p, stage, status, selected, screen == "tour")
    if screen == "tour":
        workshop.draw_tour(p)
    usage = None
    if screen == "reselected":
        usage = measure_usage(p)
    return {"view": screen, "elements": p.elements, "draft": draft, "status": status,
            "roster_selection": selection, "rendered_usage": usage}


def measure_usage(p):
    p.glyph("usage-name", "LASER SQUAD", (131, 576, 224, 592), workshop.DARK_TEXT, "context", verify=True)
    for identity, label, top in (("stats", "(2-1-1)", 593), ("active", "0 ACTIVE", 609),
                                 ("production", "0 IN PRODUCTION", 624)):
        p.glyph(f"usage-{identity}", label, (134, top, 224, top + 15), hud.GREEN_TEXT, "context")
    active = paint.text(p.image, (158, 609, 169, 624), hud.GREEN_TEXT, p.ocr)
    production = paint.text(p.image, (138, 625, 148, 638), hud.GREEN_TEXT, p.ocr)
    if (active, production) != ("0", "0"):
        raise vision.VisionError(f"Original Laser usage counts read {active!r} and {production!r}")
    p.art("usage-icon", "Laser Squad", (41, 602, 119, 676), "context")
    return {"active": int(active), "in_production": int(production)}


def production_view(image, ocr, step):
    entries = []
    for index, expected in enumerate(step["options"]):
        left = 175 + index * 135
        region = (left + 2, 73, left + 133, 91)
        colors = {pixel for pixel in image.crop(region).getdata() if pixel in city.picker.TITLE_COLORS}
        if len(colors) != 1:
            raise vision.VisionError("Classic Laser production labels have ambiguous paint")
        color, = colors
        crop = image.crop(region)
        mask = ocr.Image.new("L", crop.size, 255)
        mask.putdata([0 if pixel == color else 255 for pixel in crop.getdata()])
        mask = ocr.ImageOps.expand(mask.crop(mask.point(lambda value: 255 - value).getbbox()), 7, 255)
        actual, alternate = [ocr.text(mask.resize((mask.width * 2, mask.height * 2), method))
                             for method in (ocr.Image.Resampling.NEAREST, ocr.Image.Resampling.LANCZOS)]
        if actual != expected or alternate != actual:
            raise vision.VisionError(f"Classic Laser production labels read {actual!r} and {alternate!r}")
        entries.append({"id": actual.lower().replace(" ", "-"), "label": actual})
    cards, focus = city.picker.painted_cards(image, entries)
    if focus != [step["focus"]]:
        raise vision.VisionError(f"Classic Laser production focus was {focus!r}")
    buttons = {}
    for identity, box in city.picker.FOOTER:
        area = paint.bounds(image, box, spatial.CONTROL_FILL)
        left, top, right, bottom = area
        label = city.glyph(image, ocr, (left + 4, top + 3, right - 4, bottom - 3), (0, 0, 0), identity.upper())
        buttons[identity] = {"bounds": area, "label": label}
    project = city.glyph(image, ocr, (20, 640, 128, 657), workshop.DARK_TEXT, "COLONY POD")
    return {"view": "production-picker", "selected_index": focus[0], "cards": cards, "buttons": buttons,
            "project": project, "frame_bounds": paint.bounds(image, (175, 68, 850, 500), city.picker.CARD_EDGE)}


def read_view(image, ocr, step):
    screen = step["screen"]
    if screen == "city-tour":
        return city.city_view(image, ocr, tour=True)
    if screen == "city":
        return apply.city_view(image, ocr, "COLONY POD")
    if screen == "production":
        return production_view(image, ocr, step)
    if screen == "map":
        return {"view": "map", **landing.read_map(image, ocr, paint, hud)}
    return workshop_view(image, ocr, screen)


def retain_stable_estimate_locations(trace):
    """Keep actual glyph rows when random city income changes the estimate width."""
    for record in trace:
        location = record["locations"]
        if location["view"] == "city":
            turns, = [node for node in location["elements"] if node["id"] == "project-turns"]
            location["turn_estimate_glyph_rows"] = turns["bounds"][1::2]
            location["elements"].remove(turns)
        elif location["view"] == "production-picker":
            for card in location["cards"]:
                option = card["option"]
                if option and option["id"] in {"colony-pod", "laser-squad"}:
                    estimate, stats = option["detail_bounds"]
                    option["estimate_glyph_rows"] = estimate[1::2]
                    option["detail_bounds"] = [stats]


def capture(driver, ocr, artifacts, config):
    source = fixture(driver, config["starting_technology"])
    prefix = landing.capture(driver, ocr, artifacts, paint, hud)
    baseline, = read_json(apply.LANDING)["observations"]
    if baseline["id"] != config["prefix"] or canonical(prefix) != canonical(baseline["output"]):
        raise ProtocolError("The private Applied Physics fixture changed the observed classic landing prefix")
    trace = []
    for step in config["steps"]:
        if "target" in step:
            left, top, right, bottom = apply.target_box(trace[-1]["locations"], step["target"])
            x, y = step["input"]
            if not left <= x < right or not top <= y < bottom:
                raise ProtocolError(f"Original classic Apply input missed its measured target at {step['id']}")
        workshop.action(driver, step["input"])
        result = landing.settled(driver, ocr, artifacts / f"{step['id']}.png",
                                 lambda image: read_view(image, ocr, step))
        trace.append({"id": step["id"], "locations": result})
    maps = [record["locations"] for record in trace if record["locations"]["view"] == "map"]
    if any(frame != {"view": "map", **prefix["trace"][-1]["locations"]} for frame in maps):
        raise ProtocolError("Classic prototype creation changed the visible map HUD")
    cities = [record["locations"] for record in trace if record["locations"]["view"] == "city"]
    if any(frame != cities[0] for frame in cities[1:]):
        raise ProtocolError("Classic prototype creation changed the visible city project or queue")
    retain_stable_estimate_locations(trace)
    return {"source_fixture": source, "prefix_case": baseline["id"], "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Workshop Laser creation case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="classic-laser-", dir=args.artifacts))
    print(f"Private classic Laser Workshop captures: {artifacts}", file=sys.stderr, flush=True)
    dependencies = (apply, city, city.picker, classic, landing, workshop, hud, paint, spatial, sources, vision)
    inputs = (Path(__file__), CASES, apply.LANDING, *(Path(module.__file__) for module in dependencies))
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
