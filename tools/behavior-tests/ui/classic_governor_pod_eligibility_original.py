#!/usr/bin/env python3
"""Trace the original Classic Governor's Colony Pod eligibility in city production."""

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
from ui import classic_advanced_governor_original as prior


base, governor, operations = prior.base, prior.governor, prior.operations
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-governor-pod-eligibility.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-advanced-governor.json"
PROJECT_COST = {"FORMERS": 20, "SCOUT PATROL": 10, "COLONY POD": 30}
POD_CHECKBOX = 15


def fingerprint():
    digest = hashlib.sha256(prior.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def settings(image, ocr, allowed):
    if allowed:
        return prior.settings(image, ocr, active=True, multiple=False)
    editor = base.edit.editor
    rows = []
    for index, label in enumerate(prior.OPTION_LABELS):
        y = 173 + 22 * index
        marker = (183, y, 204, y + 20)
        selected = image.getpixel((795, y + 8)) in editor.SELECTED
        actual_check = base.edit.LIGHT in set(image.crop(marker).getdata())
        expected = index == 0 or (3 <= index <= 17 and index != POD_CHECKBOX)
        if selected != actual_check or selected != expected:
            raise base.vision.VisionError(f"Classic Colony Pod eligibility checkbox differs at {label}")
        start = 209 if index < 5 else 225
        rows.append({
            "text": base.hq.text(image, ocr, (start, y + 2, 835, y + 20), {base.edit.BLACK}, label,
                                 prior.OCR_ALTERNATES.get(index)),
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
    if step["project"] != "SCOUT PATROL":
        return prior.production_row(image, ocr, step)
    hq, layout = base.hq, operations.layout
    elected = layout.SELECTED_GREEN in set(image.crop((192, 58, 831, 61)).getdata())
    if not elected:
        raise base.vision.VisionError("Classic Governor eligibility report lost the selected city")
    stock, bounds = hq.lab.text_from_palette(image, ocr, (712, 68, 771, 89), {layout.TEXT_GREEN}, (3, 4, 5))
    ratio = re.fullmatch(r"\((\d+)/(\d+)\)", stock)
    if not ratio or int(ratio[2]) != PROJECT_COST["SCOUT PATROL"]:
        raise base.vision.VisionError(f"Classic Governor eligibility report Scout stock differs: {stock!r}")
    return {
        "bounds": hq.bounds(image, layout.ROW_REGION, {layout.SELECTED_GREEN}),
        "selected": elected,
        "city": hq.text(image, ocr, (236, 61, 402, 76), {operations.BLUE}, base.create.COLONY),
        "project": hq.text(image, ocr, (487, 68, 575, 89), {operations.GREEN}, "SCOUT PATROL"),
        "project_cost": int(ratio[2]),
    }, {"amount": int(ratio[1]), "bounds": bounds}


def report(image, ocr, step):
    hq, layout = base.hq, operations.layout
    row, stock = production_row(image, ocr, step)
    title = hq.text(image, ocr, (400, 6, 650, 28), {operations.BLUE}, "GAIAN BASE OPERATIONS")
    footer, reserves = operations.campaign_footer(image, ocr)
    if image.getpixel((206, 38)) not in layout.ACTIVE_FILL:
        raise base.vision.VisionError("Classic Governor eligibility report is not on Production")
    paint = {"title": title, "row": row, "campaign_footer": footer}
    if step["view"] == "settings":
        paint["settings"] = settings(image, ocr, step.get("pods_allowed", True))
    else:
        paint["controls"] = [layout.control_geometry(image, ocr, *control) for control in layout.CONTROLS]
        paint["panes"] = {name: hq.bounds(image, region, {color}) for name, (region, color) in layout.PANES.items()}
        paint["governor"] = operations.lower_tabs(image, ocr, "governor")
    return {"paint": paint, "private": {"reserves": reserves, "stock": stock}}


def city_state(image, ocr, step):
    if image.getpixel((321, 306)) not in base.city.city.SELECTED_TAB:
        raise base.vision.VisionError("Classic Governor eligibility city is not on Resource")
    paint = {
        "base": base.city.glyph(image, ocr, (396, 585, 633, 618), base.city.city.TITLE, base.create.COLONY),
        "governor": governor.strip(image, ocr, True, "EXPLORE" if step.get("explore") else None),
        "project": base.city.glyph(image, ocr, (20, 640, 128, 657), (53, 61, 115), step["project"]),
        "production_pane": base.hq.bounds(image, (4, 567, 136, 762), {base.city.city.OUTLINE}),
        "year": base.city_year(image, ocr),
        "population": base.population_badge(image, ocr, (460, 145, 482, 169), 1),
        "inhabitants": base.citizen_portraits(image, 1),
        "queue_rows": [base.hq.bounds(image, (147, top, 234, top + 14), {(36, 91, 110)})
                       for top in range(600, 699, 14)],
        "ok": base.edit.editor.button(image, ocr, (528, 511, 772, 537), (628, 515, 674, 533), "OK"),
    }
    private = base.city_production_readback(image, ocr)
    private["reserves"] = base.home.city_guards(image, ocr)["city_reserves"]
    return {"paint": paint, "private": private}


def observe(image, ocr, step):
    if step["view"] in ("report", "settings"):
        return report(image, ocr, step)
    if step["view"] == "eligibility-city":
        return city_state(image, ocr, step)
    return governor.observe(image, ocr, step)


def capture(driver, ocr, folder, config, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic Governor eligibility differs from the frozen original landing")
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
            raise ProtocolError(f"Classic Governor eligibility changed treasury at {identity}")
        if "tile" in raw:
            anchor = raw["map_anchor"]
            if raw["tile"] != opening["tile"] or any(anchor[k] != opening["anchor"][k] for k in ("caption", "base_marker")):
                raise ProtocolError(f"Classic Governor eligibility moved the selected tile or base at {identity}")
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    if trace[:6] != accepted["trace"][:6]:
        raise ProtocolError("Classic Governor eligibility differs from the prior original Advanced Settings opening")
    original_stock = private["selected-report"]["stock"]
    if any(private[k]["stock"] != original_stock for k in ("cancelled-report", "denied-report")):
        raise ProtocolError("Classic Governor eligibility changed Formers stock before Explore")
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
        raise ProtocolError("Expected the declared Classic Governor Colony Pod case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(PREFIX), read_json(prior.CASES))[config["settings_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-governor-pod-eligibility-", dir=args.artifacts))
    print(f"Private original Governor Colony Pod frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        result = capture(driver, ocr, folder, config, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic Governor Colony Pod recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
