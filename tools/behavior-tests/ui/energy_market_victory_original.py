#!/usr/bin/env python3
"""Follow the original Economic Victory countdown and its final presentation."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import sys
from pathlib import Path
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import energy_market_original as market
from ui import spatial
from ui.vision import VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/energy-market-victory.json"
DOCUMENT = UI / "energy-market-victory.md"
PRIOR = UI / "observations/smacx-gog-2.0-energy-market.json"
ALGORITHM = "ui.energy_market_victory.v1"
CONTROL = spatial.CONTROL_FILL
BLUE = {(104, 140, 196)}
GREEN = {(16, 228, 0)}
BREAKTHROUGHS = {2111: ("BIOGENETICS", (173, 196, 192)),
                 2118: ("PROGENITOR PSYCH", (88, 140, 44))}


def fingerprint():
    digest = sha256(market.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prior_approval():
    record = read_json(PRIOR)
    if record["repeat"] != 2 or record["reference"]["adapter_sha256"] != market.fingerprint():
        raise ProtocolError("Expected the repeat-verified original market approval")
    output = validate_observations(record, read_json(market.CASES))["original-energy-market-approve"]
    return output["trace"]


def bounds(image, area, palette):
    return spatial.measure_bounds(image, area, palette.__contains__)


def caption(image, ocr, area, label, palette=market.DIALOG_INK):
    painted = market.glyph(image, ocr, area, palette)
    if label not in painted["label"]:
        raise VisionError(f"Original surface does not show {label}")
    return {"label": label, "glyph_bounds": painted["glyph_bounds"]}


def button(image, ocr, area, label="OK", palette=CONTROL):
    measured = bounds(image, area, palette)
    left, top, right, bottom = measured
    center = (left + right) // 2
    text_box = (center - 30, top + 1, center + 30, bottom - 1)
    return {**caption(image, ocr, text_box, label, {(0, 0, 0)}), "bounds": measured}


def breakthrough(image, ocr, year):
    technology, ink = BREAKTHROUGHS[year]
    return {
        "caption": caption(image, ocr, (314, 99, 711, 124), "OUR RESEARCHERS HAVE MADE A BREAKTHROUGH", BLUE),
        "technology": caption(image, ocr, (374, 130, 651, 177), technology, {ink}),
        "illustration_bounds": bounds(image, (435, 178, 589, 333), {ink}),
        "category_headers": [
            caption(image, ocr, area, name, BLUE)
            for area, name in (
                ((262, 345, 496, 366), "BASE FACILITIES"), ((523, 345, 749, 366), "TECHNOLOGIES"),
                ((262, 445, 496, 466), "UNIT ADVANCES"), ((523, 445, 749, 466), "MISCELLANEOUS"))
        ],
        "ok": button(image, ocr, (249, 647, 774, 673)),
    }


def priorities(image, ocr):
    rows = []
    for index, name in enumerate(("EXPLORE", "DISCOVER", "BUILD", "CONQUER")):
        top = 339 + index * 22
        row = bounds(image, (205, top, 841, top + 20), CONTROL)
        box = (183, top, 204, top + 20)
        check = bounds(image, box, {(120, 164, 212), (92, 124, 188), (53, 61, 115),
                                    (17, 50, 79), (11, 18, 24), (13, 28, 48)})
        checked = any(image.getpixel((x, y)) == (120, 164, 212)
                      for x in range(184, 203) for y in range(top, top + 19))
        if checked != (index == 0):
            raise VisionError("Original research priorities differ from the initial Explore setting")
        rows.append({**caption(image, ocr, (207, top + 1, 525, top + 19), name, {(0, 0, 0)}),
                     "bounds": row, "checkbox_bounds": check, "checked": checked})
    return {
        "caption": caption(image, ocr, (384, 260, 640, 283), "CONFIRM RESEARCH PRIORITIES"),
        "priorities": rows,
        "ok": button(image, ocr, (181, 436, 841, 456)),
    }


def gallery(image, ocr, phase, year):
    close = phase.endswith("memorial")
    paint = {
        "control": button(image, ocr, (822, 745, 1024, 768), "CLOSE" if close else "BACK",
                          {(32, 8, 6), (136, 12, 12)}),
    }
    if not close:
        area = (252, 128, 767, 158) if year == 2111 else (252, 128, 767, 147)
        paint["chronicle"] = {"year": year, "glyph_bounds": bounds(image, area, GREEN)}
        text = market.glyph(image, ocr, (252, 128, 767, 147), GREEN)["label"]
        required = ("2111", "BIOGENETICS") if year == 2111 else ("2121", "GAIAN")
        if any(word not in text for word in required):
            raise VisionError(f"Original chronicle differs from the {year} event")
    region = (430, 284, 593, 382) if close else (211, 202, 813, 563)
    if year == 2121:
        paint["gaian_emblem_bounds"] = bounds(image, region, {(44, 128, 104), (176, 20, 20), (196, 20, 20)})
    return paint


def end_panel(image, ocr, phase):
    paint = {"turn_hud": market.paint_map(image, ocr)}
    if phase == "victory-notice":
        paint.update(
            caption=caption(image, ocr, (420, 260, 606, 284), "ECONOMIC VICTORY!"),
            message_glyph_bounds=bounds(image, (384, 289, 843, 350), market.DIALOG_INK),
            illustration_bounds=bounds(image, (177, 288, 376, 407), {(30, 53, 30), (26, 47, 27)}),
            ok=button(image, ocr, (181, 420, 842, 444)),
        )
    else:
        paint.update(
            caption=caption(image, ocr, (451, 284, 572, 312), "EPILOGUE"),
            attribution=caption(image, ocr, (432, 365, 587, 393), "THE BOOK OF PLANET"),
            year=caption(image, ocr, (459, 406, 562, 434), "2121"),
            frame_bounds=bounds(image, (203, 264, 822, 477), market.PANEL_OUTLINE),
            ok=button(image, ocr, (206, 480, 817, 504)),
        )
    return paint


def read_paint(image, ocr, phase, year):
    if phase == "map":
        hud = market.paint_map(image, ocr)
        if hud["mission_year"]["label"] != f"MISSION YEAR {year}":
            raise VisionError(f"Original turn HUD has not reached {year}")
        return hud
    if phase.startswith("breakthrough"):
        return breakthrough(image, ocr, year)
    if phase.startswith("research-priorities"):
        return priorities(image, ocr)
    if phase.endswith(("chronicle", "memorial")):
        return gallery(image, ocr, phase, year)
    if phase == "epilogue-page":
        return {"text_bounds": bounds(image, (20, 240, 646, 520), {(60, 148, 124)})}
    return end_panel(image, ocr, phase)


def observe(driver, vision, frame, phase, year):
    deadline = time.monotonic() + 50
    previous, error = None, None
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            world = original.native(driver)
            live = market.diplomacy.native_diplomacy(driver)
            if world["turn"] > year - 2100:
                raise ProtocolError("Original market advanced past the scheduled checkpoint")
            if world["turn"] != year - 2100 or live["session"] or live["modal"] != (phase != "map"):
                raise VisionError("Original market turn or window has not settled")
            with vision.Image.open(frame) as raw:
                image = raw.convert("RGB")
            if image.size != (1024, 768):
                raise ProtocolError("Original market victory viewport differs from the contract")
            paint = read_paint(image, vision.vision, phase, year)
            point = {"year": year, "world": world, "diplomacy": live,
                     "markets": market.market_slots(driver), "surface": phase, "paint": paint}
            if point == previous:
                return point
            previous = point
        except VisionError as failure:
            previous, error = None, failure
        time.sleep(.25)
    raise ProtocolError(f"Original market victory {frame.stem} did not settle: {error}")


def capture(case, args, directory, prefix):
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        config = case["input"]
        sources = market.setup_source(driver)
        original.setup(driver, observer, vision, directory, config["seed"])
        trace = []

        def add(point):
            trace.append(point)
            (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
            print(point["id"], file=sys.stderr, flush=True)
            return point

        def initial(name, mode, selected=None):
            point = market.observe(driver, vision, directory / f"{name}.png", mode, selected)
            accepted = {"id": name, **point}
            if accepted != prefix[len(trace)]:
                raise ProtocolError(f"Original market approval prefix differs at {name}")
            return add({"year": 2101, **accepted})

        def checkpoint(name, phase, year):
            point = observe(driver, vision, directory / f"{name}.png", phase, year)
            if point["markets"] != active["markets"]:
                raise ProtocolError(f"Original market native fields changed at {name}")
            return add({"id": name, **point})

        def activate(point, control="ok"):
            market.click(driver, point["paint"][control]["bounds"])

        initial("opening", "map")
        market.fund(driver, config["balance"])
        initial("treasury-staged", "map")
        original.base.raw_key(driver, "comma")
        quote = initial("quote", "quote", 0)
        market.click(driver, quote["paint"]["choices"][1]["bounds"])
        activate(initial("approve-selected", "quote", 1))
        activate(initial("market-approved", "approved"))
        active = initial("active-on-map", "map")
        for year in range(2102, 2122):
            original.timing.hold_units(driver)
            market.opening.wait_turn_complete(driver, vision, directory / f"before-{year}.png")
            driver.click(890, 584)
            if year in BREAKTHROUGHS:
                event = f"breakthrough-{year}"
                activate(checkpoint(event, event, year))
            if year in (2105, 2111):
                event = f"research-priorities-{year}"
                activate(checkpoint(event, event, year))
            if year == 2111:
                activate(checkpoint("research-chronicle", "research-chronicle", year), "control")
                activate(checkpoint("research-memorial", "research-memorial", year), "control")
            if year < 2121:
                checkpoint(f"year-{year}", "map", year)
        activate(checkpoint("victory-notice", "victory-notice", 2121))
        activate(checkpoint("victory-chronicle", "victory-chronicle", 2121), "control")
        activate(checkpoint("victory-memorial", "victory-memorial", 2121), "control")
        activate(checkpoint("epilogue-notice", "epilogue-notice", 2121))
        checkpoint("epilogue-page", "epilogue-page", 2121)
        if [point["id"] for point in trace] != config["checkpoints"]:
            raise ProtocolError("Undeclared original market victory checkpoint plan")
        metadata = dict(driver.metadata, **sources, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original market victory case")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
    metadata, output = capture(case, args, directory, prior_approval())
    if fingerprint() != initial:
        raise ProtocolError("Original market victory recorder changed during capture")
    results = [{"id": case["id"], "status": "ok", "output": output}]
    write_response(dict(metadata, contract=ALGORITHM, adapter_sha256=initial), results)


if __name__ == "__main__":
    main()
