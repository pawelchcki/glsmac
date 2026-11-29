#!/usr/bin/env python3
"""Trace the original compact city Hurry quote, draft, cancellation and purchase."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import crossfire_city_viewport_original as compact
from ui import crossfire_datalinks_viewport_original as setup
from ui import crossfire_menu_viewport_original as small
from ui import first_city_hurry_original as hurry
from ui import original_audio_monitor as sink
from ui import spatial
from ui.save_load_locations_original import element, shell, text
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/crossfire-city-hurry.json"
PREVIOUS = UI / "observations/smacx-gog-2.0-crossfire-city-viewport.json"
LARGE = UI / "observations/smacx-gog-2.0-first-city-hurry.json"
CONTRACT = "ui.crossfire_city_hurry.v1"
BLUE = {hurry.special.BLUE}
BLACK = {hurry.special.BLACK}
OUTLINE = {hurry.special.OUTLINE}
LIGHT = {hurry.STOCK.WORKSHOP_TEXT}
TURN_INK = {(68, 100, 160)}
CHOICES = ("NEVER MIND.", "MAKE PARTIAL PAYMENT.")


def fingerprint():
    digest = sha256(compact.fingerprint().encode() + hurry.fingerprint().encode())
    for source in (Path(__file__), CASES, PREVIOUS, LARGE):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def glyph(image, vision, identity, area, colors, parent, expected=None):
    result = setup.text(image, vision, area, colors, expected)
    return element(identity, "text", result["label"], result["bounds"], "glyph-pixels", parent)


def panel(image, identity, label, area, parent):
    return element(identity, "panel", label, compact.bounds(image, area, OUTLINE), "painted-frame", parent)


def control(image, vision, identity, label, area, parent=None):
    result = compact.painted_button(image, vision, area, label)
    return [
        element(identity, "button", label, result["bounds"], "painted-control", parent),
        element(f"{identity}-label", "text", label, result["glyph_bounds"], "glyph-pixels", identity),
    ]


def paint_city(image, vision, city_state, paid):
    estimate = glyph(image, vision, "estimate", (87, 563, 105, 576), TURN_INK, "production-pane",
                     str(5 if paid else 7))
    energy_area = (65, 314, 143, 330)
    credits = text(image, energy_area, hurry.STOCK.WORKSHOP_TEXT, vision, compact=True)
    if credits != str(city_state["energy"]["1"]):
        raise VisionError("original compact Hurry energy glyphs differ from the treasury")
    energy_amount = element("energy-amount", "text", credits, compact.bounds(image, energy_area, LIGHT),
                            "glyph-pixels")
    records = [
        glyph(image, vision, "base-name", (302, 417, 496, 450), {compact.city.TITLE}, None, "GAIA'S LANDING"),
        element("production-pane", "panel", "Production",
                compact.bounds(image, compact.FRAMES["production-pane"], compact.OUTLINE), "painted-frame"),
        glyph(image, vision, "project", compact.LABELS["current-project"][0],
              compact.LABELS["current-project"][1], "production-pane", "FORMERS"),
        glyph(image, vision, "estimate-label", (44, 563, 86, 576), TURN_INK, "production-pane", "TURNS:"),
        estimate,
        element("energy-label", "text", "ENERGY:", compact.bounds(image, (67, 314, 113, 330), TURN_INK),
                "glyph-pixels"),
        energy_amount,
    ]
    for name, palette in (
        ("stocked-mineral-boxes", {(231, 235, 231), (176, 212, 235)}),
        ("remaining-mineral-boxes", {(92, 124, 188), (120, 164, 212)}),
    ):
        records.append(element(name, "graphic", name.replace("-", " ").title(),
                               compact.bounds(image, (16, 489, 128, 562), palette), "measured-color-pixels",
                               "production-pane"))
    records.extend(control(image, vision, "hurry", "HURRY", (138, 567, 239, 592)))
    records.extend(control(image, vision, "city-ok", "OK", (410, 354, 588, 374)))
    return {"base_name": records[0]["label"], "production": records[2]["label"],
            "turns": int(estimate["label"]), "credits": int(energy_amount["label"])}, records


def dialog(image, vision, underlay, identity, shell_area, title_area, title_glyph_area, title):
    return [
        element(identity, "dialog", title, shell(image, underlay, shell_area), "painted-difference"),
        panel(image, f"{identity}-title-panel", "Title panel", title_area, identity),
        glyph(image, vision, f"{identity}-title", title_glyph_area, BLUE, f"{identity}-title-panel", title),
    ]


def paint_quote(image, vision, underlay, chosen):
    records = dialog(image, vision, underlay, "quote", (172, 197, 629, 388), (192, 224, 606, 252),
                     (283, 230, 523, 248), "OPERATIONS DIRECTOR")
    records.extend((
        panel(image, "quote-body", "Quote text and choices", (193, 252, 606, 347), "quote"),
        glyph(image, vision, "quote-line-1", (196, 257, 600, 275), BLUE, "quote-body",
              "GAIA'S LANDING CAN COMPLETE FORMERS RAPIDLY AT AN ENERGY COST OF"),
        glyph(image, vision, "quote-full-cost", (199, 277, 219, 294), BLUE, "quote-body"),
        glyph(image, vision, "quote-reserve-line", (218, 277, 450, 294), BLUE, "quote-body"),
    ))
    full = re.fullmatch(r"(\d+)\.", records[-2]["label"])
    reserve = re.fullmatch(r"WE HAVE (\d+) ENERGY CREDITS IN RESERVE\.", records[-1]["label"])
    if full is None or reserve is None:
        raise VisionError("original compact Hurry quote lacks cost or reserve")
    selected = []
    for i, (top, choice) in enumerate(zip((299, 321), CHOICES, strict=True)):
        identity = f"quote-choice-{i}"
        active = image.getpixel((582, top + 9)) in hurry.CHOICE_SELECTED
        if active:
            selected.append(i)
        records.extend((
            element(identity, "option", choice,
                    compact.bounds(image, (199, top, 598, top + 21), spatial.CONTROL_FILL),
                    "painted-control", "quote-body", selected=active),
            glyph(image, vision, f"{identity}-label", (201, top + 2, 439, top + 18), BLACK, identity, choice),
        ))
    if selected != [chosen]:
        raise VisionError("original compact Hurry choice focus has not settled")
    records.extend(control(image, vision, "quote-ok", "OK", (198, 346, 599, 374), "quote"))
    return {"full_cost_energy": int(full[1]), "available_energy": int(reserve[1]), "selected": chosen}, records


def paint_payment(image, vision, underlay, default):
    records = dialog(image, vision, underlay, "payment", (169, 226, 633, 369), (191, 253, 608, 280),
                     (263, 255, 533, 277), "ENTER PAYMENT AMOUNT (0-11)")
    limits = re.fullmatch(r"ENTER PAYMENT AMOUNT \((\d+)-(\d+)\)", records[2]["label"])
    records.extend((
        panel(image, "payment-field", "Payment field", (193, 284, 605, 320), "payment"),
        glyph(image, vision, "payment-label", (201, 289, 259, 308), LIGHT, "payment-field", "PAYMENT:"),
    ))
    highlight = hurry.special.NESTED.measure_glyph(image, (259, 286, 286, 313), hurry.INPUT_SELECTED)
    if (highlight is not None) != default:
        raise VisionError("original compact payment selection has not settled")
    if default:
        records.append(element("payment-selection", "text-selection", "Selected payment value", highlight,
                               "painted-highlight", "payment-field", selected=True))
    value = glyph(image, vision, "payment-value", (264, 292, 278, 305),
                  BLACK if default else LIGHT, "payment-selection" if default else "payment-field")
    records.append(value)
    records.extend(control(image, vision, "payment-ok", "OK", (198, 321, 397, 347), "payment"))
    records.extend(control(image, vision, "payment-cancel", "CANCEL", (400, 321, 599, 347), "payment"))
    if limits is None or not value["label"].isdigit():
        raise VisionError("original compact payment lacks range or numeric value")
    return {"minimum": int(limits[1]), "maximum": int(limits[2]), "value": int(value["label"])}, records


def native_state(driver, view):
    observed_world, result = hurry.native_state(driver)
    memory = compact.queue.QueueMemory(driver)
    try:
        window = memory.address(compact.picker.BASE_WINDOW)
        visible = bool(memory.word(window + compact.widgets.WIN_VISIBLE) & 1)
        modal = int(view in ("quote", "payment"))
        if (visible, result["modal_state"]) != (view != "map", modal):
            raise VisionError("original compact Hurry modal or city visibility has not settled")
        if visible and memory.word(window + compact.CITY_ID, signed=True) != 0:
            raise ProtocolError("original compact Hurry opened a different city")
        result["city_visible"] = visible
        result["queues"] = compact.base_queues(memory, observed_world)
    finally:
        memory.close()
    return observed_world, result


def read_point(driver, image, vision, step, saved_world, expected, underlay, payment):
    view = step["view"]
    world, native = native_state(driver, view)
    if world != saved_world or any(native[name] != value for name, value in expected.items()):
        raise VisionError("original compact Hurry world or resource state has not settled")
    render, records, tutorial = None, [], None
    if view == "city":
        render, records = paint_city(image, vision, native, step.get("paid", False))
    elif view == "quote":
        render, records = paint_quote(image, vision, underlay, step["selection"])
        if (render["full_cost_energy"], render["available_energy"]) != (32, native["energy"]["1"]):
            raise VisionError("original quote paint differs from the observed transaction")
    elif view == "payment":
        render, records = paint_payment(image, vision, underlay, step.get("default", False))
        if (render["minimum"], render["maximum"], render["value"]) != (
            0, native["energy"]["1"], native["energy"]["1"] if step.get("default") else payment
        ):
            raise VisionError("original payment paint differs from the observed transaction")
    elif view == "tutorial":
        tutorial = compact.read_tutorial(image, vision)
    else:
        render = setup.read_map(image, vision)
    return {"id": step["id"], "view": view, "render": render, "tutorial": tutorial, "native": native,
            "locations": {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}}


def perform(driver, step, previous, payment):
    if "key" in step:
        original.base.raw_key(driver, step["key"])
    elif step.get("type"):
        for digit in str(payment):
            original.base.raw_key(driver, digit)
    elif "control" in step:
        name = step["control"]
        if name == "tutorial-close":
            target = previous["tutorial"]["controls"][name]["glyph_bounds"]
        else:
            target, = [item["bounds"] for item in previous["locations"]["elements"] if item["id"] == f"{name}-label"]
        setup.click(driver, target)


def capture(args, case, directory):
    spec = case["input"]
    if spec["viewport"] != list(compact.SIZE):
        raise ProtocolError("original compact Hurry requires a physical 800×600 X display")
    reference, = read_json(PREVIOUS)["observations"]
    large, = read_json(LARGE)["observations"]
    baseline = reference["output"]
    opening = baseline["world"]
    funded = deepcopy(opening)
    stock = hurry.production.gaian_base(funded)
    if stock["raw_minerals"] != 9 or stock["project_id"] != 1:
        raise ProtocolError("original compact Hurry requires stock Formers and nine minerals")
    stock["raw_minerals"] = 11
    if (opening, funded) != (large["output"]["initial_world"], large["output"]["paid_world"]):
        raise ProtocolError("the compact and 1024px Hurry cases require the same native transaction")
    with ExitStack() as close:
        audio = close.enter_context(sink.private_sink(directory))
        driver = small.start_small(args, directory)
        close.callback(driver.close)
        driver.env["PULSE_SERVER"] = audio["PULSE_SERVER"]
        driver.env["PULSE_SINK"] = sink.SINK
        vision = MenuVision()
        close.callback(vision.close)
        display = small.device(driver)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        small.launch_original(driver, spec["video_mode"])
        setup.start_world(driver, vision, directory, spec["seed"])
        trace, city_image = [], None
        for step in spec["steps"]:
            if trace:
                perform(driver, step, trace[-1], spec["payment"])
            paid = step.get("paid", False)
            expected = {
                "energy": hurry.contract.PAID_ENERGY if paid else hurry.contract.BASELINE_ENERGY,
                "raw_minerals": 11 if paid else 9,
                "project_id": 1,
            }
            frame = directory / f"{step['id']}.png"
            point = setup.settle(driver, vision, frame,
                                 lambda image: read_point(driver, image, vision, step, funded if paid else opening,
                                                          expected, city_image, spec["payment"]))
            if step["id"] == "city":
                with vision.Image.open(frame) as screenshot:
                    city_image = screenshot.convert("RGB")
            elif step["view"] == "tutorial" and point["tutorial"] != baseline["trace"][1]["paint"]:
                raise ProtocolError("original compact Hurry tutorial differs from the accepted city prefix")
            trace.append(point)
        if small.device(driver) != display:
            raise ProtocolError("original compact Hurry display changed during its route")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=fingerprint(),
                        map_sha256=sha256(terrain).hexdigest(), ocr_version=vision.version,
                        ocr_model_sha256=vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": list(compact.SIZE), "desktop": display,
                      "audio_route": "private-null-sink", "initial_world": opening, "paid_world": funded, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original compact Hurry case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="crossfire-city-hurry-800-", dir=args.artifacts))
    print(f"Private original compact Hurry captures: {directory}", file=sys.stderr, flush=True)
    initial = fingerprint()
    metadata, output = capture(args, case, directory)
    if initial != metadata["adapter_sha256"] or initial != fingerprint():
        raise ProtocolError("original compact Hurry recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original 800px Hurry capture failed: {error}")
