#!/usr/bin/env python3
"""Observe the full-price Hurry transaction in the original first city."""

import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import re
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import first_city_hurry_original as hurry
from ui import spatial
from ui.save_load_locations_original import bounds, element, text, union
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "first-city-hurry-full.json"
STEPS = (
    ("initial-map", None, "map"),
    ("open-base", "Return", "base"),
    ("open-quote", (189, 743), "quote"),
    ("cancel-quote", "Return", "base"),
    ("reopen-quote", (189, 743), "quote"),
    ("focus-full-payment", "Down", "quote"),
    ("confirm-full-payment", "Return", "base"),
    ("click-hurry-after-funding", (189, 743), "base"),
    ("close-base", "Escape", "map"),
)
PAID_STEPS = {"confirm-full-payment", "click-hurry-after-funding", "close-base"}
CHOICES = ("NEVER MIND.", "SPEND 32 ENERGY CREDITS.", "MAKE PARTIAL PAYMENT.")
TURN_INK = (68, 100, 160)


def quote(image, ocr, focus):
    special = hurry.special
    records = hurry.dialog_header(image, ocr, (194, 283, 829, 488), (204, 293, 821, 323), (398, 298, 625, 316))
    lines = ((208, 324, 814, 346), (209, 346, 815, 368))
    amount = text(image, lines[0], special.BLUE, ocr)
    remaining = text(image, lines[1], special.BLUE, ocr)
    numbers = re.search(r"ENERGY COST OF (\d+)\. WE HAVE (\d+)$", amount)
    if (records[2]["label"] != "OPERATIONS DIRECTOR" or numbers is None or
            remaining != "ENERGY CREDITS IN RESERVE."):
        raise VisionError("original full Hurry quote is incomplete")
    records.append(element("quote-body", "panel", "Quote text", bounds(image, (204, 322, 821, 374),
                           {special.OUTLINE}), "painted-frame", "dialog"))
    for index, region in enumerate(lines, 1):
        records.append(element(f"quote-line-{index}", "text", f"Quote line {index}",
                               bounds(image, region, {special.BLUE}), "glyph-pixels", "quote-body"))
    selected = []
    for index, (top, name) in enumerate(zip((376, 398, 420), CHOICES, strict=True)):
        action = f"option-{index}"
        ink = (213, top + 3, 460, top + 20)
        label = text(image, ink, special.BLACK, ocr)
        if label != name:
            raise VisionError("original full Hurry choice paint differs")
        focused = image.getpixel((800, top + 8)) in hurry.CHOICE_SELECTED
        if focused:
            selected.append(index)
        records.extend((element(action, "option", label, bounds(image, (207, top - 1, 814, top + 21),
                                spatial.CONTROL_FILL), "painted-control", "dialog", selected=focused),
                        element(f"{action}-label", "text", label, bounds(image, ink, {special.BLACK}),
                                "glyph-pixels", action)))
    if selected != [focus]:
        raise VisionError("waiting for original full Hurry selection")
    records.extend(special.buttons(image, ocr, (("ok", (207, 448, 815, 472), (481, 452, 538, 469)),)))
    return {"full_cost_energy": int(numbers[1]), "available_energy": int(numbers[2]), "selected": focus}, records


def base(image, vision):
    special = hurry.special
    render = hurry.production.read_render(image, "open-base", {"modal_state": 0, "workshop_open": False}, vision)
    ocr = vision.vision
    turns_area = (28, 724, 113, 744)
    turns = text(image, turns_area, TURN_INK, ocr)
    credit_box, credit_ink = (224, 471, 251, 488), hurry.STOCK.WORKSHOP_TEXT
    credits = text(image, credit_box, credit_ink, ocr, compact=True)
    estimate = re.fullmatch(r"TURNS: (\d+)", turns)
    if estimate is None or not credits.isdigit():
        raise VisionError("original full Hurry base readouts are incomplete")
    render.update(turns=int(estimate[1]), credits=int(credits))
    label = special.glyph(image, ocr, "hurry-label", (148, 740, 228, 753), special.BLACK, "hurry")
    items = [
        element("base-name", "text", render["base_name"], bounds(image, (396, 585, 633, 616), {(16, 228, 0)}),
                "glyph-pixels", "base"),
        element("current-project", "text", render["production"], bounds(image, (10, 637, 135, 654), {(53, 61, 115)}),
                "glyph-pixels", "base"),
        element("turn-estimate", "text", turns, bounds(image, turns_area, {TURN_INK}), "glyph-pixels", "base"),
        element("credits", "text", credits, bounds(image, credit_box, {credit_ink}), "glyph-pixels", "base"),
        element("hurry", "button", label["label"], bounds(image, (138, 734, 239, 760), spatial.CONTROL_FILL),
                "painted-control", "base"),
        label,
    ]
    return render, [element("base", "group", "Measured Hurry production readout",
                            union([item["bounds"] for item in items]), "visible-element-union"), *items]


