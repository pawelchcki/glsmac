#!/usr/bin/env python3
"""Record the original base Hurry quote and a stock-credit partial payment."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import first_city_hurry_contract as contract
from ui import spatial
from ui import social_engineering_original as social
from ui import workshop_production_original as production
from ui import workshop_special_locations_original as special
from ui.save_load_locations_original import bounds, element, text, union
from ui.vision import VisionError, consensus


STOCK = special.STOCK
STARTUP = special.STARTUP
CASES = Path(__file__).resolve().parent / "cases/first-city-hurry.json"
CHOICE_SELECTED = {(104, 140, 196), (120, 164, 212)}
INPUT_SELECTED = (100, 81, 63)


def fingerprint():
    digest = hashlib.sha256(special.fingerprint().encode("ascii") + production.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), Path(social.__file__), Path(production.__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def native_state(driver):
    world = STARTUP.native(driver)
    city = production.gaian_base(world)
    memory = STARTUP.NativeMemory(driver)
    try:
        energy = {str(i): memory.image_word(social.FACTION_ENERGY + i * social.FACTION_STRIDE, signed=True)
                  for i in range(1, 8)}
        modal = memory.image_word(STOCK.MODAL_STATE, signed=True)
    finally:
        memory.close()
    return world, {"energy": energy, "modal_state": modal, "project_id": city["project_id"],
                   "raw_minerals": city["raw_minerals"]}


def quote_line(image, ocr):
    box = (209, 337, 811, 357)
    mask = STOCK.label_mask(image, box, special.BLUE, ocr)
    if mask is None:
        raise VisionError("Original Hurry quote has no body text")
    readings = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS))
                .replace("’", "'") for scale in (4, 5, 6)]
    return element("line-1", "text", consensus(readings), bounds(image, box, {special.BLUE}),
                   "glyph-pixels", "quote-body")


def dialog_header(image, ocr, outline_scope, panel_scope, title_scope):
    title = special.glyph(image, ocr, "title", title_scope, special.BLUE, "title-panel")
    return [
        element("dialog", "dialog", title["label"], special.dialog_outline(image, outline_scope), "painted-outline"),
        element("title-panel", "panel", "Title panel", bounds(image, panel_scope, {special.OUTLINE}),
                "painted-frame", "dialog"),
        title,
    ]


def quote(image, ocr):
    records = dialog_header(image, ocr, (192, 290, 832, 478), (204, 302, 820, 332), (399, 307, 621, 327))
    first = quote_line(image, ocr)
    records.extend((
        element("quote-body", "panel", "Quote text", bounds(image, (204, 332, 820, 383), {special.OUTLINE}),
                "painted-frame", "dialog"),
        first,
        special.glyph(image, ocr, "line-2", (209, 357, 811, 376), special.BLUE, "quote-body"),
    ))
    values = re.search(r"ENERGY COST OF (\d+)\. WE HAVE (\d+)$", first["label"])
    if records[2]["label"] != "OPERATIONS DIRECTOR" or values is None:
        raise VisionError("Original Hurry full payment quote text is incomplete")
    selected = []
    for i, (box, ink, sample) in enumerate((
        ((207, 384, 814, 407), (215, 388, 415, 405), (800, 394)),
        ((207, 407, 814, 432), (215, 410, 430, 427), (800, 416)),
    )):
        identity = f"choice-{i}"
        label = special.glyph(image, ocr, f"{identity}-label", ink, special.BLACK, identity)
        active = image.getpixel(sample) in CHOICE_SELECTED
        if active:
            selected.append(i)
        records.extend((
            element(identity, "option", label["label"], bounds(image, box, spatial.CONTROL_FILL),
                    "painted-control", "dialog", selected=active),
            label,
        ))
    if len(selected) != 1:
        raise VisionError("Original Hurry quote lacks one highlighted choice")
    records.extend(special.buttons(image, ocr, (("ok", (207, 434, 814, 462), (481, 442, 537, 456)),)))
    return {"full_cost_energy": int(values[1]), "available_energy": int(values[2]), "selected": selected[0]}, records


def payment(image, ocr):
    records = dialog_header(image, ocr, (192, 320, 832, 447), (204, 331, 820, 364), (370, 335, 653, 358))
    values = re.fullmatch(r"ENTER PAYMENT AMOUNT \((\d+)-(\d+)\)", records[2]["label"])
    if values is None:
        raise VisionError("Original Hurry payment range was not readable")
    records.extend((
        element("payment-panel", "panel", "Payment field panel", bounds(image, (205, 364, 816, 400), {special.OUTLINE}),
                "painted-frame", "dialog"),
        special.glyph(image, ocr, "payment-label", (213, 372, 281, 391), STOCK.WORKSHOP_TEXT, "payment-panel"),
    ))
    selected = special.NESTED.measure_glyph(image, (281, 370, 306, 396), INPUT_SELECTED)
    if selected is not None:
        records.append(element("input-selection", "text-selection", "Selected payment value", selected,
                               "painted-highlight", "payment-panel", selected=True))
    ink = (285, 374, 299, 387) if selected is not None else (280, 372, 307, 389)
    color = special.BLACK if selected is not None else STOCK.WORKSHOP_TEXT
    number = special.glyph(image, ocr, "payment-value", ink, color, "input-selection" if selected else "payment-panel")
    records.append(number)
    if not number["label"].isdigit():
        raise VisionError("Original Hurry payment field displayed no readable amount")
    records.extend(special.buttons(image, ocr, (
        ("ok", (208, 406, 511, 433), (332, 414, 382, 428)),
        ("cancel", (511, 406, 815, 433), (617, 414, 710, 428)),
    )))
    return {"minimum": int(values[1]), "maximum": int(values[2]), "value": int(number["label"])}, records


def base_panel(image, vision):
    render = production.read_render(image, "open-base", {"modal_state": 0, "workshop_open": False}, vision)
    ocr = vision.vision
    turns_box, turns_color = (28, 724, 113, 744), (68, 100, 160)
    turns = text(image, turns_box, turns_color, ocr)
    result = re.fullmatch(r"TURNS: (\d+)", turns)
    if result is None:
        raise VisionError("Original Hurry base panel has no readable turn estimate")
    energy = special.glyph(image, ocr, "credits", (224, 471, 251, 488), STOCK.WORKSHOP_TEXT, "base")
    if not energy["label"].isdigit():
        raise VisionError("Original Hurry base panel has no readable credit balance")
    render.update(turns=int(result[1]), credits=int(energy["label"]))
    hurry = special.glyph(image, ocr, "hurry-label", (148, 740, 228, 753), special.BLACK, "hurry")
    records = [
        element("base-name", "text", render["base_name"], bounds(image, (396, 585, 633, 616), {(16, 228, 0)}),
                "glyph-pixels", "base"),
        element("current-project", "text", render["production"], bounds(image, (10, 637, 135, 654), {(53, 61, 115)}),
                "glyph-pixels", "base"),
        element("turn-estimate", "text", turns, bounds(image, turns_box, {turns_color}), "glyph-pixels", "base"),
        energy,
        element("hurry", "button", hurry["label"], bounds(image, (138, 734, 239, 760), spatial.CONTROL_FILL),
                "painted-control", "base"),
        hurry,
    ]
    return render, [element("base", "group", "Measured Hurry production readout",
                            union([row["bounds"] for row in records]), "visible-element-union"), *records]


def read_screen(image, vision, screen):
    if image.size != tuple(contract.SIZE):
        raise VisionError("Original Hurry requires the unscaled viewport")
    if screen == "quote":
        render, records = quote(image, vision.vision)
    elif screen == "payment":
        render, records = payment(image, vision.vision)
    elif screen == "base":
        render, records = base_panel(image, vision)
    else:
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        render, records = None, []
    return render, {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, vision, frame, step):
    action, _, screen, modal = step
    previous = None
    last_error = None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        world, state = native_state(driver)
        if state["modal_state"] != modal or world["turn"] != 1:
            previous = None
            time.sleep(.25)
            continue
        try:
            with vision.Image.open(frame) as source:
                render, locations = read_screen(source.convert("RGB"), vision, screen)
            point = {"action": action, "screen": screen, "render": render, "locations": locations, **state}
            contract.validate_point(point, step)
        except (ProtocolError, VisionError, ValueError) as error:
            last_error = error
            previous = None
            time.sleep(.25)
            continue
        observation = world, point
        if observation == previous:
            return observation
        previous = observation
        time.sleep(.35)
    raise ProtocolError(f"Original Hurry did not settle at {action}: {last_error}")


def capture(driver, observer, vision, directory):
    terrain = STARTUP.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    original = None
    paid = None
    trace = []
    for step in contract.STEPS:
        action, control, *_ = step
        if control == "type":
            for digit in str(contract.FIXTURE["payment"]):
                STARTUP.base.raw_key(driver, digit)
        else:
            special.component.send_control(driver, control)
        world, point = observe(driver, vision, directory / f"{action}.png", step)
        if original is None:
            original = world
        expect = deepcopy(original)
        if action in contract.PAID_STEPS:
            production.gaian_base(expect)["raw_minerals"] = 11
            if paid is None:
                paid = world
        if world != expect:
            raise ProtocolError(f"Original Hurry changed other world fields at {action}")
        trace.append(point)
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    output = {"trace": trace, "initial_world": original, "paid_world": paid}
    contract.validate_output(output)
    return terrain, output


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
    directory = Path(tempfile.mkdtemp(prefix="first-city-hurry-", dir=args.artifacts))
    print(f"Private original Hurry artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original Hurry observer changed during capture")
        write_response(dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                            map_sha256=hashlib.sha256(terrain).hexdigest(), ocr_version=vision.vision.version,
                            ocr_model_sha256=vision.vision.model_sha256),
                       [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Hurry trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
