#!/usr/bin/env python3
"""Observe original production from a genuinely recreated, already-prototyped design."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import first_city_hurry_original as hurry
from ui import spatial
from ui import workshop_retired_design_recreation_original as recreation
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-recreated-design-production.json"
REFERENCE = HERE / "observations/smacx-gog-2.0-design-workshop-retired-design-recreation.json"
TWO_BASE = recreation.two_base
RETIRED = recreation.retire
START = recreation.START
WORKSHOP = recreation.WORKSHOP
SPECIAL = hurry.special
MODAL = {"map": 0, "city": 0, "change": 1, "queue": 1, "hurry": 1}


def recreated_prefix(checkpoint):
    suite = read_json(recreation.CASES)
    reference = read_json(REFERENCE)
    case, = suite["cases"]
    output = validate_observations(reference, suite)[case["id"]]["trace"]
    controls = case["input"]["steps"]
    if reference["repeat"] != 2 or checkpoint != "done":
        raise ProtocolError("Original production needs a replay of the recreated and committed design")
    cutoff, = [i + 1 for i, row in enumerate(controls) if row["id"] == checkpoint]
    if output[cutoff]["action"] != checkpoint:
        raise ProtocolError("Original production reference has mismatched recreation actions")
    return dict(case["input"], steps=controls[:cutoff]), output[:cutoff + 1], reference["reference"]


def hurry_locations(image, ocr, focus):
    items = hurry.dialog_header(image, ocr, (194, 283, 829, 488), (204, 293, 821, 323), (398, 298, 625, 316))
    if items[2]["label"] != "OPERATIONS DIRECTOR":
        raise VisionError("Original recreated design Hurry does not show the Operations Director")
    items.append(element("quote-body", "panel", "Projected hurry cost",
                         bounds(image, (204, 322, 821, 374), {SPECIAL.OUTLINE}), "painted-frame", "dialog"))
    lines = []
    for i, search in enumerate(((208, 324, 814, 346), (209, 346, 815, 368))):
        label = text(image, search, SPECIAL.BLUE, ocr)
        lines.append(label)
        items.append(element(f"quote-line-{i}", "text", label, bounds(image, search, {SPECIAL.BLUE}),
                             "glyph-pixels", "quote-body"))
    amounts = re.search(r"ENERGY COST OF ([0-9]+)\. WE HAVE ([0-9]+) ENERGY CREDITS IN RESERVE\.", " ".join(lines))
    if not amounts:
        raise VisionError(f"Original recreated design Hurry lacks a painted amount or reserve: {lines}")
    price, reserve = map(int, amounts.groups())
    choices = ("NEVER MIND.", f"SPEND {price} ENERGY CREDITS.", "MAKE PARTIAL PAYMENT.")
    selected = []
    for index, (top, expected) in enumerate(zip((376, 398, 420), choices, strict=True)):
        identity = f"option-{index}"
        search = (207, top - 1, 814, top + 21)
        glyph = (213, top + 3, 460, top + 20)
        label = text(image, glyph, SPECIAL.BLACK, ocr)
        if label != expected:
            raise VisionError(f"Original recreated design Hurry response differs: {label}")
        active = image.getpixel((800, top + 8)) in hurry.CHOICE_SELECTED
        if active:
            selected.append(index)
        items.extend((element(identity, "option", label, bounds(image, search, spatial.CONTROL_FILL),
                              "painted-control", "dialog", selected=active),
                      element(identity + "-label", "text", label, bounds(image, glyph, {SPECIAL.BLACK}),
                              "glyph-pixels", identity)))
        if active:
            items.append(element("choice-highlight", "selection-highlight", label,
                                 bounds(image, search, hurry.CHOICE_SELECTED), "painted-highlight", identity))
    if selected != [focus]:
        raise VisionError("Original recreated design Hurry focus differs")
    items.extend(SPECIAL.buttons(image, ocr, (("ok", (207, 448, 815, 472), (481, 452, 538, 469)),)))
    return items, {"full_cost_energy": price, "available_energy": reserve, "selected": focus}


def render_city(image, ocr, state, step, footer):
    items = RETIRED.city_locations(image, ocr, state, step)
    city = state["world"]["bases"][step["city"]]
    if step["screen"] == "city":
        credit_box = (224, 470, 255, 488)
        color = TWO_BASE.STOCK.WORKSHOP_TEXT
        label = text(image, credit_box, color, ocr, compact=True)
        if not label.isdecimal() or int(label) != state["energy"]["1"]:
            raise VisionError("Original painted city reserve differs from native treasury")
        items.append(element("city-credits", "text", label, bounds(image, credit_box, {color}), "glyph-pixels"))
    if city["project_id"] != RETIRED.STOCKPILE:
        color = (68, 100, 160)
        digits = (92, 725, 106, 740)
        value = text(image, digits, color, ocr, compact=True)
        turns = WORKSHOP.glyph(image, ocr, "turn-estimate", (28, 724, 113, 744), color)
        if not turns["label"].startswith("TURNS:") or not value.isdecimal():
            raise VisionError("Original recreated design production lacks a painted turn estimate")
        turns["label"] = f"TURNS: {value}"
        items.extend((turns, element("turn-estimate-value", "text", value, bounds(image, digits, {color}),
                                    "glyph-pixels", "turn-estimate")))
    screen = step["screen"]
    if screen in ("change", "queue"):
        items.extend(TWO_BASE.production_locations(image, ocr, state["picker"], footer, screen))
    return items


def render_map(image, ocr, state, step):
    items = RETIRED.map_locations(image, ocr, state)
    items.append(element("turn-complete", "button", "TURN COMPLETE",
                         bounds(image, (780, 569, 1019, 598), {TWO_BASE.funded.ORANGE}), "painted-outline"))
    if step.get("unit_hud"):
        entries = {
            "produced-unit": (21, 638, 125, 654),
            "produced-stats": (29, 653, 119, 670),
            "produced-home": (10, 681, 126, 696),
            "produced-moves": (10, 695, 126, 710),
            "produced-order": (11, 709, 128, 724),
        }
        for identity, search in entries.items():
            items.append(WORKSHOP.glyph(image, ocr, identity, search, RETIRED.NAVAL.geometry.GREEN))
    if step.get("notice"):
        notice = WORKSHOP.glyph(image, ocr, "production-notice", (292, 584, 720, 605), RETIRED.NAVAL.geometry.TEAL)
        if not notice["label"].startswith("GAIA'S LANDING BUILDS LASER INFANTRY."):
            raise VisionError("Original production notice does not identify the completed design")
        items.extend((notice, element("production-notice-icon", "image", "Production notification icon",
                      bounds(image, (270, 585, 291, 602), {RETIRED.NAVAL.geometry.GREEN, (73, 108, 61)}),
                      "painted-icon")))
    return items


def observe(driver, vision, directory, step):
    frame = directory / f"{step['id']}.png"
    screen = step["screen"]
    previous, diagnostic = None, None
    until = time.monotonic() + 46
    while time.monotonic() < until:
        driver.snapshot(frame)
        try:
            state, footer = TWO_BASE.all_native(driver, step)
            if (state["world"]["turn"], state["modal_state"], state["workshop_open"]) != (
                    step["turn"], MODAL[screen], False):
                raise VisionError("Original production turn or screen has not settled")
            if state["editor"] != {"active": False, "used": True}:
                raise ProtocolError("Original recreated design production requires the established inactive editor")
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
            if image.size != (1024, 768):
                raise VisionError("Original recreated design production requires the unscaled viewport")
            quote = None
            if screen == "map":
                items = render_map(image, vision.vision, state, step)
            elif screen == "hurry":
                items, quote = hurry_locations(image, vision.vision, step["choice"])
                if quote["available_energy"] != state["energy"]["1"]:
                    raise ProtocolError("Original painted treasury does not match the underlying native reserve")
            else:
                items = render_city(image, vision.vision, state, step, footer)
            point = dict(state, action=step["id"], controls=step["controls"], screen=screen, city=step.get("city"),
                         hurry_quote=quote,
                         locations={"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": items})
        except (VisionError, ValueError) as failure:
            previous, diagnostic = None, failure
        else:
            if point == previous:
                return point
            previous = point
        time.sleep(.25)
    raise ProtocolError(f"Original recreated production checkpoint {step['id']} did not settle: {diagnostic}")


def capture(driver, observer, vision, directory, config):
    prefix, expected, reference = recreated_prefix(config["start_checkpoint"])
    preparation = directory / "recreation-preparation"
    preparation.mkdir()
    terrain, source, _, prepared = recreation.capture(driver, observer, vision, preparation, prefix)
    if prepared != expected:
        raise ProtocolError("Fresh original recreation differs from the complete accepted prefix")
    start = dict(prepared[-1], hurry_quote=None)
    del start["workshop_preview"]
    trace = [start]
    for step in config["steps"]:
        for control in step["controls"]:
            if isinstance(control, str):
                START.base.raw_key(driver, control)
            else:
                driver.click(*control)
        TWO_BASE.funded.pointer.move(driver, [20, 20])
        point = observe(driver, vision, directory, step)
        if [row["id"] for row in point["world"]["players"]] != list(range(1, 8)):
            raise ProtocolError("Original recreated design production lost a faction from the observed world")
        trace.append(point)
        (directory / "production-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    return terrain, source, reference, trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original recreated design production case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-recreated-design-production-", dir=args.artifacts))
    print(f"Private original recreated design production captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        terrain, source, reference, trace = capture(driver, observer, vision, directory, case["input"])
        digest = hashlib.sha256(terrain).hexdigest()
        if (digest != reference["map_sha256"] or source != reference["gaian_source"]
                or any(driver.metadata[k] != reference[k] for k in ("executable_sha256", "assets_sha256", "engine_version"))):
            raise ProtocolError("Original recreated production does not match the paired original fixture")
        fingerprint = hashlib.sha256(reference["adapter_sha256"].encode("ascii"))
        for path in (Path(__file__), CASES, REFERENCE, recreation.CASES, Path(recreation.__file__), Path(hurry.__file__)):
            fingerprint.update(path.read_bytes())
        metadata = dict(driver.metadata, adapter_sha256=fingerprint.hexdigest(), contract=case["algorithm"],
                        map_sha256=digest, gaian_source=source, paired_adapter_sha256=reference["adapter_sha256"],
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": {"trace": trace}}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original recreated design production failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
