#!/usr/bin/env python3
"""Observe the ordinary final city capture and eradication in Classic Conquer."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_conquer_capture_original as first
from ui import classic_first_turn_warning_original as turn
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-conquer-eradication.json"
PREFIX = HERE / "observations/smac-gog-classic-conquer-capture.json"
STAGING = [24, 12]
VIRGIN_SOIL = [23, 13]
OUTLYING_ROVER = [26, 14]
hq, editor, hud, stock = first.hq, first.editor, first.hud, first.stock
GREEN = {hud.GREEN_TEXT}
BATTLE_DETAIL = {(60, 148, 124), (212, 208, 116)}


def fingerprint():
    digest = hashlib.sha256(first.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX, Path(turn.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def state(driver):
    with ExitStack() as close:
        memory = first.native.ClassicMemory(driver)
        close.callback(memory.close)
        width, height, base_count, unit_count, pointer = (memory.word(field) for field in
            (first.native.MAP_WIDTH, first.native.MAP_HEIGHT, first.native.BASE_COUNT,
             first.native.UNIT_COUNT, first.native.MAP_POINTER))
        if (width, height) != (48, 48) or base_count != 6 or not 8 <= unit_count <= 10 or not pointer:
            raise ProtocolError("original Conquer world dimensions, actor counts or map differ")

        def position(raw):
            x, y = struct.unpack_from("<hh", raw)
            return {"x": x, "y": y, "tile_offset_bytes": first.native.tile_offset(x, y, width, height)}

        units = []
        for slot in range(unit_count):
            raw = memory.image(first.native.UNIT_TABLE + first.native.UNIT_STRIDE * slot, first.native.UNIT_STRIDE)
            owner, design, home = raw[14], first.scalar(raw, 10, "<h"), first.scalar(raw, 46, "<h")
            if not (0 <= owner <= 7 and 0 <= design < 512 and -1 <= home < base_count):
                raise ProtocolError("original Conquer unit owner, design or home slot is invalid")
            name = first.native.name(memory.image(first.native.PROTOTYPE_TABLE + first.native.PROTOTYPE_STRIDE * design, 32))
            units.append({"slot": slot, **position(raw), "owner": owner, "prototype_name": name, "design": design,
                          "home_slot": home, "damage": raw[16], "order": raw[17], "moves_spent": raw[40]})

        bases = []
        for slot in range(base_count):
            raw = memory.image(first.native.BASE_TABLE + first.native.BASE_STRIDE * slot, first.native.BASE_STRIDE)
            owner, population = raw[4], raw[6]
            waiting, project, minerals = (first.scalar(raw, offset) for offset in (76, 80, 64))
            if not (1 <= owner <= 7 and 1 <= population <= 127 and waiting == 0 and 0 <= project < 512 and minerals >= 0):
                raise ProtocolError("original Conquer base owner, population or production is invalid")
            project_label = memory.image(first.native.PROTOTYPE_TABLE + first.native.PROTOTYPE_STRIDE * project, 32)
            bases.append({"slot": slot, **position(raw), "name": first.native.name(raw[19:43]), "owner": owner,
                          "population": population, "project": project, "minerals": minerals, "waiting_count": waiting,
                          "project_name": first.native.name(project_label) if project_label[0] else None,
                          "supported_unit_slots": [unit["slot"] for unit in units if unit["home_slot"] == slot]})

        tiles = []
        for xy in (STAGING, VIRGIN_SOIL, OUTLYING_ROVER):
            offset = first.native.tile_offset(*xy, width, height)
            flags = first.scalar(memory.read(pointer + offset + 8, 4), 0, "<I")
            tiles.append({"xy": xy, "tile_offset_bytes": offset, "has_base": bool(flags & first.native.BASE_PRESENT),
                          "has_unit": bool(flags & first.native.UNIT_PRESENT)})
        if (base_count, unit_count, pointer) != tuple(memory.word(field) for field in
                (first.native.BASE_COUNT, first.native.UNIT_COUNT, first.native.MAP_POINTER)):
            raise ProtocolError("original Conquer world changed during the selected checkpoint")
    players = [{"slot": slot, "base_slots": [row["slot"] for row in bases if row["owner"] == slot],
                "unit_slots": [row["slot"] for row in units if row["owner"] == slot]}
               for slot in range(1, 8)]
    return {"map_dimensions": [width, height], "bases": bases, "units": units, "players": players,
            "native_unit_slots": [unit["slot"] for unit in units if unit["owner"] == 0], "focus_tiles": tiles}


def objectives(image, ocr):
    area = (178, 346, 524, 374)
    text = stock.paint.text(image, area, editor.BLUE, ocr)
    count = re.fullmatch(r"GAIAN BASES CONQUERED SO FAR:\s*(\d+)", text)
    if not count:
        raise VisionError(f"original Conquer objective counter is unreadable: {text!r}")
    return {"frame": hq.bounds(image, (165, 255, 860, 550), {editor.OUTLINE}),
            "title": first.label(image, ocr, (418, 259, 606, 283), "GAIAN CONQUEST!"),
            "description": first.body_lines(image, (178, 307, 845, 338)),
            "counter": {"value": int(count[1]), "bounds": hq.bounds(image, area, {editor.BLUE})},
            "ok": editor.button(image, ocr, (178, 397, 845, 429), (493, 403, 530, 422), "OK"),
            "campaign": first.viewport(image, ocr)}


def selected_tile(image, ocr, xy):
    tile = first.transfer.tile_readback(image, ocr)
    if tile["coordinates"] != xy:
        raise VisionError(f"original Conquer selected {tile['coordinates']}, expected {xy}")
    return tile


def rover(image, ocr, xy, active):
    return {"tile": selected_tile(image, ocr, xy),
            "name": first.label(image, ocr, (23, 637, 122, 654), "UNITY ROVER", ink=GREEN),
            "morale": first.label(image, ocr, (10, 666, 123, 683), "ELITE (+)", "ELITE(+)", ink=GREEN),
            "home": first.label(image, ocr, (10, 680, 123, 695), "INDEPENDENT", ink=GREEN),
            "moves": first.label(image, ocr, (10, 694, 123, 710), f"MOVES: {3 if active else 1}", ink=GREEN),
            "order": first.label(image, ocr, (10, 707, 127, 724), "NO ORDERS", ink=GREEN),
            "frame": hq.bounds(image, (6, 569, 139, 761), {hud.GREEN_OUTLINE})}


def map_view(image, ocr, view):
    paint = {"campaign": first.viewport(image, ocr)}
    if view in ("first-map", "last-map"):
        paint["rover"] = rover(image, ocr, first.DESTINATION if view == "first-map" else VIRGIN_SOIL, False)
        if view == "last-map":
            paint["turn_complete"] = {
                "bounds": hq.bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT}),
                "title": turn.label(image, ocr, (833, 574, 977, 591), "TURN COMPLETE", hud.ORANGE_TEXT),
            }
    elif view in ("editor", "water", "ground"):
        paint["editor"] = first.label(image, ocr, (546, 602, 717, 616), "EDITING: ELEVATIONS", ink={editor.EDITOR_GREEN})
        if view in ("water", "ground"):
            water = view == "water"
            paint["tile"] = selected_tile(image, ocr, [24, 14] if water else STAGING)
            paint["terrain"] = first.label(image, ocr, (140, 621, 230, 637), "OCEAN SHELF" if water else "ELEV: 416M", ink=GREEN)
    elif view == "defender":
        paint["tile"] = selected_tile(image, ocr, VIRGIN_SOIL)
        paint["defender"] = {
            "name": first.label(image, ocr, (20, 638, 125, 655), "SCOUT PATROL", ink=GREEN),
            "owner": first.label(image, ocr, (36, 652, 106, 667), "GAIAN", ink=GREEN),
            "morale": first.label(image, ocr, (37, 681, 100, 696), "GREEN", ink=GREEN),
        }
    else:
        paint["rover"] = rover(image, ocr, STAGING, True)
        if view == "editor-off":
            paint["editor_deactivated"] = first.label(image, ocr, (387, 520, 637, 549), "SCENARIO EDITOR DEACTIVATED.",
                                                       ink={(232, 212, 140)})
        if view == "ready":
            paint["target_marker"] = {
                "name": first.label(image, ocr, (447, 352, 513, 368), "VIRGIN SOIL", ink={first.FOREIGN_LABEL}),
                "objective": first.label(image, ocr, (438, 367, 521, 383), "OBJECTIVE", ink={first.FOREIGN_LABEL}),
            }
    return paint


def combat_result(image, ocr):
    return {"campaign": first.viewport(image, ocr),
            "attacker": {
                "pane": hq.bounds(image, (262, 577, 513, 748), {(35, 59, 34), (73, 108, 61)}),
                "name": first.label(image, ocr, (280, 657, 381, 676), "UNITY ROVER", ink={(137, 166, 166), (100, 124, 124), (80, 104, 104)}),
                "strength": first.label(image, ocr, (384, 629, 480, 644), "STRENGTH: 3.00", "STRENOTH: 3.00", ink=BATTLE_DETAIL),
                "power": first.label(image, ocr, (384, 643, 477, 659), "POWER: 7", ink=BATTLE_DETAIL),
            },
            "defender": {
                "pane": hq.bounds(image, (510, 577, 763, 748), {(35, 59, 34), (73, 108, 61)}),
                "name_first": first.label(image, ocr, (523, 657, 631, 676), "GAIAN SCOUT", ink={first.FOREIGN_LABEL}),
                "name_second": first.label(image, ocr, (523, 677, 631, 701), "PATROL", ink={first.FOREIGN_LABEL}),
                "strength": first.label(image, ocr, (631, 642, 726, 658), "STRENGTH: 1.09", "STRENOTH: 1.09", ink=BATTLE_DETAIL),
                "power": first.label(image, ocr, (632, 657, 726, 673), "POWER: 0", ink=BATTLE_DETAIL),
                "destroyed": first.label(image, ocr, (523, 599, 624, 618), "DESTROYED", "— DESTROYED —", ink={(196, 20, 20)}),
            }}


def notice(image, ocr, eradicated):
    body = (381, 288, 847, 333)
    lines = first.body_lines(image, body)
    text = " ".join(stock.paint.text(image, tuple(line), editor.BLUE, ocr) for line in lines)
    paint = {"frame": hq.bounds(image, (166, 255, 860, 550), {editor.OUTLINE}),
             "title": first.label(image, ocr, (421, 258, 604, 282), "SECURITY CHIEF"),
             "portrait_frame": hq.bounds(image, (175, 286, 381, 410), {editor.OUTLINE}),
             "text_lines": lines,
             "ok": editor.button(image, ocr, (179, 418, 844, 447), (492, 422, 530, 444), "OK"),
             "campaign": first.viewport(image, ocr),
             "rover": rover(image, ocr, VIRGIN_SOIL, False)}
    if eradicated:
        if "ERADICATED THE GAIANS" not in text or "LADY DEIRDRE HAS BEEN CAPTURED" not in text:
            raise VisionError(f"original Conquer eradication notice differs: {text!r}")
        paint.update(faction="Gaians", result="eradicated", leader="Lady Deirdre", leader_result="captured")
    else:
        match = re.search(r"SPARTANS SEIZE VIRGIN SOIL[!L]\s*(\d+) ENERGY CREDITS DIVERTED", text)
        if not match:
            raise VisionError(f"original Conquer Virgin Soil capture notice differs: {text!r}")
        paint.update(city="Virgin Soil", diverted_credits=int(match[1]))
    return paint



def preferences(image, ocr, step):
    panel = first.transfer.preferences.preferences(image, ocr, step["tab"])
    if step["tab"] == "audio-visual":
        checked = {row["label"]: row["checked"] for row in panel["rows"]}
        expected = step["presentation"]
        if any(checked[label] != expected for label in ("SECRET PROJECT MOVIES.", "INTERLUDES.")):
            raise VisionError("original Conquer presentation preferences differ")
    return panel


def city(image, ocr, tab):
    base = first.transfer.base
    reserves = base.home.city_guards(image, ocr)["city_reserves"]
    mineral_region = (454, 352, 511, 365)
    minerals = first.label(image, ocr, mineral_region, "002 - 000", "002-000", ink={base.MINERALS})
    support_area = (787, 598, 1012, 755)
    if any(color not in base.home.PANE_BACKGROUND for _, color in image.crop(support_area).getcolors(65536)):
        raise VisionError("original captured Virgin Soil unexpectedly supports a unit")
    return {
        "name": first.label(image, ocr, (399, 585, 629, 620), "VIRGIN SOIL", ink={first.OWNED_LABEL}),
        "year": first.label(image, ocr, (180, 453, 251, 471), "M.Y. 2169", "M.¥. 2169", ink=base.home.CITY_STATUS),
        "energy": reserves,
        "citizens": base.citizen_portraits(image, 1),
        "project": first.label(image, ocr, (13, 638, 132, 657), "SCOUT PATROL", ink={(53, 61, 115)}),
        "stock": first.facility.minerals.stock_grid(image, 0),
        "mineral_flow": {"intake": 2, "consumed": 0, "glyph": minerals},
        "queue": first.queue.read_queue(image, ocr, [], None),
        "tabs": first.facility.prior.city_tabs(image, ocr, tab),
        "support": {"title": first.label(image, ocr, (803, 573, 995, 596), "FORCES SUPPORTED", ink={base.home.BLUE}),
                    "frame": hq.bounds(image, (782, 569, 1018, 764), {base.city.city.OUTLINE}), "units": []},
        "stationed": {"frame": hq.bounds(image, (242, 698, 766, 764), {base.city.city.OUTLINE}),
                      "flag": hq.bounds(image, (246, 705, 280, 743), hud.FLAG),
                      "stats_bounds": hq.bounds(image, (252, 743, 302, 759), first.facility.prior.STATS)},
        "controls": {"rename": editor.button(image, ocr, (276, 510, 522, 539), (352, 514, 447, 533), "RENAME"),
                     "ok": editor.button(image, ocr, (528, 510, 772, 539), (628, 514, 674, 533), "OK")},
    }


def victory(image, ocr):
    body = (177, 382, 845, 432)
    lines = first.body_lines(image, body)
    text = " ".join(stock.paint.text(image, tuple(line), editor.BLUE, ocr) for line in lines)
    if "WIPED OUT THE GAIAN FACTION" not in text:
        raise VisionError(f"original Classic victory reason differs: {text!r}")
    _, reserves = hq.map_reserves(image, ocr)
    return {
        "frame": hq.bounds(image, (165, 255, 860, 550), {editor.OUTLINE}),
        "title": first.label(image, ocr, (452, 260, 573, 282), "VICTORY"),
        "congratulations": first.label(image, ocr, (179, 306, 343, 333), "CONGRATULATIONS!"),
        "leader": first.label(image, ocr, (177, 347, 423, 375), "COLONEL SANTIAGO OF THE SPARTANS"),
        "outcome": "scenario-victory",
        "reason": "Gaian faction wiped out",
        "reason_lines": lines,
        "year": first.facility.campaign(image, ocr, 2170),
        "energy": reserves,
        "ok": editor.button(image, ocr, (178, 457, 844, 487), (490, 463, 532, 480), "OK"),
    }


def observe(image, ocr, step):
    view = step["view"]
    if view == "objectives":
        return objectives(image, ocr)
    if view in ("design", "morale", "contact", "hostile"):
        return first.observe(image, ocr, step)
    if view == "combat":
        return combat_result(image, ocr)
    if view == "preferences":
        return preferences(image, ocr, step)
    if view == "city":
        return city(image, ocr, step["tab"])
    if view == "turn-warning":
        return {"warning": turn.warned(image, ocr, step["affirmative"]), "campaign": first.viewport(image, ocr)}
    if view == "victory":
        return victory(image, ocr)
    if view in ("capture", "eradication"):
        return notice(image, ocr, view == "eradication")
    return map_view(image, ocr, view)


def validate_route(trace):
    points = {entry["id"]: entry for entry in trace}
    start = points["objectives-after-first-capture"]
    ready = points["second-attack-ready"]["world"]
    combat = points["virgin-soil-defender-defeated"]["world"]
    captured = points["virgin-soil-captured"]["world"]
    announced = points["gaian-eradication-announced"]["world"]
    if start["locations"]["counter"]["value"] != 2 or start["world"]["players"][0]["base_slots"] != [4]:
        raise ProtocolError("original Conquer post-High Garden objective boundary differs")
    if [point["bases"][4]["owner"] for point in (ready, combat, captured, announced)] != [1, 1, 5, 5]:
        raise ProtocolError("original Conquer final base ownership transition differs")
    if [len(point["units"]) for point in (start["world"], ready, combat, captured, announced)] != [9, 10, 9, 8, 8]:
        raise ProtocolError("original Conquer final actor counts differ")
    if (captured["players"][0]["base_slots"] or captured["players"][0]["unit_slots"]
            or captured["units"] != announced["units"]
            or points["virgin-soil-captured"]["locations"]["diverted_credits"] != 0):
        raise ProtocolError("original Conquer defeated faction, credits or eradication boundary differs")
    post = points["objectives-after-last-capture"]
    finished = points["scenario-victory"]
    outcomes = [post["locations"]["counter"]["value"], finished["locations"]["outcome"]]
    if outcomes != [3, "scenario-victory"] or finished["world"]["players"][0]["unit_slots"]:
        raise ProtocolError("original Conquer did not report the expected objective and victory")



def settled_step(driver, ocr, folder, step):
    def read(image):
        paint = observe(image, ocr, step)
        if step["view"] == "combat" and len(state(driver)["units"]) != 9:
            # The result panel paints the damage before the deleted unit slot compacts.
            raise VisionError("waiting for original Conquer combat teardown")
        return paint

    return stock.landing.settled(driver, ocr, folder / f"{step['id']}.png", read)


def capture(driver, ocr, folder, config):
    prefix_cases = read_json(first.CASES)
    prefix_case, = prefix_cases["cases"]
    expected = validate_observations(read_json(PREFIX), prefix_cases)[config["prefix"]]
    source = driver.executable.parent / "scenarios" / Path(prefix_case["input"]["asset"]).parent / "scenario.txt"
    if hashlib.sha256(source.read_bytes()).hexdigest() != config["scenario_text_sha256"]:
        raise ProtocolError("unsupported Original Classic Conquer scenario script fingerprint")
    replay = first.capture(driver, ocr, folder, prefix_case["input"])
    if canonical(replay) != canonical(expected):
        raise ProtocolError("original Conquer result route differs from the accepted first capture")
    trace, rng_readback = [], None
    for step in config["steps"]:
        identity = step["id"]
        if step.get("seed_before"):
            rng_readback = first.seed(driver, folder, config["seed"])
        first.press(driver, step["actions"])
        paint = settled_step(driver, ocr, folder, step)
        trace.append({"id": identity, "view": step["view"], "locations": paint, "world": state(driver)})
        (folder / "eradication-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        if step["view"] == "combat":
            # The attack panel paints the final result before the input lock releases.
            time.sleep(1.35)
    validate_route(trace)
    return {"size": [1024, 768], "space": stock.spatial.VIEWPORT_SPACE,
            "prefix": {"case": config["prefix"], "checkpoints": len(replay["trace"]),
                       "observation_sha256": hashlib.sha256(PREFIX.read_bytes()).hexdigest()},
            "scenario_text_sha256": config["scenario_text_sha256"], "seed_readback": rng_readback, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Classic Conquer eradication case")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-conquer-eradication-", dir=args.artifacts))
    print(f"Private Classic Conquer eradication frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = stock.MenuVision()
        close.callback(ocr.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        result = capture(driver, ocr, folder, case["input"])
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if fingerprint() != initial:
        raise ProtocolError("original Classic Conquer eradication recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
