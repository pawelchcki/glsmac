#!/usr/bin/env python3
"""Follow the original Economic Victory ending past the epilogue."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
import time
from unittest.mock import patch

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import credits_motion_original as credits
from ui import energy_market_victory_original as victory
from ui import highest_score_original as highest
from ui import spatial
from ui.vision import MenuVision, VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/energy-market-ending.json"
DOCUMENT = UI / "energy-market-ending.md"
PRIOR = UI / "observations/smacx-gog-2.0-energy-market-victory.json"
ALGORITHM = "ui.energy_market_ending.v1"
RED = {(32, 8, 6), (136, 12, 12)}
ARCHIVE = highest.resign


def fingerprint():
    digest = sha256(victory.fingerprint().encode() + highest.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, PRIOR, Path(credits.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prior_ending():
    record = read_json(PRIOR)
    if record["repeat"] != 2 or record["reference"]["adapter_sha256"] != victory.fingerprint():
        raise ProtocolError("Expected the repeat-verified original Economic Victory")
    prior, = validate_observations(record, read_json(victory.CASES)).values()
    return prior


def score(image, ocr):
    rows = []
    for top, bottom, color, name, value in (
        (34, 49, ARCHIVE.GREEN, "POPULATION", "+1"),
        (49, 63, ARCHIVE.GREEN, "TECHNOLOGY", "+4"),
        (63, 77, ARCHIVE.GREEN, "ECONOMIC VICTORY", "+1158"),
        (77, 94, ARCHIVE.GREEN, "RARE LIFE FORMS -25%", "-290"),
        (102, 121, ARCHIVE.BRIGHT_GREEN, "ALPHA CENTAURI SCORE", "873"),
    ):
        rows.append({"label": ARCHIVE.glyph(image, ocr, (195, top, 428, bottom), color, name),
                     "value": highest.ink(image, ocr, (780, top, 830, bottom), color, value)})
    palette = {(53, 61, 115), ARCHIVE.BLUE, (120, 164, 212)}
    icons = []
    for index, left in enumerate(range(263, 516, 42)):
        area = (left, 713, left + 36, 756)
        icons.append({"index": index, "bounds": victory.bounds(image, area, palette),
                      "highlighted": (120, 164, 212) in image.crop(area).getdata()})
    if [icon["index"] for icon in icons if icon["highlighted"]] != [6]:
        raise VisionError("Original score icon is not selected")
    return {
        "frame_bounds": victory.bounds(image, (190, 6, 833, 507), {(59, 90, 51)}),
        "title": ARCHIVE.glyph(image, ocr, (382, 8, 651, 27), ARCHIVE.SCORE_BLUE, "GAIAN ALPHA CENTAURI SCORE"),
        "rows": rows,
        "datalinks": ARCHIVE.control(image, ocr, (262, 506, 512, 533), (330, 512, 442, 528), "DATALINKS"),
        "close": victory.button(image, ocr, (512, 506, 762, 533), "CLOSE"),
        "hud_caption": ARCHIVE.glyph(image, ocr, (405, 580, 695, 602), ARCHIVE.SCORE_BLUE,
                                    "GAIAN ALPHA CENTAURI SCORE, M.Y. 2121"),
        "hud_icons": icons,
    }


def archives(image, ocr):
    lines = []
    for top, bottom in ((475, 491), (495, 511), (515, 531), (535, 565),
                        (569, 584), (589, 604), (609, 624), (629, 644)):
        region = (431, top, 872, bottom)
        selected = ARCHIVE.WHITE in image.crop(region).getdata()
        ink = ARCHIVE.WHITE if selected else ARCHIVE.ORANGE
        lines.append({"index": len(lines), "glyph_bounds": victory.bounds(image, region, {ink}),
                      "selected": selected})
    if [line["index"] for line in lines if line["selected"]] != [0]:
        raise VisionError("Original economic ending Archives highlight is different")
    return {
        "title": [ARCHIVE.glyph(image, ocr, (192, 107, 370, 134), ARCHIVE.WHITE, "WELCOME TO THE"),
                  ARCHIVE.glyph(image, ocr, (185, 136, 376, 169), ARCHIVE.WHITE, "PLANETARY ARCHIVES")],
        "explanation_bounds": victory.bounds(image, (154, 392, 395, 484), {ARCHIVE.ORANGE}),
        "art": {
            "book": victory.bounds(image, (185, 215, 375, 375), {(53, 61, 115)}),
            "portrait": victory.bounds(image, (230, 515, 325, 627), {(53, 61, 115)}),
            "divider": victory.bounds(image, (413, 110, 427, 649), {ARCHIVE.GREEN}),
        },
        "works": lines,
        "rating": ARCHIVE.glyph(image, ocr, (468, 647, 731, 670), ARCHIVE.WHITE, "ALPHA CENTAURI RATING: 32%"),
        "close": victory.button(image, ocr, (758, 643, 895, 678), "CLOSE", RED),
    }


def highest_score(image, ocr):
    high = highest
    headers = []
    for label, left, right in (("TOP 5 SCORES", 144, 415), ("WORLD MAP", 418, 665), ("SCORE ANALYSIS", 667, 885)):
        area = (left, 316, right, 349)
        headers.append(dict(high.ink(image, ocr, area, high.GOLD, label),
                            frame=victory.bounds(image, area, high.SCORE_FRAME)))
    ranks = []
    for top, bottom in ((349, 409), (412, 471), (475, 534), (538, 598), (601, 662)):
        ranks.append({"frame": victory.bounds(image, (145, top - 1, 414, bottom + 1), {high.ORANGE})})
    ranks[0]["lines"] = [
        high.ink(image, ocr, area, ARCHIVE.WHITE, label)
        for area, label in (((180, 351, 375, 367), "LADY DEIRDRE"), ((180, 368, 375, 384), "GAIANS"),
                            ((226, 386, 263, 401), "32%"))
    ]
    year = high.ink(image, ocr, (294, 386, 332, 401), ARCHIVE.WHITE, "2121")
    ranks[0]["mission_year"] = {**year, "full_glyph_bounds": victory.bounds(
        image, (264, 386, 332, 401), {ARCHIVE.WHITE})}
    analysis = []
    for index, (label, value) in enumerate((
        ("HIGHEST SCORE", None), ("HIGHEST TECH LEVEL SCORE", None), ("HIGHEST ENERGY RESERVES", None),
        ("SCORE", None), ("HIGHEST POPULATION SCORE", None), ("ECONOMIC VICTORY", None),
        ("SECRET PROJECTS", "0"), ("TECHNOLOGIES", "4"), ("ENERGY RESERVES", "19"), ("POPULATION", "1"),
        ("DIFFICULTY", "CITIZEN"), ("RARE LIFE FORMS", "-25%"), ("ALPHA CENTAURI SCORE", "873"),
        ("ALPHA CENTAURI RATING", "32%"),
    )):
        top = 350 + 17 * index
        left = 825 if value == "CITIZEN" else 845
        label_end = left if value else 881
        row = {"label": high.ink(image, ocr, (673, top, label_end, top + 16), high.ORANGE, label)}
        if value:
            observed = victory.market.glyph(image, ocr, (left, top, 881, top + 16), {high.ORANGE})
            if observed["label"] != value:
                raise VisionError(f"Original Highest Score value for {label} differs from {value}")
            row["value"] = observed
        analysis.append(row)
    map_area = (423, 350, 659, 467)
    return {
        "title": high.ink(image, ocr, (431, 92, 607, 118), high.GOLD, "HIGHEST SCORE"),
        "title_bar": victory.bounds(image, (140, 91, 890, 120), {(193, 173, 26), (228, 104, 24)}),
        "category_icons": high.icon_row(image, high.CATEGORY_CENTERS, 124, 196, 44),
        "faction_icons": high.icon_row(image, high.FACTION_CENTERS, 225, 307, 46),
        "headers": headers,
        "ranks": ranks,
        "world_map": {
            "frame": victory.bounds(image, (418, 348, 665, 473), {high.ORANGE}),
            "viewport_outline": victory.bounds(image, map_area, {high.WHITE}),
            "terrain_paint": victory.bounds(image, map_area, {(80, 65, 51)}),
            "green_marker": victory.bounds(image, map_area, {(0, 235, 0)}),
        },
        "illustration_bounds": spatial.measure_bounds(image, (422, 479, 659, 606),
                                                        lambda pixel: pixel not in high.STRIPES),
        "analysis_frame": victory.bounds(image, (666, 348, 886, 630), {high.ORANGE}),
        "analysis": analysis,
        "close": ARCHIVE.control(image, ocr, (667, 632, 885, 665), (731, 638, 815, 655), "CLOSE", RED),
    }


def replay(image, ocr, caption):
    region = (253, 130, 757, 608)
    counts = Counter(image.crop(region).getdata())
    layers = [{"rgb": list(color), "bounds": victory.bounds(image, region, {color}), "pixels": counts[color]}
              for color in sorted(highest.REPLAY_COLORS)]
    return {
        "title": caption,
        "frame": victory.bounds(image, (112, 84, 912, 684), {(73, 108, 61)}),
        "map_layers": layers,
        "close": victory.button(image, ocr, (113, 657, 911, 684), "CLOSE"),
    }


def game_over(image, ocr, selected):
    choices = []
    for index, (top, label) in enumerate(((420, "GOOD!"), (442, "WAIT,"))):
        active = image.getpixel((810, top + 8)) in ARCHIVE.SELECTED
        if active != (index == selected):
            raise VisionError("Original Game Over selection has not settled")
        glyphs = victory.caption(image, ocr, (185, top + 1, 564, top + 19), label, {(0, 0, 0)})
        choices.append({**glyphs, "selected": active,
                        "bounds": victory.bounds(image, (182, top, 841, top + 20), victory.CONTROL)})
    return {
        "title": victory.caption(image, ocr, (432, 260, 593, 283), "GAME OVER, MAN!"),
        "message_glyph_bounds": victory.bounds(image, (385, 290, 843, 311), victory.market.DIALOG_INK),
        "illustration_bounds": spatial.measure_bounds(image, (177, 287, 379, 407), lambda pixel: max(pixel) >= 32),
        "choices": choices,
        "ok": victory.button(image, ocr, (182, 470, 840, 495)),
    }


def replay_caption(image, ocr):
    area = (455, 87, 580, 108)
    title = ARCHIVE.text(image, area, ARCHIVE.BLUE, ocr)
    year = re.fullmatch(r"REPLAY:\s*(\d{4})", title)
    if year is None:
        raise VisionError("Original Replay title has not settled")
    return {"label": title, "year": int(year[1]), "glyph_bounds": victory.bounds(image, area, {ARCHIVE.BLUE})}


def observe_replay(driver, vision, directory):
    previous = None
    years = []
    deadline = time.monotonic() + 25
    for index in range(100):
        if time.monotonic() >= deadline:
            break
        frame = directory / f"replay-motion-{index:02d}.png"
        image = credits.snapshot(driver, vision, frame)
        try:
            caption = replay_caption(image, vision.vision)
            years.append(caption["year"])
            if caption["year"] == 2120:
                point = replay(image, vision.vision, caption)
                if point == previous and any(2100 <= year < 2120 for year in years):
                    (directory / "replay-motion.json").write_text(json.dumps(years, indent=2) + "\n")
                    return {**point, "observed_earlier_year": True}
                previous = point
        except VisionError:
            previous = None
    raise ProtocolError(f"Original Replay did not reach a repeatable MY2120 after an earlier frame: {years}")


def state(driver):
    memory = original.NativeMemory(driver)
    try:
        native = ARCHIVE.main_view(memory)
        native["base_count"] = memory.image_word(0x009A64CC, signed=True)
        native["unit_count"] = memory.image_word(0x009A64C8, signed=True)
    finally:
        memory.close()
    if native["turn"]:
        native["world"] = original.native(driver)
        native["diplomacy"] = victory.market.diplomacy.native_diplomacy(driver)
        native["markets"] = victory.market.market_slots(driver)
    return native


def settled(driver, vision, directory, identity, expected_turn, modal, paint):
    path = directory / f"{identity}.png"
    previous, error = None, None
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            image = credits.snapshot(driver, vision, path)
            native = state(driver)
            if ((expected_turn is not None and native["turn"] != expected_turn)
                    or (modal is not None and native["modal_flag"] != modal)):
                actual = (native["turn"], native["modal_flag"])
                raise VisionError(f"Original context {actual} is awaiting {(expected_turn, modal)}")
            point = {"id": identity, "native": native, "paint": paint(image, vision.vision)}
            if point == previous:
                return point
            previous = point
        except VisionError as failure:
            previous, error = None, failure
        time.sleep(.2)
    raise ProtocolError(f"Original Economic Victory ending {identity} did not settle: {error}")


def follow_ending(driver, vision, directory, prior, choice, points):
    def record(identity, paint, turn=21, modal=1):
        point = settled(driver, vision, directory, identity, turn, modal, paint)
        points.append(point)
        (directory / "ending-progress.json").write_text(json.dumps(points, indent=2) + "\n")
        return point["paint"]

    def click(control):
        victory.market.click(driver, control["bounds"])

    # Keep the settled epilogue visible briefly before its background click.
    time.sleep(2.5)
    driver.click(511, 590)
    motion = credits.observe(driver, vision, directory, (credits.LOWER_BAND,))
    points.append({"id": "credits-entry", "native": state(driver), "paint": motion})
    driver.click(511, 590)
    click(record("score", score)["close"])
    click(record("archives", archives)["close"])
    click(record("highest-score", highest_score)["close"])
    replay_paint = observe_replay(driver, vision, directory)
    points.append({"id": "replay", "native": state(driver), "paint": replay_paint})
    click(replay_paint["close"])
    game = record("game-over", lambda image, ocr: game_over(image, ocr, 0))
    if choice == "continue":
        click(game["choices"][1])
        selected = record("continue-selected", lambda image, ocr: game_over(image, ocr, 1))
        click(selected["ok"])
        record("continue-on-map", lambda image, ocr: victory.read_paint(image, ocr, "map", 2121), modal=0)
        driver.click(890, 584)
        record("continue-next-year", lambda image, ocr: victory.read_paint(image, ocr, "map", 2122), turn=22, modal=0)
    else:
        click(game["ok"])
        menu = MenuVision()
        try:
            record("main-menu", lambda image, _ocr: highest.main_menu(image, menu, directory / "main-menu.png"),
                   turn=None, modal=None)
        finally:
            menu.close()
    expected_world = prior["trace"][-1]["world"]
    for point in points[:-1]:
        if point["native"]["world"] != expected_world:
            raise ProtocolError(f"Original Economic Victory world changed at {point['id']}")


def capture(case, args, directory, prior):
    points = []
    capture_observation = victory.observe

    def observe(driver, vision, frame, phase, year):
        point = capture_observation(driver, vision, frame, phase, year)
        if phase == "epilogue-page":
            if {"id": "epilogue-page", **point} != prior["trace"][-1]:
                raise ProtocolError("Original ending starts from a different epilogue")
            follow_ending(driver, vision, directory, prior, case["input"]["choice"], points)
        return point

    original_case, = read_json(victory.CASES)["cases"]
    with patch.object(victory, "observe", observe):
        metadata, prefix = victory.capture(original_case, args, directory, victory.prior_approval())
    if prefix != prior or [point["id"] for point in points] != case["input"]["checkpoints"]:
        raise ProtocolError("Original Economic Victory ending does not match its recorded prefix or declared route")
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": points}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Economic Victory ending cases")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    prior = prior_ending()
    results, reference = [], None
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(case, args, directory, prior)
        if reference is not None and metadata != reference:
            raise ProtocolError("Original Economic Victory ending runtime differs across cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("Original Economic Victory ending recorder changed during capture")
    write_response(dict(reference, contract=ALGORITHM, adapter_sha256=initial), results)


if __name__ == "__main__":
    main()
