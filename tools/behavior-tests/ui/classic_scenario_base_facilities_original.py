#!/usr/bin/env python3
"""Record the original Classic facility editor and Recycling Tanks resource refresh."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_scenario_base_minerals_original as minerals
from ui import classic_scenario_base_population_original as base


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-scenario-base-facilities.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-scenario-base-population.json"
FRAME = {base.edit.editor.OUTLINE}
NAMES = (
    "HEADQUARTERS", "CHILDREN'S CRECHE", "RECYCLING TANKS", "PERIMETER DEFENSE", "TACHYON FIELD",
    "RECREATION COMMONS", "ENERGY BANK", "NETWORK NODE", "BIOLOGY LAB", "SKUNKWORKS",
    "HOLOGRAM THEATRE", "PARADISE GARDEN",
)
SCROLL = {(53, 61, 115), (17, 50, 79)}
FACILITY_INK = {(59, 111, 128)}
RESOURCES = (("nutrients", base.FOOD), ("minerals", base.MINERALS), ("energy", (224, 156, 28)))


def fingerprint():
    digest = hashlib.sha256(minerals.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def facility_list(image, ocr, installed):
    rows = [base.hq.text(image, ocr, (715, 124, 840, 138), FACILITY_INK, "HEADQUARTERS")]
    if installed:
        rows.append(base.hq.text(image, ocr, (715, 138, 840, 152), FACILITY_INK, "RECYCLING TANKS"))
    below = (715, 152 if installed else 138, 840, 222)
    if FACILITY_INK & set(image.crop(below).getdata()):
        raise base.vision.VisionError("Classic visible facility list contains unexpected extra paint")
    return {
        "title": base.hq.text(image, ocr, (715, 103, 841, 120), {(53, 61, 115)}, "BASE FACILITIES"),
        "rows": rows,
    }


def facility_inventory(image, ocr, installed, focus, tooltip_visible):
    editor = base.edit.editor
    tooltip_region = (650, 279, 910, 300)
    white = {(255, 255, 255)}
    has_tooltip = bool(white & set(image.crop(tooltip_region).getdata()))
    if has_tooltip != tooltip_visible:
        raise base.vision.VisionError("Classic Edit Base tooltip visibility differs")
    rows = []
    for index, name in enumerate(NAMES):
        top = 269 + index * 19
        selected = image.getpixel((740, top + 7)) in editor.SELECTED
        if selected != (index == focus):
            raise base.vision.VisionError(f"Classic Facility Editor selection differs at {name}")
        status = "PRESENT" if index == 0 or (index == 2 and installed) else "NOT AVAILABLE"
        alternate = {1: "CHILDREN’S CRECHE", 6: "ENERAY BANK"}.get(index)
        tooltip_covers_status = has_tooltip and index < 2
        rows.append({
            "label": base.hq.text(image, ocr, (130, top + 2, 650, top + 16), {base.edit.BLACK}, name, alternate),
            "status": None if tooltip_covers_status else
            base.hq.text(image, ocr, (760, top + 2, 875, top + 16), {base.edit.BLACK}, status),
            "bounds": base.hq.bounds(image, (124, top, 876, top + 18), editor.SELECTED if selected else editor.NORMAL),
            "selected": selected,
        })
    return {
        "title": editor.label(image, ocr, (380, 235, 645, 260), "EDIT FACILITIES (GAIA'S LANDING)"),
        "title_frame": base.hq.bounds(image, (116, 233, 908, 263), FRAME),
        "list_frame": base.hq.bounds(image, (121, 265, 899, 500), FRAME),
        "rows": rows,
        "scrollbar": {
            "up": base.hq.bounds(image, (876, 272, 895, 288), SCROLL),
            "track": base.hq.bounds(image, (876, 290, 895, 476), SCROLL | {base.edit.BLACK}),
            "thumb": base.hq.bounds(image, (876, 290, 895, 476), SCROLL),
            "down": base.hq.bounds(image, (876, 477, 895, 493), SCROLL),
        },
        "buttons": {
            "toggle": editor.button(image, ocr, (123, 507, 510, 534), (282, 511, 354, 530), "TOGGLE"),
            "done": editor.button(image, ocr, (512, 507, 898, 534), (672, 511, 733, 530), "DONE"),
        },
        "tooltip": base.hq.text(image, ocr, tooltip_region, white,
                                "EDIT: EDIT THIS BASE WHEN CREATING A SCENARIO") if has_tooltip else None,
    }


def city_intakes(image, ocr):
    labels, values = {}, {}
    for index, (name, color) in enumerate(RESOURCES):
        y = 332 + 21 * index
        labels[name] = base.hq.text(image, ocr, (322, y, 448, y + 15), {color}, name.upper())
        raw, bounds = base.hq.lab.text_from_palette(image, ocr, (454, y, 479, y + 15), {color}, (3, 4, 5))
        if len(raw) != 3 or not raw.isdecimal():
            raise base.vision.VisionError(f"Classic Facility Editor city intake reads {raw!r} in {name}")
        values[name] = {"amount": int(raw), "bounds": bounds}
    return labels, values


def observe(image, ocr, menu_ocr, step):
    view = step["view"]
    if view == "map":
        return minerals.map_readback(image, ocr)
    if view == "facility-editor":
        installed = step.get("installed", False)
        paint = {
            "inventory": facility_inventory(image, ocr, installed, step.get("focus", 0), step.get("tooltip", False)),
            "facilities": facility_list(image, ocr, installed),
            "population": base.population_badge(image, ocr, (460, 145, 482, 169), 1),
            "project": base.city.glyph(image, ocr, (20, 640, 128, 657), (53, 61, 115), "FORMERS"),
            "stock_grid": minerals.stock_grid(image, 12),
        }
        return {"paint": paint, "private": {}}
    if view in ("city", "city-facilities"):
        result = base.observe(image, ocr, menu_ocr, {**step, "view": "city"})
        labels, amounts = city_intakes(image, ocr)
        result["private"]["intakes"] = amounts
        if view == "city-facilities":
            result["paint"]["facilities"] = facility_list(image, ocr, step.get("installed", False))
            result["paint"]["intakes"] = labels
            result["paint"]["stock_grid"] = minerals.stock_grid(image, 12)
        return result
    return base.observe(image, ocr, menu_ocr, step)


def capture(driver, ocr, menu_ocr, folder, config, accepted):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic facilities differ from the prior original landing")
    with ocr.Image.open(folder / "map-after-close.png") as file:
        image = file.convert("RGB")
        opening = {
            "tile": base.create.tile_view(image, ocr), "reserves": base.hq.map_reserves(image, ocr)[1]["amount"],
            "map_anchor": minerals.starting_base_anchor(image, ocr),
        }
    trace, private = [], {}
    for step in config["steps"]:
        base.moves.execute(driver, step["actions"])
        if "move" in step:
            subprocess.run(["xdotool", "mousemove", *map(str, step["move"])], env=driver.env, check=True, timeout=10)
        identity = step["id"]
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                     lambda image: observe(image, ocr, menu_ocr, step))
        details = point.pop("private")
        private[identity] = details
        if "reserves" in details:
            reserves = details["reserves"]
            if (reserves["amount"] if isinstance(reserves, dict) else reserves) != opening["reserves"]:
                raise ProtocolError(f"Original Facility Editor changed treasury at {identity}")
        if "tile" in details and (details["tile"] != opening["tile"] or details["map_anchor"] != opening["map_anchor"]):
            raise ProtocolError(f"Original Facility Editor changed the selected tile or base location at {identity}")
        if step["view"] == "city-facilities":
            starting = private["editor-city"]["intakes"]
            deltas = {kind: intakes["amount"] - starting[kind]["amount"] for kind, intakes in details["intakes"].items()}
            if set(deltas.values()) != {step["intake_delta"]}:
                raise ProtocolError(f"Original Facility Editor city intake deltas differ at {identity}: {deltas}")
            for kind, label in point["paint"]["intakes"].items():
                point["paint"]["intakes"][kind] = {"label": label, "change_from_start": deltas[kind]}
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    if trace[:9] != accepted["trace"][:9]:
        raise ProtocolError("Classic facilities differ from the prior original city and editor activation")
    (folder / "private-readbacks.json").write_text(json.dumps({"opening": opening, **private}, indent=2) + "\n")
    return {
        "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "prefix": prefix, "trace": trace,
        "preserved": {"selected_tile": True, "map_base_anchor": True, "visible_treasury": True},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic Facility Editor case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(PREFIX), read_json(base.CASES))[config["city_editor_prefix"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-base-facilities-", dir=args.artifacts))
    print(f"Private original facility frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        menu_ocr = base.edit.menus.glyphs.IngameMenuVision()
        close.callback(menu_ocr.close)
        driver = base.landing.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        result = capture(driver, ocr, menu_ocr, folder, config, accepted)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic Facility Editor recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
