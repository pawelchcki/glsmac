#!/usr/bin/env python3
"""Observe Classic Conquer timing out, scoring defeat and returning from Replay."""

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
from ui import classic_conquer_eradication_original as conquest
from ui import classic_scenario_victory_original as parameters_ui
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-conquer-time-limit.json"
LAUNCH = HERE / "observations/smac-gog-classic-conquer-capture.json"
first, stock = conquest.first, conquest.stock
hq, editor, hud, turn = conquest.hq, conquest.editor, conquest.hud, conquest.turn
GRAY_BLUE = (104, 140, 196)
SCORE_GREEN = (88, 140, 44)
TOTAL_GREEN = (16, 228, 0)
REPLAY_LAYERS = ((68, 133, 145), (0, 235, 0), (164, 176, 232))
TURN_COMPLETE = (780, 569, 1019, 598)


def fingerprint():
    digest = hashlib.sha256(conquest.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, LAUNCH, Path(parameters_ui.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def campaign(image, ocr, year):
    _, energy = hq.map_reserves(image, ocr)
    return {"year": first.facility.campaign(image, ocr, year), "energy": energy}


def parameters(image, ocr, step):
    rows = []
    expected = (3, 3, 100, 100, 2100, step["final_year"])
    for index, name in enumerate(parameters_ui.PARAMETERS):
        y = 293 + 23 * index
        field = (456, y, 506, y + 21)
        is_selected = any(color == parameters_ui.SELECTION
                          for _, color in image.crop(field).getcolors(8192))
        if is_selected != (index != 5 or not step.get("draft", False)):
            raise VisionError("original Conquer Scenario Parameters text selection differs")
        ink = editor.BLACK if is_selected else parameters_ui.INPUT_INK
        selection = hq.bounds(image, field, {parameters_ui.SELECTION}) if is_selected else None
        region = tuple(selection) if selection else (456, y + 3, 489, y + 19)
        entry = {"selection": selection, "bounds": hq.bounds(image, region, {ink})}
        if index < len(expected):
            value = stock.paint.text(image, region, ink, ocr, compact=True)
            if value != str(expected[index]):
                raise VisionError(f"original Conquer {name} reads {value!r}")
            entry["value"] = int(value)
        rows.append({"label": editor.label(image, ocr, (199, y + 3, 455, y + 20), name, parameters_ui.INPUT_INK),
                     "entry": entry})
    return {
        "frame": hq.bounds(image, (187, 255, 837, 464), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (383, 258, 648, 282), "SCENARIO PARAMETERS"),
        "rows": rows,
        "campaign": campaign(image, ocr, 2169),
        **parameters_ui.buttons(image, ocr, 471),
    }


def map_pose(image, ocr, year):
    paint = campaign(image, ocr, year)
    tile = conquest.selected_tile(image, ocr, [30, 22])
    return {"campaign": paint, "tile": tile,
            "rover": first.label(image, ocr, (27, 637, 122, 654), "UNITY ROVER", ink=conquest.GREEN),
            "home": first.label(image, ocr, (10, 679, 130, 696), "BUNKER 118", ink=conquest.GREEN),
            "turn_complete": {"bounds": hq.bounds(image, TURN_COMPLETE, {hud.ORANGE_TEXT}),
                              "glyph": turn.label(image, ocr, (833, 574, 977, 591), "TURN COMPLETE", hud.ORANGE_TEXT)}}


def objectives(image, ocr, year):
    area = (178, 346, 524, 374)
    text = stock.paint.text(image, area, editor.BLUE, ocr)
    number = re.fullmatch(r"GAIAN BASES CONQUERED SO FAR:\s*(\d+)", text)
    if not number:
        raise VisionError(f"original Conquer objective counter is unreadable: {text!r}")
    return {"frame": hq.bounds(image, (165, 255, 860, 550), {editor.OUTLINE}),
            "title": first.label(image, ocr, (418, 259, 606, 283), "GAIAN CONQUEST!"),
            "counter": {"amount": int(number[1]), "bounds": hq.bounds(image, area, {editor.BLUE})},
            "description": first.body_lines(image, (178, 307, 845, 338)),
            "ok": editor.button(image, ocr, (178, 397, 845, 429), (493, 403, 530, 422), "OK"),
            "campaign": campaign(image, ocr, year)}


def deadline(image, ocr):
    return {
        "frame": hq.bounds(image, (165, 255, 860, 550), {editor.OUTLINE}),
        "title": first.label(image, ocr, (423, 259, 597, 282), "END OF SCENARIO"),
        "year": first.label(image, ocr, (468, 306, 557, 332), "M.Y. 2170", "M.¥. 2170"),
        "end": first.label(image, ocr, (438, 347, 588, 372), "END OF SCENARIO"),
        "ok": editor.button(image, ocr, (178, 397, 845, 429), (493, 403, 530, 422), "OK"),
        "campaign": campaign(image, ocr, 2170),
    }


def score(image, ocr):
    rows = []
    for y, label, value, color in (
        (42, "1 OBJECTIVES ACHIEVED", "+100", SCORE_GREEN),
        (70, "ALPHA CENTAURI SCORE", "100", TOTAL_GREEN),
    ):
        rows.append({"label": first.label(image, ocr, (194, y - 8, 392, y + 9), label, ink={color}),
                     "value": first.label(image, ocr, (789, y - 8, 828, y + 9), value, "+ 100" if value.startswith("+") else None, ink={color})})
    icons = []
    palette = {(53, 61, 115), editor.BLUE, (120, 164, 212)}
    for index, left in enumerate(range(263, 516, 42)):
        area = (left, 713, left + 36, 756)
        colors = {pixel for _, pixel in image.crop(area).getcolors(8192)}
        icons.append({"index": index, "bounds": hq.bounds(image, area, palette),
                      "selected": (120, 164, 212) in colors})
    if [row["index"] for row in icons if row["selected"]] != [6]:
        raise VisionError("original Spartan score report does not have its tab selected")
    return {
        "frame": hq.bounds(image, (190, 4, 834, 507), {(59, 90, 51)}),
        "title": first.label(image, ocr, (391, 6, 635, 28), "SPARTAN ALPHA CENTAURI SCORE", ink={GRAY_BLUE}),
        "rows": rows,
        "defeat": first.label(image, ocr, (194, 89, 282, 110), "DEFEAT!", ink={SCORE_GREEN}),
        "editor_mark": first.label(image, ocr, (430, 456, 599, 498), "CHEATED!", ink={(255, 0, 0)}),
        "datalinks": editor.button(image, ocr, (261, 505, 512, 533), (339, 510, 440, 530), "DATALINKS"),
        "close": editor.button(image, ocr, (511, 505, 762, 533), (603, 510, 672, 530), "CLOSE"),
        "hud": first.label(image, ocr, (393, 579, 719, 602), "SPARTAN ALPHA CENTAURI SCORE, M.Y. 2170", ink={GRAY_BLUE}),
        "icons": icons,
    }


def replay(image, ocr):
    map_area = (114, 110, 910, 658)
    layers = image.crop(map_area).getcolors(8192)
    counts = {color: count for count, color in layers}
    return {
        "frame": hq.bounds(image, (112, 84, 912, 684), {(73, 108, 61)}),
        "title": first.label(image, ocr, (455, 86, 570, 109), "REPLAY: 2169"),
        "year": 2169,
        "map_bounds": hq.bounds(image, map_area, set(REPLAY_LAYERS)),
        "map_layers": [{"rgb": list(ink), "bounds": hq.bounds(image, map_area, {ink}), "pixels": counts[ink]}
                       for ink in REPLAY_LAYERS],
        "close": editor.button(image, ocr, (113, 656, 911, 684), (474, 663, 553, 681), "CLOSE"),
    }


def game_over(image, ocr, choice):
    result = {
        "frame": hq.bounds(image, (166, 255, 860, 550), {editor.OUTLINE}),
        "title": first.label(image, ocr, (432, 259, 593, 284), "GAME OVER, MAN!"),
        "message": first.label(image, ocr, (384, 288, 840, 314),
                               "SO THIS GAME IS, LIKE, OVER. NO FURTHER SCORE WILL BE ENTERED."),
        "art_bounds": stock.spatial.measure_bounds(image, (177, 287, 379, 407), lambda color: max(color) >= 32),
        "choices": [], "ok": editor.button(image, ocr, (179, 469, 843, 496), (493, 475, 530, 491), "OK"),
        "campaign": campaign(image, ocr, 2170),
    }
    choices = ((420, "GOOD! I’M DONE! NOW GO AWAY!"), (442, "WAIT, LEMME JUST PLAY A COUPLE MORE TURNS..."))
    for index, (top, phrase) in enumerate(choices):
        active = image.getpixel((810, top + 8)) in editor.SELECTED
        if active != (index == choice):
            raise VisionError("original Game Over choice focus differs")
        result["choices"].append({"label": first.label(image, ocr, (185, top + 1, 610, top + 19),
                                                        phrase, phrase.replace("’", "'"), ink={editor.BLACK}),
                                  "selected": active,
                                  "bounds": hq.bounds(image, (182, top, 841, top + 20),
                                                      editor.SELECTED if active else editor.NORMAL)})
    return result


def observe(image, ocr, step):
    view = step["view"]
    if view == "parameters":
        return parameters(image, ocr, step)
    if view in ("editor", "editor-off", "map"):
        paint = map_pose(image, ocr, step.get("year", 2169))
        if view == "editor":
            paint["editor"] = first.label(image, ocr, (546, 602, 717, 616), "EDITING: ELEVATIONS",
                                           ink={editor.EDITOR_GREEN})
        if view == "editor-off":
            paint["editor_deactivated"] = first.label(image, ocr, (387, 520, 637, 549),
                                                       "SCENARIO EDITOR DEACTIVATED.", ink={(232, 212, 140)})
        return paint
    if view == "objectives":
        return objectives(image, ocr, step["year"])
    if view == "turn-warning":
        return {"warning": turn.warned(image, ocr, step["affirmative"]), "campaign": campaign(image, ocr, 2169)}
    if view == "end":
        return deadline(image, ocr)
    if view == "score":
        return score(image, ocr)
    if view == "replay":
        return replay(image, ocr)
    if view == "game-over":
        return game_over(image, ocr, step["choice"])
    raise ProtocolError(f"unknown original deadline viewpoint {view!r}")


def replay_boundary(driver):
    with ExitStack() as close:
        memory = first.native.ClassicMemory(driver)
        close.callback(memory.close)
        return {"map_dimensions": [memory.word(field) for field in (first.native.MAP_WIDTH, first.native.MAP_HEIGHT)],
                "base_count": memory.word(first.native.BASE_COUNT), "unit_count": memory.word(first.native.UNIT_COUNT)}


def validate_route(trace):
    points = {point["id"]: point for point in trace}
    starting = trace[0]["world"]
    ended = points["end-of-scenario"]["world"]
    before_end = trace[:trace.index(points["end-of-scenario"])]
    if any(point["world"] != starting for point in before_end):
        raise ProtocolError("original scenario changed actor state before time-limit confirmation")
    for identity in ("spartan-defeat-score", "game-over", "continue-selected", "returned-to-scenario",
                     "objectives-after-continuation", "continued-map"):
        if points[identity]["world"] != ended:
            raise ProtocolError(f"original Conquer changed the restored world at {identity}")
    if (starting["units"] != ended["units"] or starting["players"] != ended["players"]
            or starting["bases"][:-1] != ended["bases"][:-1]):
        raise ProtocolError("original Conquer deadline changed an actor or Gaian objective base")
    initial, final = (points[key]["locations"]["counter"]["amount"] for key in
                      ("objectives-before-deadline", "objectives-after-continuation"))
    if (initial, final) != (1, 1) or ended["players"][0]["base_slots"] != [1, 4]:
        raise ProtocolError("original Conquer objective progress or unresolved Gaian holdings differ")


def capture(driver, ocr, folder, spec):
    prefix_suite = read_json(first.CASES)
    prefix, = prefix_suite["cases"]
    raw = read_json(LAUNCH)
    old_trace = validate_observations(raw, prefix_suite)[spec["launch_prefix"]]["trace"]
    asset = driver.executable.parent / "scenarios" / prefix["input"]["asset"]
    if (hashlib.sha256(asset.read_bytes()).hexdigest() != prefix["input"]["asset_sha256"]
            or hashlib.sha256((asset.parent / "scenario.txt").read_bytes()).hexdigest() != spec["scenario_text_sha256"]):
        raise ProtocolError("unsupported original Classic Conquer scenario")
    driver.start()
    title = stock.classic.settled(driver, ocr, folder / "title.png", stock.classic.MAIN_CENTERS, "START GAME", 0)
    matched = [{"id": "title", "view": "main", "locations": title}]
    for step in prefix["input"]["steps"][:spec["launch_checkpoints"] - 1]:
        first.press(driver, step["actions"])
        locations = stock.landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                           lambda image: first.observe(image, ocr, step))
        point = {"id": step["id"], "view": step["view"], "locations": locations}
        if step.get("world"):
            point["world"] = first.read_world(driver)
        matched.append(point)
    if canonical(matched) != canonical(old_trace[:spec["launch_checkpoints"]]):
        raise ProtocolError("original deadline route differs from the frozen Conquer launcher")
    trace = []
    for step in spec["steps"]:
        first.press(driver, step["actions"])
        view = step["view"]
        paint = stock.landing.settled(driver, ocr, folder / f"{step['id']}.png",
                                       lambda image: observe(image, ocr, step))
        point = {"id": step["id"], "view": view, "locations": paint}
        if view == "replay":
            point["replay_runtime"] = replay_boundary(driver)
        else:
            point["world"] = conquest.state(driver)
        trace.append(point)
        (folder / "time-limit-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    validate_route(trace)
    return {"size": [1024, 768], "space": stock.spatial.VIEWPORT_SPACE,
            "launch": {"case": spec["launch_prefix"], "checkpoints": len(matched),
                       "observation_sha256": hashlib.sha256(LAUNCH.read_bytes()).hexdigest()},
            "scenario_text_sha256": spec["scenario_text_sha256"], "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Classic Conquer deadline case")
    case, = request["cases"]
    saved = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-conquer-time-limit-", dir=args.artifacts))
    print(f"Private Classic Conquer deadline frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = stock.MenuVision()
        close.callback(ocr.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, folder, case["input"])
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=saved,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if saved != fingerprint():
        raise ProtocolError("original Classic Conquer deadline recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
