#!/usr/bin/env python3
"""Observe original Highest Score ranks, hover labels, and the Replay map."""

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import ImageChops

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import resign_locations_original as resign
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/highest-score.json"
PREFIX_EVIDENCE = DIRECTORY / "observations/smacx-gog-2.0-resign-locations.json"
PREFIX = "resign-confirm-and-archives"
original = resign.original
bounds = resign.bounds
GOLD = (219, 205, 22)
ORANGE = (161, 86, 15)
BROWN = (136, 69, 28)
WHITE = (255, 255, 255)
SCORE_FRAME = {ORANGE, BROWN}
STRIPES = {(0, 0, 0), (4, 4, 4), (11, 18, 24), (12, 12, 16), (13, 23, 36)}
REPLAY_COLORS = {(113, 92, 71), (255, 255, 0), (164, 176, 232), (0, 235, 0),
                 (235, 92, 0), (255, 255, 255), (0, 0, 255)}


def fingerprint():
    digest = hashlib.sha256(original.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX_EVIDENCE, resign.CASES, Path(resign.__file__),
                 Path(resign.menu.__file__), Path(resign.menu.glyphs.__file__), Path(resign.hud.__file__),
                 Path(resign.pixels.__file__), Path(resign.spatial.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def ink(image, ocr, region, color, expected):
    observed = resign.text(image, region, color, ocr, compact=True).replace("¥", "Y")
    wanted = expected.replace(" ", "")
    accepted = {"HIGHESTTECHLEVELSCORE": "HIGHESTTEGHLEVELSCORE"}
    if observed not in (wanted, accepted.get(wanted)):
        raise VisionError(f"Original Highest Score text {observed!r} differs from {expected!r}")
    return {"label": expected, "bounds": bounds(image, region, {color})}


CATEGORY_CENTERS = (249, 357, 465, 573, 681, 789)
FACTION_CENTERS = (194, 301, 407, 514, 621, 728, 835)


def icon_row(image, centers, top, bottom, radius):
    result = []
    for index, center in enumerate(centers):
        area = (center - radius, top, center + radius + 1, bottom)
        result.append({
            "index": index,
            "paint_bounds": resign.spatial.measure_bounds(image, area, lambda pixel: pixel not in STRIPES),
            "bright_pixels": sum(max(pixel) >= 120 for pixel in image.crop(area).getdata()),
        })
    return result


def score_ranks(image, ocr, filled):
    ranks = []
    for position, (top, bottom) in enumerate(((349, 409), (412, 471), (475, 534), (538, 598), (601, 662)), 1):
        frame = bounds(image, (145, top - 1, 414, bottom + 1), {ORANGE})
        lines = []
        if filled and position == 1:
            values = (((180, 351, 375, 367), "LADY DEIRDRE"), ((180, 368, 375, 384), "GAIANS"),
                      ((228, 386, 259, 401), "0%"), ((263, 386, 327, 401), "M.Y.2101"))
            lines = [ink(image, ocr, crop, resign.WHITE, label) for crop, label in values]
        elif resign.WHITE in set(image.crop((147, top, 413, bottom)).getdata()):
            raise VisionError("Original Highest Score has an additional filled rank")
        ranks.append({"rank": position, "frame": frame, "lines": lines})
    return ranks


def score_fields(image, ocr):
    rows = []
    for top, bottom, label, value in (
        (350, 367, "HIGHEST SCORE", None), (367, 383, "HIGHEST TECH LEVEL SCORE", None),
        (384, 400, "HIGHEST ENERGY RESERVES", None), (401, 416, "SCORE", None),
        (417, 434, "HIGHEST POPULATION SCORE", None), (434, 451, "SECRET PROJECTS", "0"),
        (451, 468, "TECHNOLOGIES", "1"), (468, 485, "ENERGY RESERVES", "11"),
        (485, 502, "POPULATION", "1"), (502, 519, "DIFFICULTY", "CITIZEN"),
        (519, 536, "ALPHA CENTAURI SCORE", "2"), (536, 553, "ALPHA CENTAURI RATING", "0%"),
    ):
        right = (855 if top >= 519 else 825) if value else 881
        row = {"label": ink(image, ocr, (673, top, right, bottom), ORANGE, label)}
        if value:
            row["value"] = ink(image, ocr, (right, top, 880, bottom), ORANGE, value)
        rows.append(row)
    return rows


def scores(image, ocr, filled):
    headers = []
    for name, left, right in (
        ("TOP 5 SCORES", 144, 415), ("WORLD MAP", 418, 665), ("SCORE ANALYSIS", 667, 885),
    ):
        search = (left, 316, right, 349)
        headers.append(dict(ink(image, ocr, search, GOLD, name), frame=bounds(image, search, SCORE_FRAME)))
    title_region = (431, 92, 607, 118)
    map_region = (423, 350, 659, 467)
    illustration = (422, 479, 659, 606)
    map_content = None
    art = None
    analysis = []
    if filled:
        map_content = {"viewport_outline": bounds(image, map_region, {WHITE}),
                       "terrain_paint": bounds(image, map_region, {(80, 65, 51)}),
                       "green_marker": bounds(image, map_region, {(0, 235, 0)})}
        art = resign.spatial.measure_bounds(image, illustration, lambda pixel: pixel not in STRIPES)
        analysis = score_fields(image, ocr)
    elif (any(pixel not in STRIPES for pixel in image.crop(map_region).getdata())
          or any(pixel not in STRIPES for pixel in image.crop(illustration).getdata())
          or ORANGE in set(image.crop((673, 350, 880, 619)).getdata())
          or GOLD in set(image.crop(title_region).getdata())):
        raise VisionError("Original empty faction ranking still has visible score content")
    return {
        "title": ink(image, ocr, title_region, GOLD, "HIGHEST SCORE") if filled else None,
        "title_bar": bounds(image, (140, 91, 890, 120), {(193, 173, 26), (228, 104, 24)}),
        "category_icons": icon_row(image, CATEGORY_CENTERS, 124, 196, 44),
        "faction_icons": icon_row(image, FACTION_CENTERS, 225, 307, 46),
        "category_separator": bounds(image, (138, 197, 892, 206), {(220, 172, 52)}),
        "headers": headers,
        "ranked_cells": score_ranks(image, ocr, filled),
        "world_map": {"frame": bounds(image, (418, 348, 665, 473), {ORANGE}), "content": map_content},
        "illustration_paint": art,
        "analysis_frame": bounds(image, (666, 348, 886, 630), {ORANGE}),
        "analysis_rows": analysis,
        "close": resign.control(image, ocr, (667, 632, 885, 665), (731, 638, 815, 655), "CLOSE",
                                 {(32, 8, 6), (136, 12, 12)}),
    }


def tooltip(image, ocr, label, top):
    left, _, right, _ = bounds(image, (100, top, 940, top + 1), {WHITE})
    region = (left, top, right, top + 14)
    if any(image.getpixel((x, top + 13)) != WHITE for x in range(left, right)):
        raise VisionError("Original Highest Score tooltip has no matching bottom rule")
    content = ink(image, ocr, (left + 2, top + 1, right - 2, top + 13), WHITE, label)
    return {"label": content["label"], "glyph_bounds": content["bounds"], "frame": list(region)}


def category_tip(image, ocr, board, label, index):
    tip = tooltip(image, ocr, label, 105)
    delta = ImageChops.difference(image, board)
    delta.paste((0, 0, 0), tip["frame"])
    icon_change = delta.getbbox()
    center = CATEGORY_CENTERS[index]
    if icon_change:
        x1, y1, x2, y2 = icon_change
        if not center - 44 <= x1 < x2 <= center + 45 or not 124 <= y1 < y2 <= 196:
            raise VisionError("Original Highest Score category changed pixels outside its tooltip and icon")
    icons = icon_row(image, CATEGORY_CENTERS, 124, 196, 44)
    return {"tooltip": tip, "icon_delta": list(icon_change) if icon_change else None,
            "observed_icon": icons[index]}


def replay(image, ocr):
    region = (253, 130, 757, 608)
    counts = Counter(image.crop(region).getdata())
    layers = [{"rgb": list(color), "bounds": bounds(image, region, {color}), "pixels": counts[color]}
              for color in sorted(REPLAY_COLORS)]
    return {
        "title": ink(image, ocr, (463, 87, 563, 108), resign.BLUE, "REPLAY: 2100"),
        "frame": bounds(image, (112, 84, 912, 684), {(73, 108, 61)}),
        "title_frame": bounds(image, (114, 87, 910, 111), {(35, 59, 34)}),
        "map_paint": bounds(image, region, REPLAY_COLORS),
        "map_layers": layers,
        "close": resign.control(image, ocr, (113, 657, 911, 684), (477, 662, 550, 680), "CLOSE"),
    }


def main_menu(image, vision, path):
    overview, controls = vision.read_image(image, path)
    labels = ["START GAME", "QUICK START", "SCENARIO", "LOAD GAME", "MULTIPLAYER", "VIEW CREDITS", "EXIT GAME"]
    if overview["entries"] != labels or overview["selected"] != ["START GAME"]:
        raise VisionError("Original Replay has not returned to its main menu")
    normal = {(84, 172, 148), (94, 162, 137)}
    selected = {(176, 232, 188), (193, 240, 204)}
    return [
        {"label": row["text"], "selected": row["selected"],
         "glyph_bounds": bounds(image, (685, row["y"] - 12, 985, row["y"] + 13), selected if row["selected"] else normal)}
        for row in controls
    ]


def observe(driver, context, path, step, world, board, baseline):
    previous, failure = None, None
    deadline = time.monotonic() + 25
    vision = context.vision
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            with vision.Image.open(path) as screenshot:
                image = screenshot.convert("RGB")
            if image.size != resign.SIZE:
                raise ProtocolError("Original Highest Score requires the declared viewport")
            memory = original.NativeMemory(driver)
            try:
                native = resign.main_view(memory)
                native["base_count"] = memory.image_word(0x009A64CC, signed=True)
                native["unit_count"] = memory.image_word(0x009A64C8, signed=True)
            finally:
                memory.close()
            view = step["view"]
            if view == "board":
                paint = scores(image, vision, True)
            elif view == "category":
                paint = category_tip(image, vision, board, step["tooltip"], step["index"])
            elif view == "faction":
                paint = scores(image, vision, step["filled"])
                paint["tooltip"] = tooltip(image, vision, step["tooltip"], 211)
                icons = paint["faction_icons"]
                index = step["index"]
                if index == 0 and icons != baseline:
                    raise VisionError("Original Gaian faction icon did not restore its initial paint")
                if index != 0 and (icons[index]["bright_pixels"] <= baseline[index]["bright_pixels"]
                                   or icons[0]["bright_pixels"] >= baseline[0]["bright_pixels"]):
                    raise VisionError("Original score filter did not highlight the declared faction")
            elif view == "replay":
                paint = replay(image, vision)
            else:
                if (native["turn"], native["alive_mask"], native["base_count"], native["unit_count"]) != (0, 1, 0, 0):
                    raise VisionError("Original Replay has not released the active world")
                paint = main_menu(image, vision, path)
            point = {"id": step["id"], "view": view, "input": step.get("click"), "native": native, "paint": paint}
            if point == previous:
                if view != "exit" and original.native(driver) != world:
                    raise ProtocolError("Original retirement changed the guarded world before Replay Close")
                return point, image
            previous = point
        except VisionError as error:
            previous, failure = None, error
        time.sleep(.25)
    raise ProtocolError(f"Original Highest Score observation {step['id']} timed out: {failure}")


def capture(args, directory, case, prefix_case, prefix_evidence):
    from contextlib import ExitStack

    with ExitStack() as cleanup:
        setup_vision = original.base.FactionVision()
        cleanup.callback(setup_vision.vision.close)
        context = original.transport.base.ContextVision()
        cleanup.callback(context.vision.close)
        menu_vision = resign.menu.glyphs.IngameMenuVision()
        cleanup.callback(menu_vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        cleanup.callback(driver.close)
        map_data = original.base.arid_map()
        prefix = resign.capture(driver, setup_vision, context, menu_vision, directory, prefix_case, map_data)
        if prefix != prefix_evidence:
            raise ProtocolError("Original path to Planetary Archives differs from the frozen affirmative route")
        world = prefix["world"]
        board = None
        baseline = None
        trace = []
        for step in case["input"]["steps"]:
            if "click" in step:
                driver.click(*step["click"])
            point, frame = observe(driver, context, directory / f"{step['id']}.png", step, world, board, baseline)
            if step["view"] == "board":
                board = frame
                baseline = point["paint"]["faction_icons"]
            trace.append(point)
            with (directory / "progress.log").open("a") as log:
                print(step["id"], point["native"], file=log)
        expected = ("replay-open", "replay-resample")
        sample = [point for point in trace if point["id"] in expected]
        if len(sample) != 2 or sample[0]["paint"] != sample[1]["paint"]:
            raise ProtocolError("Original Replay sampling diverged on the declared no-round fixture")
        metadata = dict(driver.metadata, contract=case["algorithm"], map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=context.vision.version, ocr_model_sha256=context.vision.model_sha256)
        return dict(prefix=prefix, trace=trace, size=list(resign.SIZE), space=resign.spatial.VIEWPORT_SPACE), metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Highest Score case")
    case, = request["cases"]
    if case["input"]["prefix"] != PREFIX:
        raise ProtocolError("Original Highest Score requires the affirmative Archives route")
    reference_suite = read_json(resign.CASES)
    prefix_case, = [item for item in reference_suite["cases"] if item["id"] == PREFIX]
    prefix = validate_observations(read_json(PREFIX_EVIDENCE), reference_suite)[PREFIX]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="highest-score-", dir=args.artifacts))
    print(f"Private original Highest Score capture: {directory}", file=sys.stderr, flush=True)
    output, metadata = capture(args, directory, case, prefix_case, prefix)
    if fingerprint() != initial:
        raise ProtocolError("Original Highest Score recorder changed during capture")
    write_response(dict(metadata, adapter_sha256=initial), [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
