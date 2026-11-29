#!/usr/bin/env python3
"""Record original Classic Advanced Governor Settings and the city priority effects."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_city_governor_original as governor


base, operations = governor.base, governor.operations
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-advanced-governor.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-city-governor.json"
OPTION_LABELS = (
    "GOVERNOR IS ACTIVE.",
    "GOVERNOR MAY USE MULTIPLE PRIORITIES (E.G. EXPLORE AND DISCOVER), OR NO PRIORITIES.",
    'GOVERNOR SETS NEW UNITS TO "FULLY AUTOMATE".',
    "GOVERNOR MANAGES CITIZENS AND SPECIALISTS (INCLUDING DRONE RIOTS).",
    "GOVERNOR MANAGES PRODUCTION.",
    "GOVERNOR MAY PRODUCE SCOUT/EXPLORATION UNITS.",
    "GOVERNOR MAY PRODUCE LAND COMBAT UNITS.",
    "GOVERNOR MAY PRODUCE NAVAL COMBAT UNITS.",
    "GOVERNOR MAY PRODUCE AIR COMBAT UNITS.",
    "GOVERNOR MAY PRODUCE LAND DEFENSE UNITS.",
    "GOVERNOR MAY PRODUCE AIR DEFENSE UNITS.",
    "GOVERNOR MAY PRODUCE PROTOTYPES.",
    "GOVERNOR MAY PRODUCE TRANSPORTS.",
    "GOVERNOR MAY PRODUCE PROBE TEAMS.",
    "GOVERNOR MAY PRODUCE TERRAFORMERS.",
    "GOVERNOR MAY PRODUCE COLONY PODS.",
    "GOVERNOR MAY PRODUCE BASE FACILITIES.",
    "GOVERNOR MAY PRODUCE SECRET PROJECTS.",
    "GOVERNOR MAY HURRY PRODUCTION.",
)
OCR_ALTERNATES = {1: OPTION_LABELS[1].replace(")", "}"), 2: 'GOVERNOR SETS NEW UNITS TO "FULLY AUTOMATE”.',
                  3: OPTION_LABELS[3].replace(")", "}")}


def fingerprint():
    digest = hashlib.sha256(governor.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def settings(image, ocr, active, multiple):
    editor = base.edit.editor
    rows = []
    for index, label in enumerate(OPTION_LABELS):
        y = 173 + 22 * index
        marker = (183, y, 204, y + 20)
        selected = image.getpixel((795, y + 8)) in editor.SELECTED
        actual_check = base.edit.LIGHT in set(image.crop(marker).getdata())
        expected = (active if index == 0 else multiple if index == 1 else 3 <= index <= 17)
        if selected != actual_check or selected != expected:
            raise base.vision.VisionError(f"Classic Governor Settings checkbox differs at {label}")
        start = 209 if index < 5 else 225
        rows.append({
            "text": base.hq.text(image, ocr, (start, y + 2, 835, y + 20), {base.edit.BLACK}, label,
                                 OCR_ALTERNATES.get(index)),
            "checked": selected,
            "checkbox": base.hq.bounds(image, marker, base.edit.CHECK if selected else base.edit.DARK_CHECK),
            "bounds": base.hq.bounds(image, (205, y, 842, y + 21), editor.SELECTED if selected else editor.NORMAL),
        })
    return {
        "title": editor.label(image, ocr, (345, 139, 678, 164), "GOVERNOR SETTINGS FOR GAIA'S LANDING"),
        "title_frame": base.hq.bounds(image, (174, 136, 848, 166), {editor.OUTLINE}),
        "options_frame": base.hq.bounds(image, (177, 168, 843, 595), {editor.OUTLINE}),
        "options": rows,
        "buttons": {
            "ok": editor.button(image, ocr, (180, 603, 510, 631), (320, 607, 370, 626), "OK"),
            "cancel": editor.button(image, ocr, (512, 603, 842, 631), (627, 607, 719, 626), "CANCEL"),
        },
    }


def production_row(image, ocr, step):
    hq, layout = base.hq, operations.layout
    selected = layout.SELECTED_GREEN in set(image.crop((192, 58, 831, 61)).getdata())
    if selected != step.get("selected", True):
        raise base.vision.VisionError("Classic Governor report city's selection differs")
    project = step["project"]
    stock, bounds = hq.lab.text_from_palette(image, ocr, (712, 68, 771, 89), {layout.TEXT_GREEN}, (3, 4, 5))
    ratio = re.fullmatch(r"\((\d+)/(\d+)\)", stock)
    required = 20 if project == "FORMERS" else 30
    if not ratio or int(ratio[2]) != required:
        raise base.vision.VisionError(f"Classic Governor report {project} mineral stock differs: {stock!r}")
    paint = {
        "bounds": hq.bounds(image, layout.ROW_REGION, {layout.SELECTED_GREEN if selected else layout.ROW_EDGE}),
        "selected": selected,
        "city": hq.text(image, ocr, (236, 61, 402, 76), {operations.BLUE}, base.create.COLONY),
        "project": hq.text(image, ocr, (487, 68, 575, 89), {operations.GREEN, layout.TEXT_GOLD}, project,
                           alternate="COLONY POX" if project == "COLONY POD" else None),
        "project_cost": int(ratio[2]),
    }
    if step.get("off", False):
        paint["status"] = hq.text(image, ocr, (235, 82, 385, 98), {operations.BLUE}, "GOVERNOR OFF")
    return paint, {"amount": int(ratio[1]), "bounds": bounds}


def report(image, ocr, step):
    hq, layout = base.hq, operations.layout
    row, stock = production_row(image, ocr, step)
    title = hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS")
    footer, reserves = operations.campaign_footer(image, ocr)
    if image.getpixel((206, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Classic Governor report is not on Production")
    paint = {"title": title, "row": row, "campaign_footer": footer}
    if step["view"] == "settings":
        paint["settings"] = settings(image, ocr, not step.get("off", False), step.get("multiple", False))
    else:
        paint["controls"] = [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS]
        paint["panes"] = {name: hq.bounds(image, region, {color}) for name, (region, color) in layout.PANES.items()}
        paint["governor"] = operations.lower_tabs(image, ocr, "governor")
    return {"paint": paint, "private": {"reserves": reserves, "stock": stock}}


def projected_strip(image, ocr, active, objectives):
    if len(objectives) <= 1:
        return governor.strip(image, ocr, active, objectives[0] if objectives else None)
    # Each control still has its observed original palette with two checked objectives.
    measured = {}
    for control, area, normal in base.city.UPPER_CONTROLS[:7]:
        if control in governor.OBJECTIVES:
            name = governor.OBJECTIVES[control]
            selected = sum(pixel in governor.HIGHLIGHT for pixel in image.crop(area).getdata()) > 500
            if selected != (name in objectives):
                raise base.vision.VisionError(f"Classic city multiple-priority highlight differs for {name}")
            left, _, right, _ = area
            colors = governor.HIGHLIGHT if selected else normal
            ink = base.edit.BLACK if selected else governor.ORANGE_TEXT
            measured[control] = {
                "label": base.hq.text(image, ocr, (left + 8, 74, right - 6, 90), {ink}, name),
                "bounds": base.hq.bounds(image, area, colors), "selected": selected,
            }
        elif control == "governor":
            if sum(pixel in normal for pixel in image.crop(area).getdata()) <= 500 or not active:
                raise base.vision.VisionError("Classic city Governor is inactive with multiple priorities")
            measured[control] = {
                "label": base.hq.text(image, ocr, (436, 74, 590, 90), {base.edit.BLACK}, "GOVERNOR"),
                "bounds": base.hq.bounds(image, area, normal), "enabled": True,
            }
        else:
            measured[control] = {"bounds": base.hq.bounds(image, area, normal)}
    return measured


def city_after_settings(image, ocr, step):
    if image.getpixel((321, 306)) not in base.city.city.SELECTED_TAB:
        raise base.vision.VisionError("Classic Governor city is not on Resource")
    paint = {
        "governor": projected_strip(image, ocr, step["active"], step.get("objectives", [])),
        "base": base.city.glyph(image, ocr, (396, 585, 633, 618), base.city.city.TITLE, base.create.COLONY),
        "year": base.city_year(image, ocr),
        "project": base.city.glyph(image, ocr, (20, 640, 128, 657), (53, 61, 115), "COLONY POD"),
        "production_grid": base.hq.bounds(image, (15, 657, 129, 724), governor.GRID_COLORS),
        "ok": base.edit.editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
        "population": base.population_badge(image, ocr, (460, 145, 482, 169), 1),
        "inhabitants": base.citizen_portraits(image, 1),
        "queue_rows": [base.hq.bounds(image, (147, y, 234, y + 14), {(36, 91, 110)}) for y in range(600, 699, 14)],
    }
    private = base.city_production_readback(image, ocr)
    private["reserves"] = base.home.city_guards(image, ocr)["city_reserves"]
    return {"paint": paint, "private": private}


def observe(image, ocr, step):
    view = step["view"]
    if view in ("settings", "report"):
        return report(image, ocr, step)
    if view == "city-after-settings":
        return city_after_settings(image, ocr, step)
    return governor.observe(image, ocr, step)


def capture(driver, ocr, folder, config, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Advanced Governor differs from prior original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {"anchor": governor.map_anchor(image, ocr), "tile": base.create.tile_view(image, ocr),
                   "reserves": base.hq.map_reserves(image, ocr)[1]["amount"]}
    trace, private = [], {}
    for step in config["steps"]:
        base.moves.execute(driver, step["actions"])
        identity = step["id"]
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png", lambda image: observe(image, ocr, step))
        raw = point.pop("private")
        private[identity] = raw
        reserves = raw["reserves"]
        if (reserves["amount"] if isinstance(reserves, dict) else reserves) != opening["reserves"]:
            raise ProtocolError(f"Classic Advanced Governor changed treasury at {identity}")
        if "tile" in raw:
            anchor = raw["map_anchor"]
            if raw["tile"] != opening["tile"] or any(anchor[k] != opening["anchor"][k] for k in ("caption", "base_marker")):
                raise ProtocolError(f"Classic Advanced Governor moved the selected tile or base at {identity}")
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    if trace[:2] != accepted["trace"][:2]:
        raise ProtocolError("Classic Advanced Governor differs from original city Tour and default city")
    if private["cancelled-report"]["stock"] != private["selected-report"]["stock"]:
        raise ProtocolError("Classic Advanced Governor Cancel did not preserve original production stock")
    (folder / "private-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {
        "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
        "preserved": {"selected_tile": True, "map_base_anchor": True, "treasury": True},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic Advanced Governor case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(PREFIX), read_json(governor.CASES))[config["governor_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-advanced-governor-", dir=args.artifacts))
    print(f"Private original Advanced Governor frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        result = capture(driver, ocr, folder, config, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial, ocr_version=ocr.version,
                        ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic Advanced Governor recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