def observe(driver, vision, path, step, paid):
    identity, action, screen = step
    modal = int(screen == "quote")
    owner_credits = 79 if paid else 111
    expected = {"energy": {**hurry.contract.BASELINE_ENERGY, "1": owner_credits}, "modal_state": modal,
                "project_id": 1, "raw_minerals": 16 if paid else 9}
    wanted_turns = 0 if paid else 7
    previous = None
    deadline = time.monotonic() + 30
    error = "no screenshot"
    while time.monotonic() < deadline:
        driver.snapshot(path)
        world, state = hurry.native_state(driver)
        if state != expected or world["turn"] != 1:
            error = f"unexpected original state at {identity}"
            previous = None
            time.sleep(.25)
            continue
        try:
            with vision.Image.open(path) as source:
                image = source.convert("RGB")
                if image.size != (1024, 768):
                    raise VisionError("full Hurry requires the declared 1024x768 viewport")
                if screen == "quote":
                    render, locations = quote(image, vision.vision, int(identity == "focus-full-payment"))
                    if render["full_cost_energy"] != 32 or render["available_energy"] != owner_credits:
                        raise VisionError("original rendered quote disagrees with the transaction")
                elif screen == "base":
                    render, locations = base(image, vision)
                    if (render["base_name"], render["production"], render["turns"], render["credits"]) != (
                            "GAIA'S LANDING", "FORMERS", wanted_turns, owner_credits):
                        raise VisionError("original city readouts disagree with the native snapshot")
                else:
                    vision.require_text(image, (16, 526, 105, 551), "MENU")
                    render, locations = None, []
            point = {"id": identity, "action": action, "screen": screen, "render": render, **state,
                     "locations": {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": locations}}
            if (world, point) == previous:
                return world, point
            previous = world, point
            error = "original full Hurry state and paint have not settled"
        except VisionError as exception:
            previous = None
            error = str(exception)
        time.sleep(.25)
    raise ProtocolError(f"original full Hurry did not settle at {identity}: {error}")


def capture(driver, observer, vision, directory):
    metadata = hurry.social.prepare_game(driver, "ecology")
    hurry.STARTUP.setup(driver, observer, vision, directory, 1)
    trace = []
    initial = funded = None
    for step in STEPS:
        identity, action, _ = step
        if action is not None:
            hurry.special.component.send_control(driver, action)
        paid = identity in PAID_STEPS
        world, point = observe(driver, vision, directory / f"{identity}.png", step, paid)
        if initial is None:
            initial = world
            funded = deepcopy(initial)
            hurry.production.gaian_base(funded)["raw_minerals"] = 16
        if world != (funded if paid else initial):
            raise ProtocolError(f"original full Hurry changed an unrelated world field at {identity}")
        trace.append(point)
    return metadata, {"initial_world": initial, "funded_world": world, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared first-city full Hurry case")
    case, = request["cases"]
    if case["input"]["actions"] != [step[0] for step in STEPS[1:]]:
        raise ProtocolError("full Hurry route differs from declared actions")
    fingerprint = hashlib.sha256(hurry.fingerprint().encode("ascii") + Path(__file__).read_bytes() +
                                 CASES.read_bytes()).hexdigest()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="full-hurry-", dir=args.artifacts))
    observer = hurry.STARTUP.base.FactionVision()
    vision = hurry.STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = hurry.STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source, output = capture(driver, observer, vision, directory)
        metadata = dict(driver.metadata, **source, contract=case["algorithm"], adapter_sha256=fingerprint,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
