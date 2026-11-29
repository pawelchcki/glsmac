#!/usr/bin/env python3
"""Observe a Classic Headquarters relocation through ordinary city production."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_queue_template_original as queue
from ui import classic_queued_facility_original as facility


base, scope, hq, editor = queue.base, queue.scope, queue.hq, queue.editor
layout, operations = scope.layout, scope.operations
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-headquarters-relocation.json"
HQ = "HEADQUARTERS"
STOCKPILE = "STOCKPILE ENERGY"
COLOR = base.create.MAP_LABEL


def fingerprint():
    digest = hashlib.sha256((queue.fingerprint() + facility.fingerprint()).encode("ascii"))
    for path in (Path(__file__), CASES, scope.CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def city_project(image, ocr, name):
    if name == STOCKPILE:
        parts = [hq.text(image, ocr, (20, top, 128, bottom), {(235, 235, 235)}, line)
                 for top, bottom, line in ((640, 655, "STOCKPILE"), (655, 670, "ENERGY"))]
        return {"label": name, "lines": parts}
    ink = {(235, 235, 235)} if name == HQ else {(53, 61, 115)}
    return hq.text(image, ocr, (11, 640, 132, 657), ink, name)


def city(image, ocr, step):
    index = step["city"]
    name = scope.NAMES[index]
    year = step.get("year", 2101)
    has_editor = bool(editor.NORMAL & set(image.crop((718, 295, 842, 318)).getdata()))
    if has_editor != step.get("editor", False):
        raise base.vision.VisionError("Classic Headquarters city Editor button differs")
    facility_ink = facility.facilities.FACILITY_INK
    bounds = (715, 138 if step["hq"] else 124, 840, 222)
    if facility_ink & set(image.crop(bounds).getdata()):
        raise base.vision.VisionError("Classic Headquarters city has an unexpected facility")
    facilities = []
    if step["hq"]:
        facilities.append(hq.text(image, ocr, (715, 124, 840, 138), facility_ink, HQ))
    intakes, raw_intake = facility.facilities.city_intakes(image, ocr)
    project = step["project"]
    roster = []
    if index == 0:
        roster.append({
            "flag": hq.bounds(image, (248, 705, 292, 740), base.hud.FLAG),
            "stats": hq.text(image, ocr, (252, 741, 293, 759), facility.prior.STATS, "1-1-1"),
        })
    if base.hud.FLAG & set(image.crop((311 if index == 0 else 245, 705, 758, 740)).getdata()):
        raise base.vision.VisionError("Classic Headquarters route local stationed roster has extra flag paint")
    if set(image.crop((787, 598, 1012, 755)).getdata()) - base.home.PANE_BACKGROUND:
        raise base.vision.VisionError("Classic Headquarters route has unexpected supported unit paint")
    paint = {
        "base": base.city.glyph(image, ocr, (390, 585, 640, 618), base.city.city.TITLE, name),
        "year": hq.text(image, ocr, (180, 453, 251, 471), base.home.CITY_STATUS, f"M.Y. {year}", f"M.¥. {year}"),
        "population": city_population(image, ocr),
        "inhabitants": base.citizen_portraits(image, 1),
        "governor": scope.governor.strip(image, ocr, step.get("active", False), None),
        "project": city_project(image, ocr, project),
        "queue": queue.read_queue(image, ocr, [], None),
        "facilities": {"label": hq.text(image, ocr, (715, 103, 841, 120), {(53, 61, 115)}, "BASE FACILITIES"),
                       "rows": facilities},
        "intakes": intakes,
        "tabs": facility.prior.city_tabs(image, ocr, "resource"),
        "stationed": roster,
        "support_title": hq.text(image, ocr, (807, 575, 985, 595), {base.home.BLUE}, "FORCES SUPPORTED"),
        "supported_count": 0,
        "arrows": {"previous": hq.bounds(image, (265, 580, 292, 620), editor.NORMAL),
                   "next": hq.bounds(image, (733, 580, 759, 620), editor.NORMAL)},
        "ok": editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
    }
    if has_editor:
        paint["edit_base"] = editor.button(image, ocr, (716, 294, 845, 319), (734, 299, 826, 316), "EDIT BASE")
    if "stock" in step:
        paint["minerals_grid"] = facility.minerals.stock_grid(image, step["stock"])
    return {"paint": paint, "private": {"reserves": base.home.city_guards(image, ocr)["city_reserves"],
                                       "intakes": raw_intake}}


def city_population(image, ocr):
    region = (460, 145, 482, 169)
    if base.POPULATION_GREEN in set(image.crop(region).getdata()):
        digit = base.population_badge(image, ocr, region, 1)["digit"]
    else:
        digit = hq.text(image, ocr, region, {layout.TEXT_GREEN}, "1", scales=(4, 5, 6))
    return {"amount": int(digit["label"]), "digit": digit}


def picker(image, ocr, step):
    labels = [*base.city.OPTIONS[:3], "(RELOCATE) HEADQUARTERS", *base.city.OPTIONS[3:]]
    options = []
    for index, name in enumerate(labels):
        x, y = 175 + index % 5 * 135, 68 + index // 5 * 108
        card = {"label": name}
        if index == 3:
            card["lines"] = [hq.text(image, ocr, (x + 2, y + top, x + 133, y + bottom), queue.picker.TITLE_COLORS, label)
                             for top, bottom, label in ((5, 20, "(RELOCATE)"), (20, 33, HQ))]
            card["effect"] = hq.text(image, ocr, (x + 2, y + 93, x + 133, y + 108),
                                     {queue.picker.DETAIL_COLOR}, "EFFICIENCY")
        else:
            hq.text(image, ocr, (x + 2, y + 5, x + 133, y + 20), queue.picker.TITLE_COLORS, name,
                    alternate="COLONY POX" if index == 1 else None)
        options.append(card)
    cards, focus = queue.picker.painted_cards(image, options)
    if focus != [step["focus"]]:
        raise base.vision.VisionError("Classic Headquarters picker selected a different card")
    for card in cards:
        if card["option"]:
            card["option"].pop("detail_bounds")
    buttons = {}
    for identity, region in queue.picker.FOOTER:
        plate = hq.bounds(image, region, base.spatial.CONTROL_FILL)
        x1, y1, x2, y2 = plate
        buttons[identity] = {"bounds": plate,
                             "glyph": hq.text(image, ocr, (x1 + 4, y1 + 3, x2 - 4, y2 - 3), {queue.BLACK}, identity.upper())}
    return {"paint": {"cards": cards, "focus": focus[0], "buttons": buttons,
                      "base": base.city.glyph(image, ocr, (390, 585, 640, 618), base.city.city.TITLE, scope.NAMES[1])}}


def caption_boxes(image):
    pixels = image.load()
    remaining = {(x, y) for x in range(20, 1004) for y in range(45, 497) if pixels[x, y] == COLOR}
    boxes = []
    while remaining:
        pending, points = [remaining.pop()], []
        while pending:
            x, y = pending.pop()
            points.append((x, y))
            for a in range(x - 6, x + 7):
                for b in range(y - 2, y + 3):
                    if (a, b) in remaining:
                        remaining.remove((a, b))
                        pending.append((a, b))
        xs, ys = zip(*points)
        if max(xs) - min(xs) >= 22:
            boxes.append([min(xs), min(ys), max(xs) + 1, max(ys) + 1])
    return sorted(boxes)


def positioned_cities(image, ocr, step):
    glyphs = {}
    for region in caption_boxes(image):
        words, bounds = hq.lab.text_from_palette(image, ocr, region, {COLOR}, (3, 4, 5))
        glyphs[words.replace("’", "'")] = bounds
    projects = step["projects"]
    if set(glyphs) != {*scope.NAMES, *(f"({name})" for name in projects)}:
        raise base.vision.VisionError(f"Classic Headquarters does not show the expected map captions: {sorted(glyphs)}")
    cities = []
    for name, project in zip(scope.NAMES, projects, strict=True):
        caption = glyphs[name]
        x, y = caption[:2]
        own_project = glyphs[f"({project})"]
        cities.append({"name": {"label": name, "bounds": [0, 0, caption[2] - x, caption[3] - y]},
                       "project": {"label": project, "bounds": [value - (x, y)[index % 2]
                                                                     for index, value in enumerate(own_project)]},
                       "space": "base-caption-top-left-pixels"})
    return cities, glyphs


def map_checkpoint(image, ocr, step):
    cities, captions = positioned_cities(image, ocr, step)
    paint = {"cities": cities, "year": facility.campaign(image, ocr, step.get("year", 2101))}
    if step.get("editor"):
        paint["editor"] = facility.active_editor(image, ocr)
    if step.get("off_notice"):
        paint["editor_off"] = hq.text(image, ocr, (407, 507, 617, 527), {(232, 212, 140)},
                                      "SCENARIO EDITOR DEACTIVATED.")
    if step.get("notice"):
        paint["notice"] = hq.text(image, ocr, (290, 584, 739, 603), {base.hud.TEAL_TEXT},
                                   "TEST GROVE BUILDS HEADQUARTERS.")
    return {"paint": paint, "private": {"captions": captions, "tile": base.create.tile_view(image, ocr),
                                       "reserves": hq.map_reserves(image, ocr)[1]}}


def report(image, ocr, step):
    if image.getpixel((206, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Classic Headquarters Base Operations lost its Production tab")
    rows = []
    for index, (name, project, stock) in enumerate(zip(scope.NAMES, step["projects"], step["stocks"], strict=True)):
        dy = 42 * index
        top = 58 + dy
        selected = layout.SELECTED_GREEN in set(image.crop((192, top, 831, top + 3)).getdata())
        if selected != (index == step.get("selected")):
            raise base.vision.VisionError("Classic Headquarters report selection differs")
        cost = {"FORMERS": 20, HQ: 50, STOCKPILE: 0}[project]
        value = hq.text(image, ocr, (703, 68 + dy, 772, 90 + dy), {layout.TEXT_GREEN}, f"({stock}/{cost})")
        city_icon = base.spatial.measure_bounds(image, (194, 62 + dy, 231, 96 + dy),
                                                lambda pixel: pixel not in layout.ROW_BACKGROUND)
        forecast, forecast_bounds = hq.lab.text_from_palette(image, ocr, (813, 70 + dy, 834, 89 + dy),
                                                            {layout.TEXT_GREEN}, (4, 5, 6))
        if not forecast.isdecimal() or (int(forecast) == 0) != (stock >= cost):
            raise base.vision.VisionError(f"Classic Headquarters report forecast differs: {forecast!r}")
        rows.append({
            "city": hq.text(image, ocr, (236, 61 + dy, 402, 77 + dy), {operations.BLUE}, name),
            "status": hq.text(image, ocr, (235, 82 + dy, 385, 98 + dy), {operations.BLUE}, "GOVERNOR OFF"),
            "project": hq.text(image, ocr, (487, 68 + dy, 647, 90 + dy),
                               {operations.GREEN, layout.TEXT_GOLD}, project),
            "bounds": hq.bounds(image, (190, 56 + dy, 835, 101 + dy),
                                {layout.SELECTED_GREEN if selected else layout.ROW_EDGE}),
            "city_icon": city_icon, "selected": selected,
            "stock": {"amount": stock, "cost": cost, "bounds": value["bounds"]},
            "turns": {"amount": int(forecast), "bounds": forecast_bounds},
        })
    return {"paint": {
        "title": hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS"),
        "controls": [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS],
        "panes": {name: hq.bounds(image, region, {color}) for name, (region, color) in layout.PANES.items()},
        "governor": operations.lower_tabs(image, ocr, "governor"), "rows": rows,
        "year": facility.campaign(image, ocr, step.get("year", 2101)),
    }, "private": {"reserves": hq.map_reserves(image, ocr)[1]}}


def completion(image, ocr):
    choices = []
    for name, top, active in (("ZOOM TO BASE CONTROL", 418, True), ("PROCEED", 440, False)):
        if (image.getpixel((715, top + 7)) in editor.SELECTED) != active:
            raise base.vision.VisionError("Classic Headquarters completion focus differs")
        choices.append({
            "label": hq.text(image, ocr, (184, top + 3, 379, top + 21), {queue.BLACK}, name),
            "selected": active,
            "bounds": hq.bounds(image, (180, top, 841, top + 22), editor.SELECTED if active else editor.NORMAL),
        })
    return {
        "frame": base.pixels.outer_frame(image, (150, 253, 873, 550)),
        "title": editor.label(image, ocr, (390, 260, 638, 281), "OPERATIONS DIRECTOR"),
        "notice": hq.text(image, ocr, (383, 286, 844, 310), {editor.BLUE}, "TEST GROVE BUILDS HEADQUARTERS."),
        "illustration_bounds": base.spatial.measure_bounds(image, (176, 285, 380, 410),
                                                           lambda pixel: pixel not in {(0, 0, 0), editor.OUTLINE}),
        "choices": choices,
        "buttons": {
            "hide_popup": editor.button(image, ocr, (180, 468, 510, 495), (252, 474, 452, 491), "DON'T SHOW AS POPUP"),
            "ok": editor.button(image, ocr, (512, 468, 841, 495), (656, 474, 694, 491), "OK"),
        },
        "year": facility.campaign(image, ocr, 2102),
    }


def observe(image, ocr, step):
    view = step["view"]
    if view == "map":
        return map_checkpoint(image, ocr, step)
    if view == "city":
        return city(image, ocr, step)
    if view == "picker":
        return picker(image, ocr, step)
    if view == "report":
        return report(image, ocr, step)
    if view == "mineral-field":
        return {"paint": {"field": facility.mineral_field(image, ocr, step),
                           "city": base.city.glyph(image, ocr, (390, 585, 640, 618), base.city.city.TITLE, scope.NAMES[1]),
                           "project": city_project(image, ocr, HQ)},
                "private": {"reserves": base.home.city_guards(image, ocr)["city_reserves"]}}
    if view == "warning":
        return {"paint": {"dialog": facility.prior.turn.warned(image, ocr, step.get("yes", False)),
                           "year": facility.campaign(image, ocr, 2101)},
                "private": {"reserves": hq.map_reserves(image, ocr)[1]}}
    if view == "completion":
        return {"paint": completion(image, ocr)}
    if view == "archives":
        paint = scope.archive(image, ocr, step["button"])
        if step["button"] == "BACK":
            paint["caption_bounds"] = hq.bounds(image, (251, 127, 772, 160), {layout.TEXT_GREEN})
        return {"paint": paint}
    raise ProtocolError(f"Unknown Classic Headquarters relocation viewpoint {view}")


def capture(driver, ocr, folder, config, found_config, accepted):
    prefix, trace, founding = queue.capture_founding(driver, ocr, folder, found_config, accepted)
    treasury = founding["stock-map"]["reserves"]["amount"]
    origin_tile = founding["stock-map"]["tile"]["coordinates"]
    private = {}
    for step in config["steps"]:
        identity = step["id"]
        queue.execute(driver, step["actions"])
        checkpoint = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                          lambda image: observe(image, ocr, step))
        raw = checkpoint.pop("private", {})
        if "reserves" in raw and not step.get("after_turn") and facility.unit_turn.amount(raw["reserves"]) != treasury:
            raise ProtocolError(f"Classic Headquarters changed pre-turn treasury at {identity}")
        if "tile" in raw and raw["tile"]["coordinates"] != origin_tile:
            raise ProtocolError(f"Classic Headquarters changed the selected origin tile at {identity}")
        private[identity] = raw
        trace.append({"id": identity, "view": step["view"], **checkpoint})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    before, after = (private[step]["captions"] for step in ("turn-ready-map", "after-upkeep-map"))
    if any(before[name] != after[name] for name in scope.NAMES):
        raise ProtocolError("Classic Headquarters relocation moved the measured city map captions")
    (folder / "private-readbacks.json").write_text(json.dumps({"founding": founding, "steps": private}, indent=2) + "\n")
    return {"prefix": prefix, "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "trace": trace,
            "preserved": {"pre_turn_treasury": True, "origin_tile": True, "city_map_caption_bounds": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic Headquarters relocation case")
    case, = request["cases"]
    config = case["input"]
    scope_cases = read_json(scope.CASES)
    founding, = (entry["input"] for entry in scope_cases["cases"] if entry["id"] == config["founding_prefix"])
    accepted = validate_observations(read_json(queue.FOUNDING), scope_cases)[config["founding_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-headquarters-relocation-", dir=args.artifacts))
    print(f"Private original Classic Headquarters relocation: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, folder, config, founding, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic Headquarters relocation recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
