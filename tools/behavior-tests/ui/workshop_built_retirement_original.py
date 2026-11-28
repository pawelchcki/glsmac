#!/usr/bin/env python3
"""Observe original Retire for a built and currently produced Laser Squad."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import social_engineering_original as social
from ui import spatial
from ui import starvation_dialog_original as notices
from ui import workshop_built_retirement_contract as contract
from ui import workshop_obsolete_original as workshop
from ui import workshop_quote_locations_original as quote
from ui.vision import VisionError, consensus


STARTUP = workshop.STARTUP
STOCK = workshop.STOCK
SPECIAL = workshop.SPECIAL
CASES = Path(__file__).resolve().parent / "cases/design-workshop-built-retirement.json"


def fingerprint():
    digest = hashlib.sha256(workshop.fingerprint().encode("ascii") + quote.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__), Path(social.__file__), Path(notices.__file__), CASES):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def native_state(driver, screen):
    state, prototypes = workshop.state(driver, screen)
    memory = STARTUP.NativeMemory(driver)
    try:
        state["energy"] = {str(owner): memory.image_word(social.FACTION_ENERGY + owner * social.FACTION_STRIDE, signed=True)
                           for owner in range(1, 8)}
    finally:
        memory.close()
    return state, prototypes


def retirement_dialog(image, ocr):
    element = workshop.naval.element
    bounds = workshop.naval.bounds
    text = notices.NoticeVision(ocr).text

    def ink(identity, region, parent, black=False):
        label = text(image, region, black=black).replace("“", '"').replace("”", '"')
        color = SPECIAL.BLACK if black else SPECIAL.BLUE
        return element(identity, "text", label, bounds(image, region, {color}), "glyph-pixels", parent)

    caption = ink("caption", (355, 270, 670, 287), "caption-panel")
    outline = bounds(image, (160, 251, 862, 513), {quote.GREEN_OUTLINE})
    rows = [
        element("dialog", "dialog", caption["label"], outline, "painted-outline"),
        element("caption-panel", "panel", "Caption", bounds(image, (174, 263, 848, 292), {quote.GREEN_OUTLINE}),
                "painted-frame", "dialog"),
        caption,
        element("portrait", "image", "Chief Engineer illustration", bounds(image, (175, 291, 381, 416),
                {quote.PORTRAIT_OUTLINE}), "painted-frame", "dialog"),
        element("warning-panel", "panel", "Retirement warning", bounds(image, (381, 291, 849, 366),
                {quote.GREEN_OUTLINE}), "painted-frame", "dialog"),
        ink("warning-0", (385, 296, 845, 317), "warning-panel"),
        ink("warning-1", (385, 317, 845, 337), "warning-panel"),
    ]
    for name, y, bottom, sample, label_box in (
        ("decline", 425, 448, 437, (184, 429, 419, 447)),
        ("confirm", 448, 472, 453, (184, 451, 419, 467)),
    ):
        label = ink(f"{name}-label", label_box, name, black=True)
        selected = image.getpixel((800, sample)) in quote.CHOICE_HIGHLIGHT
        box = (174, y, 848, bottom)
        rows.extend((
            element(name, "option", label["label"], bounds(image, box, spatial.CONTROL_FILL),
                    "painted-control", "dialog", selected=selected),
            label,
        ))
        if selected:
            rows.append(element("choice-highlight", "selection-highlight", label["label"],
                                bounds(image, box, quote.CHOICE_HIGHLIGHT), "painted-highlight", name))
    ok = ink("ok-label", (494, 481, 527, 497), "ok", black=True)
    rows.extend((element("ok", "button", ok["label"], bounds(image, (174, 476, 848, 501), spatial.CONTROL_FILL),
                         "painted-control", "dialog"), ok))
    return rows


def workshop_locations(image, ocr, current, native_geometry):
    naval = workshop.naval
    stock_ui = SPECIAL.NESTED
    rows = [
        SPECIAL.glyph(image, ocr, "preview", (385, 203, 638, 227), STOCK.WORKSHOP_TEXT, "workshop"),
        SPECIAL.glyph(image, ocr, "status", (309, 646, 708, 673), STOCK.WORKSHOP_TEXT, "workshop"),
    ]
    if current["design"] is not None:
        rows.extend(workshop.design_card(image, ocr, False))
        if current["draft"]["slot"] == 64:
            rows.extend((
                SPECIAL.glyph(image, ocr, "in-use", (127, 609, 244, 623), naval.geometry.GREEN, "workshop"),
                SPECIAL.glyph(image, ocr, "in-production", (127, 623, 244, 638), naval.geometry.GREEN, "workshop"),
            ))
    else:
        selected = [cell for cell in stock_ui.roster_cells(image, image.load()) if cell["highlighted"]]
        if len(selected) != 1:
            raise VisionError("Original built Retire has no unique reclaimed roster cell")
        cell, = selected
        left, top, right, _ = cell["bounds"]
        region = (left + 3, top + 2, right - 3, top + 14)
        label = naval.text(image, region, stock_ui.ROSTER_GLYPH, ocr)
        rows.extend((
            naval.element("design-card", "option", label, cell["bounds"], "painted-frame", "workshop", selected=True),
            naval.element("design-card-label", "text", label, naval.bounds(image, region, {stock_ui.ROSTER_GLYPH}),
                          "glyph-pixels", "design-card"),
        ))
    window, local = native_geometry
    x, y, _, _ = window["client_bounds"]
    for name, region in (("retire", (674, 488, 781, 510)), ("done", (242, 514, 349, 536))):
        left, top, right, bottom = naval.bounds(image, region, spatial.CONTROL_FILL)
        frame = workshop.workshop_geometry.geometry.translate_rect(local[name], x, y)
        if [left, top, right, bottom] != frame:
            raise VisionError("Original built Retire button paint differs from native bounds")
        caption = SPECIAL.glyph(image, ocr, f"{name}-label", (left + 4, top + 2, right - 4, bottom - 2),
                                SPECIAL.BLACK, name)
        rows.extend((
            naval.element(name, "button", caption["label"], frame, "native-rect-and-paint", "workshop"),
            caption,
        ))
    return naval.geometry.grouped(rows, "Measured original Retire control and design", "workshop")


def map_locations(image, ocr):
    naval = workshop.naval
    rows = [
        SPECIAL.glyph(image, ocr, identity, region, color, "map")
        for identity, region, color in (
            ("map-unit", (31, 638, 112, 655), naval.geometry.GREEN),
            ("map-base", (425, 231, 602, 247), (16, 228, 0)),
            ("year", (784, 726, 901, 741), naval.geometry.TEAL),
            ("credits", (784, 741, 898, 756), naval.geometry.TEAL),
        )
    ]
    color = (16, 228, 0)
    region = (425, 247, 602, 262)
    mask = STOCK.label_mask(image, region, color, ocr)
    if mask is None:
        raise VisionError("Original built Retire has no painted project at the city")
    readings = [
        ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS))
        .strip("([{)]} ").replace("STOCKOILE", "STOCKPILE")
        for scale in (2, 3, 4)
    ]
    rows.append(naval.element("map-project", "text", consensus(readings), naval.bounds(image, region, {color}),
                              "glyph-pixels", "map"))
    for row in rows:
        if row["id"] == "credits":
            row["label"] = row["label"].replace("ENEROY:", "ENERGY:")
    return naval.geometry.grouped(rows, "Measured original Retire outcome at Gaia's Landing", "map")


def render_state(image, vision, screen, current, native_geometry):
    if image.size != (1024, 768):
        raise VisionError("Original built Retire requires the unscaled viewport")
    ocr = vision.vision
    if screen == "workshop":
        elements = workshop_locations(image, ocr, current, native_geometry)
    elif screen == "dialog":
        elements = retirement_dialog(image, ocr)
    else:
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        elements = map_locations(image, ocr)
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": elements}


def observe(driver, frame, vision, step, baseline):
    previous = None
    last_error = None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            current, prototypes = native_state(driver, step.screen)
            others = [row for row in prototypes if row["slot"] != 64]
            if baseline is not None and others != baseline:
                raise ProtocolError("Original built Retire changed other prototype rows")
            geometry = workshop.workshop_geometry.native_bounds(driver) if step.screen == "workshop" else None
            with vision.Image.open(frame) as source:
                locations = render_state(source.convert("RGB"), vision, step.screen, current, geometry)
            point = {"action": step.action, "locations": locations, **current}
            contract.validate_point(point, step)
        except (ProtocolError, VisionError, ValueError) as error:
            previous = None
            last_error = error
        else:
            if point == previous:
                return point, others
            previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original built Retire did not settle at {step.action}: {last_error}")


def capture(driver, observer, vision, directory):
    production = workshop.production
    source = production.creation.apply_source_fixture(driver)
    terrain = STARTUP.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    production.capture(driver, observer, vision, directory)
    trace = []
    baseline = None
    for step in contract.STEPS:
        if isinstance(step.control, str):
            STARTUP.base.raw_key(driver, step.control)
        elif step.control:
            driver.click(*step.control)
        point, others = observe(driver, directory / f"{step.action}.png", vision, step, baseline)
        if baseline is None:
            baseline = others
        trace.append(point)
        (directory / "retire-trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    output = {"trace": trace}
    contract.validate_output(output)
    return terrain, source, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    case, = load_request()["cases"]
    contract.validate_case(case)
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-built-retire-", dir=args.artifacts))
    print(f"Private original built Retire artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, source, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original built Retire observer changed during capture")
        metadata = dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        map_sha256=hashlib.sha256(terrain).hexdigest(), gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original built Retire failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
