#!/usr/bin/env python3
"""Measure original classic Gaian Security Nexus paint and selection."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import base_operations_locations_original as controls
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import ingame_menu_locations_original as menu
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-military-nexus.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-landing-locations.json"
FILTERS = (
    ("land", "LAND UNITS", "1-0-0", 598, 613),
    ("naval", "NAVAL UNITS", "0-0-0", 613, 627),
    ("air", "AIR UNITS", "0-0-0", 627, 642),
    ("non-combat", "NON-COMBAT UNITS", "0-1-0", 642, 656),
    ("all", "ALL UNITS", "1-1-0", 658, 676),
)
ROWS = {
    "FORMERS": ("formers", "PLANTING/TERRAFORMING", None, (0, 1, 0)),
    "SCOUT PATROL": ("scout", "EXPLORE/DEFENSE, 1/1/1", "EXPLORE/BEFENSE, 1/1/1", (1, 0, 0)),
}
FLAG_COLORS = {(0, 235, 0), (0, 255, 0)}
RANK_COLORS = (controls.ROW_EDGE, controls.SELECTED_GREEN)


def fingerprint():
    digest = hashlib.sha256(hq.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX, Path(controls.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def filter_panel(image, ocr, active):
    entries = []
    for identity, name, tally, top, bottom in FILTERS:
        selected = hq.BRIGHT in set(image.crop((11, top, 125, bottom)).getdata())
        if selected != (identity == active):
            raise vision.VisionError("Classic Security Nexus filter focus differs")
        color = {hq.BRIGHT if selected else hq.GREEN}
        label = hq.text(image, ocr, (11, top, 125, bottom), color, name)
        totals = hq.text(image, ocr, (200, top, 239, bottom), color, tally)
        entries.append({"id": identity, "label": label, "totals": totals, "selected": selected,
                        "glyph_span": pixels.union([label["bounds"], totals["bounds"]])})
    return {
        "frame": hq.bounds(image, (2, 566, 244, 763), hq.FRAME),
        "title": hq.text(image, ocr, (76, 573, 170, 594), {hq.BLUE}, "UNIT TYPES"),
        "entries": entries,
    }


def unit_rows(image, ocr, step):
    # A row has two long horizontal strokes in either the neutral or selected
    # palette. Sampling empty columns excludes the unit and label glyphs.
    strokes = []
    for y in range(31, 502):
        color = image.getpixel((350, y))
        if color in RANK_COLORS and all(image.getpixel((x, y)) == color for x in (390, 560, 701)):
            strokes.append((y, color))
    if len(strokes) % 2:
        raise vision.VisionError("Classic Security Nexus row outlines are incomplete")
    result = []
    for (top, color), (bottom, edge) in zip(strokes[::2], strokes[1::2]):
        if color != edge or bottom - top != 40:
            raise vision.VisionError("Classic Security Nexus row shape differs")
        label, glyphs = hq.lab.text_from_palette(image, ocr, (250, top + 8, 400, top + 30),
                                                 {hq.GREEN}, (3, 4, 5))
        if label not in ROWS:
            raise vision.VisionError(f"Unexpected classic Security Nexus design: {label!r}")
        identity, role, role_ocr, numbers = ROWS[label]
        active, production, lost = numbers
        y1, y2 = top + 9, top + 29
        counts = {
            "active": hq.text(image, ocr, (669, y1, 724, y2), {hq.BRIGHT}, f"{active} ACTIVE,"),
            "production": hq.text(image, ocr, (723, y1, 770, y2), {hq.GREEN}, f"{production} PROD,",
                                  alternate="0 PROX," if production == 0 else None, scales=(4, 5, 6)),
            "lost": hq.text(image, ocr, (770, y1, 818, y2), {(255, 0, 0)}, f"{lost} LOST"),
        }
        result.append({
            "id": identity, "selected": color == controls.SELECTED_GREEN,
            "bounds": hq.bounds(image, (190, top, 834, bottom + 1), {color}),
            "name": {"label": label, "bounds": glyphs},
            "role": hq.text(image, ocr, (518, y1, 663, y2), {hq.GREEN}, role, alternate=role_ocr),
            "counts": counts,
            "flag": hq.bounds(image, (196, top + 2, 212, top + 19), FLAG_COLORS),
            "sprite": spatial.measure_bounds(image, (201, top + 4, 245, bottom),
                                             lambda pixel: max(pixel) > 100 and pixel not in FLAG_COLORS),
        })
    if ([row["id"] for row in result] != step["rows"] or
            [row["id"] for row in result if row["selected"]] != step["selected"]):
        raise vision.VisionError("Classic Security Nexus visible rows or selection differ")
    return result


def security_report(image, ocr, step):
    footer = []
    for identity, region in (("datalinks", (263, 509, 512, 532)), ("close", (512, 509, 762, 532))):
        footer.append(controls.control_geometry(image, ocr, identity, "button", region))
    automation = []
    for identity, top in (("select-all", 599), ("automate-units", 621), ("cancel-orders", 643)):
        automation.append(controls.control_geometry(image, ocr, identity, "button", (784, top - 1, 1014, top + 21)))
    if any(paint["label"]["text"] != paint["id"].upper().replace("-", " ") for paint in (*footer, *automation)):
        raise vision.VisionError("Classic Security Nexus button text differs")
    return {
        "title": hq.text(image, ocr, (420, 6, 610, 28), {hq.BLUE}, "GAIAN SECURITY NEXUS"),
        "panes": {
            "heading": hq.bounds(image, (188, 4, 836, 31), hq.FRAME),
            "unit-list": hq.bounds(image, (188, 29, 837, 505), hq.FRAME),
            "footer": hq.bounds(image, (261, 506, 763, 533), {(49, 78, 44)}),
            "summary": hq.bounds(image, (263, 578, 763, 682), hq.FRAME),
        },
        "rows": unit_rows(image, ocr, step),
        "buttons": footer,
        "filters": filter_panel(image, ocr, step["filter"]),
        "automation": {
            "title": hq.text(image, ocr, (830, 573, 975, 595), {hq.BLUE}, "AUTOMATE UNITS"),
            "frame": hq.bounds(image, (778, 566, 1022, 764), hq.FRAME),
            "buttons": automation,
        },
        "summary": {
            "title": hq.text(image, ocr, (429, 582, 677, 602), {hq.BLUE}, "GAIAN SECURITY NEXUS, M.Y. 2101"),
            "faction_emblem": spatial.measure_bounds(image, (277, 594, 346, 661),
                                                     lambda pixel: pixel not in {(0, 0, 0), (13, 23, 36)}),
        },
        "report_icons": hq.report_icons(image, 5),
    }


def map_state(image, ocr):
    energy, reserves = hq.map_reserves(image, ocr)
    scout = {
        "name": hq.text(image, ocr, (33, 638, 118, 656), {hud.GREEN_TEXT}, "SCOUT PATROL"),
        "moves": hq.text(image, ocr, (12, 695, 78, 710), {hud.GREEN_TEXT}, "MOVES: 1", scales=(4, 5, 6)),
        "order": hq.text(image, ocr, (10, 708, 95, 726), {hud.GREEN_TEXT}, "NO ORDERS", scales=(4, 5, 6)),
    }
    private = {"reserves": reserves, "tile_panel_sha256": hashlib.sha256(image.crop((143, 572, 239, 696)).tobytes()).hexdigest()}
    return {"paint": landing.read_map(image, ocr, pixels, hud), "scout": scout, "energy": energy, "private": private}


def view(image, ocr, menu_ocr, step):
    if step["view"] == "hq":
        paint = menu.observe(image, menu_ocr)
        if (not paint["child"] or paint["child"]["parent_index"] != 1 or not
                any(row.get("label") == "MILITARY COMMAND NEXUS..." for row in paint["child"]["rows"])):
            raise vision.VisionError("Classic Headquarters Military Command Nexus command is missing")
        return {"paint": paint}
    if step["view"] == "report":
        return {"paint": security_report(image, ocr, step)}
    return map_state(image, ocr)


def dispatch(driver, step):
    if "double" in step:
        subprocess.run(["xdotool", "mousemove", *map(str, step["double"]), "sleep", ".20", "click",
                        "--repeat", "2", "--delay", "140", "1", "sleep", ".20", "mousemove", "10", "10"],
                       env=driver.env, check=True, timeout=10)
    for x, y in step.get("clicks", []):
        driver.click(x, y)
        if len(step["clicks"]) > 1:
            time.sleep(.35)


def capture(driver, ocr, menu_ocr, folder, config, expected_prefix):
    prefix = json.loads(json.dumps(landing.capture(driver, ocr, folder, pixels, hud)))
    if prefix != expected_prefix:
        raise ProtocolError("Classic Security Nexus did not reproduce the accepted landing prefix")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        before = map_state(file.convert("RGB"), ocr)
    trace = []
    for step in config["steps"]:
        dispatch(driver, step)
        point = landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                lambda image: view(image, ocr, menu_ocr, step))
        if "private" in point:
            (folder / "private-map-readbacks.json").write_text(
                json.dumps({"opening": before["private"], "returned": point["private"]}, indent=2) + "\n",
            )
            if any(point[field] != value for field, value in before.items()):
                raise ProtocolError("Classic Security Nexus changed the observed map year, Scout, treasury or tile panel")
            point.pop("private")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
            "opening_scout": before["scout"], "opening_energy": before["energy"],
            "preserved": {"scout_status": True, "treasury": True, "tile_panel_paint": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Military Command Nexus case")
    case, = request["cases"]
    expected_prefix = validate_observations(read_json(PREFIX), read_json(landing.CASES))[case["input"]["prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-nexus-", dir=args.artifacts))
    print(f"Private classic Security Nexus frames: {folder}", file=sys.stderr, flush=True)
    ocr = vision.MenuVision()
    menu_ocr = menu.glyphs.IngameMenuVision()
    try:
        driver = landing.classic.ClassicDriver(args.assets, args.wine, folder)
        try:
            result = capture(driver, ocr, menu_ocr, folder, case["input"], expected_prefix)
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
        menu_ocr.close()
    if initial != fingerprint():
        raise ProtocolError("Classic Security Nexus recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
