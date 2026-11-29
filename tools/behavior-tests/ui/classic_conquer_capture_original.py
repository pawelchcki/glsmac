#!/usr/bin/env python3
"""Observe a defended land-base capture in the original Classic Conquer scenario."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_home_transfer_original as transfer
from ui import classic_hotseat_dogpile_seeded_original as rng
from ui import classic_hotseat_dogpile_world_original as native
from ui import classic_queued_facility_original as facility
from ui import classic_scenario_create_unit_original as create
from ui import classic_stock_scenario_original as stock
from ui import spatial
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-conquer-capture.json"
editor, hq, hud, queue = stock.editor, transfer.hq, stock.hud, transfer.queue
YEAR = 2169
TARGET = "Gaia's High Garden"
ROVER = "UNITY ROVER"
STAGE, DESTINATION = [28, 14], [28, 12]
OWNED_LABEL = (137, 166, 166)
FOREIGN_LABEL = (16, 228, 0)


def fingerprint():
    digest = hashlib.sha256(transfer.fingerprint().encode("ascii"))
    sources = (Path(__file__), CASES, rng.HELPER, Path(rng.__file__), Path(native.__file__),
               Path(stock.__file__), Path(stock.classic.__file__), Path(create.__file__))
    for source in sources:
        digest.update(source.read_bytes())
    return digest.hexdigest()


def scalar(raw, offset, fmt="<i"):
    return struct.unpack_from(fmt, raw, offset)[0]


def world(memory):
    width, height = (memory.word(field) for field in (native.MAP_WIDTH, native.MAP_HEIGHT))
    counts = (memory.word(native.BASE_COUNT), memory.word(native.UNIT_COUNT))
    pointer = memory.word(native.MAP_POINTER)
    if (width, height) != (48, 48) or counts[0] != 6 or counts[1] not in (9, 10) or not pointer:
        raise ProtocolError("original Conquer map dimensions or actor counts differ")

    designs = {}

    def design(prototype, allow_empty=False):
        if not 0 <= prototype < 512:
            raise ProtocolError("original Conquer design slot is outside the pinned table bound")
        if prototype not in designs:
            raw = memory.image(native.PROTOTYPE_TABLE + native.PROTOTYPE_STRIDE * prototype, 32)
            designs[prototype] = native.name(raw) if raw[0] else None
        if designs[prototype] is None and not allow_empty:
            raise ProtocolError("original Conquer active unit has no design label")
        return designs[prototype]

    def position(raw):
        x, y = struct.unpack_from("<hh", raw)
        return {"xy": [x, y], "tile_offset_bytes": native.tile_offset(x, y, width, height)}

    bases = []
    for slot in range(counts[0]):
        raw = memory.image(native.BASE_TABLE + native.BASE_STRIDE * slot, native.BASE_STRIDE)
        owner, population = raw[4], raw[6]
        waiting, project = scalar(raw, 76), scalar(raw, 80)
        minerals = scalar(raw, 64)
        if not (1 <= owner <= 7 and 1 <= population <= 127 and waiting == 0 and minerals >= 0):
            raise ProtocolError("original Conquer base owner, population or production readback differs")
        bases.append({"slot": slot, **position(raw), "name": native.name(raw[19:43]),
                      "owner": owner, "population": population,
                      "production": {"design": project, "name": design(project, allow_empty=True), "minerals": minerals,
                                     "waiting_count": waiting}})

    units = []
    for slot in range(counts[1]):
        raw = memory.image(native.UNIT_TABLE + native.UNIT_STRIDE * slot, native.UNIT_STRIDE)
        owner, prototype, home = raw[14], scalar(raw, 10, "<h"), scalar(raw, 46, "<h")
        if not (0 <= owner <= 7 and -1 <= home < counts[0]):
            raise ProtocolError("original Conquer unit owner or home slot differs")
        units.append({"slot": slot, **position(raw), "owner": owner, "design": prototype, "name": design(prototype),
                      "home_slot": home, "raw_damage": raw[16], "raw_order": raw[17], "raw_moves_spent": raw[40]})
    for city in bases:
        city["supported_unit_slots"] = [unit["slot"] for unit in units if unit["home_slot"] == city["slot"]]

    players = [{"slot": slot, **{kind: [actor["slot"] for actor in actors if actor["owner"] == slot]
                                 for kind, actors in (("bases", bases), ("units", units))}}
               for slot in range(1, 8)]
    tiles = []
    for xy in (STAGE, DESTINATION):
        offset = native.tile_offset(*xy, width, height)
        flags = scalar(memory.read(pointer + offset + 8, 4), 0, "<I")
        tiles.append({"xy": xy, "tile_offset_bytes": offset, "has_base": bool(flags & native.BASE_PRESENT),
                      "has_unit": bool(flags & native.UNIT_PRESENT)})
    if (*counts, pointer) != (memory.word(native.BASE_COUNT), memory.word(native.UNIT_COUNT), memory.word(native.MAP_POINTER)):
        raise ProtocolError("original Conquer world moved during native capture")
    return {"dimensions": [width, height], "valid_staggered_tiles": width // 2 * height,
            "bases": bases, "units": units, "players": players,
            "native_unit_slots": [unit["slot"] for unit in units if unit["owner"] == 0], "focus_tiles": tiles}


def read_world(driver):
    with ExitStack() as close:
        memory = native.ClassicMemory(driver)
        close.callback(memory.close)
        return world(memory)


def seed(driver, folder, value):
    windows_python = Path(os.environ["SMAC_UI_WINDOWS_PYTHON_ROOT"]).resolve() / "pythonw.exe"
    receipt = folder / "rng-fixture-input.json"
    before = read_world(driver)
    subprocess.run([str(driver.wine), str(windows_python), rng.win_path(rng.HELPER), rng.win_path(receipt), str(value)],
                   env=driver.env, stdout=driver.log, stderr=driver.log, check=True, timeout=20)
    recorded = read_json(receipt)
    if recorded.get("seed") != value or recorded.get("readback") != {"crt": value, "game": value}:
        raise ProtocolError("original Conquer RNG input failed readback")
    if before != read_world(driver):
        raise ProtocolError("original Conquer world changed before ordinary combat input")
    return recorded["readback"]


def press(driver, actions):
    for action in actions:
        if isinstance(action, dict):
            stock.click(driver, (0, 0, 1024, 768), action["double"], double=True)
        else:
            queue.execute(driver, [action])
        time.sleep(0.25)


def label(image, ocr, area, expected, alternate=None, ink=None):
    return hq.text(image, ocr, area, {editor.BLUE} if ink is None else ink, expected, alternate)


def body_lines(image, area):
    return [hq.bounds(image, region, {editor.BLUE}) for region in stock.rows_of_text(image, area)]


def viewport(image, ocr):
    energy, reserves = hq.map_reserves(image, ocr)
    return {"year": facility.campaign(image, ocr, YEAR), "energy": {**reserves, "label": energy}}


def design_dialog(image, ocr, focus):
    # The Conquer scenario uses the same Classic chooser, with a plain Sea Formers label.
    rows = create.choice_rows(image, ocr, (*create.DESIGNS[:4], "SEA FORMERS", *create.DESIGNS[5:12]),
                              169, 832, 269, 19, 16, focus)
    return {"frame": hq.bounds(image, (159, 230, 865, 540), {editor.OUTLINE}),
            "title": label(image, ocr, (367, 238, 670, 258), "SELECT TYPE OF UNIT TO CREATE"),
            "rows": rows,
            "scrollbar": {key: hq.bounds(image, box, create.SCROLL) for key, box in
                          (("up", (831, 272, 851, 289)), ("thumb", (831, 290, 851, 476)),
                           ("down", (831, 477, 851, 493)))},
            "controls": {name.lower(): editor.button(image, ocr, (170 + i * 137, 508, 305 + i * 137, 532),
                                                      (192 + i * 137, 513, 281 + i * 137, 530), name)
                         for i, name in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL"))}}


def popup(image, ocr, view, closing=False):
    if view == "briefing":
        area, title, body, ok = ((261, 283, 763, 486), (435, 288, 590, 312), (267, 323, 756, 439),
                                 (267, 447, 756, 475))
        caption = "GAIAN CONQUEST!"
    elif view == "contact":
        area, title, body, ok = ((163, 213, 862, 550), (398, 216, 619, 240), (310, 244, 847, 274),
                                 (179, 483, 843, 512))
        caption = "COMMUNICATIONS OFFICER"
    else:
        area, title, body = (166, 255, 860, 550), (421, 258, 604, 282), (314, 287, 844, 356)
        ok = (179, 418, 844, 447) if view == "capture" else (179, 454, 844, 484)
        caption = "SECURITY CHIEF" if view == "capture" else "GAIANS - OBSTINATE"
    left, top, right, bottom = ok
    if view == "contact":
        prompt = stock.paint.text(image, body, editor.BLUE, ocr)
        if not re.search(r"LADY DEIRDRE OF THE GAIANS ON CHANNEL \d+", prompt):
            raise VisionError("original Conquer incoming speaker or channel prompt differs")
        # The original channel number varies and shifts the later glyph positions.
        body = (316, 244, 552, 274)
    output = {"frame": hq.bounds(image, area, {editor.OUTLINE}),
              "title": label(image, ocr, title, caption),
              "text_lines": body_lines(image, body),
              "ok": editor.button(image, ocr, ok, (492, top + 4, 530, bottom - 3), "OK")}
    if not output["text_lines"]:
        raise VisionError(f"original Conquer {view} body has no painted lines")
    if view == "contact":
        options = ("YES, SWITCH TO MAIN VIEWSCREEN.", "NO, CLOSE THE CHANNEL.", "DISPLAY FACTION LEADER PROFILE.")
        output["options"] = create.choice_rows(image, ocr, options, 182, 839, 413, 22, 18, options[int(closing)])
    if view in ("contact", "hostile", "capture"):
        x, y0, y1 = (176, 244, 403) if view == "contact" else (175, 286, 408 if view == "capture" else 445)
        output["portrait_frame"] = hq.bounds(image, (x, y0, 381 if view == "capture" else 314, y1),
                                             {editor.OUTLINE})
    if view == "capture":
        text = " ".join(stock.paint.text(image, tuple(line), editor.BLUE, ocr) for line in output["text_lines"])
        match = re.search(r"SPARTANS SEIZE GAIA.S HIGH GARDEN!\s*(\d+) ENERGY CREDITS DIVERTED", text)
        if not match:
            raise VisionError(f"original conquest transfer message is unreadable: {text!r}")
        output["captured_city"] = TARGET
        output["diverted_credits"] = int(match[1])
    return output


def guide(image, ocr, damage):
    text = (20, 468, 638, 714) if damage else (20, 651, 635, 713)
    lines = body_lines(image, text)
    topic = (r"DAMAGED IN COMBAT" if damage else r"ANOTHER PLAYER")
    if not lines or not re.search(topic, stock.paint.text(image, tuple(lines[0]), editor.BLUE, ocr)):
        raise VisionError("original Conquer did not show the expected tutorial")
    return {"topic": "damage" if damage else "foreign-unit", "text_lines": lines,
            "frame": hq.bounds(image, (8, 451 if damage else 631, 645, 762), {editor.OUTLINE}),
            "close": editor.button(image, ocr, (21, 722, 628, 749), (287, 725, 365, 744), "CLOSE")}


def rover_hud(image, ocr, step):
    view = step["view"]
    tile = transfer.tile_readback(image, ocr)
    if tile["coordinates"] != (DESTINATION if view in ("captured", "closed") else STAGE):
        raise VisionError("original Conquer Rover is at an unexpected selected tile")
    moves = {"editor-off": "3", "ready": "3", "damage-map": "2", "captured": "1", "closed": "1"}[view]
    fields = (("name", ROVER, (23, 637, 121, 654)), ("morale", "ELITE (+)", (10, 667, 119, 683)),
              ("home", "INDEPENDENT", (10, 680, 123, 696)), ("moves", f"MOVES: {moves}", (10, 695, 123, 710)),
              ("order", "NO ORDERS", (10, 724, 127, 740) if view == "damage-map" else (10, 708, 127, 725)))
    frame = hq.bounds(image, (4, 569, 138, 763), {hud.GREEN_OUTLINE})
    paint = {key: label(image, ocr, box, word, ink={hud.GREEN_TEXT}) for key, word, box in fields}
    paint.update({"frame": frame, "tile": tile})
    if view == "damage-map":
        paint["damage"] = label(image, ocr, (11, 708, 110, 725), "DAMAGED: 30%", ink={hud.GREEN_TEXT, (251, 235, 0), (255, 255, 0)})
    return paint


def anchor(image, ocr, owned):
    ink = {OWNED_LABEL if owned else FOREIGN_LABEL}
    paint = {"name": label(image, ocr, (471, 277, 594, 292), TARGET.upper(), ink=ink),
            "project": label(image, ocr, (451, 291, 608, 307),
                              "(OBJECTIVE: SCOUT PATROL)" if owned else "OBJECTIVE", ink=ink)}
    if owned:
        paint["population"] = label(image, ocr, (480, 213, 497, 230), "2", ink={(226, 203, 176)})
    return paint


def city(image, ocr, tab):
    base = transfer.base
    reserves = base.home.city_guards(image, ocr)["city_reserves"]
    minerals, mineral_bounds = hq.lab.text_from_palette(image, ocr, (454, 352, 511, 367), {base.MINERALS}, (3, 4, 5))
    match = re.fullmatch(r"(\d{3})\s*-\s*(\d{3})", minerals)
    if not match:
        raise VisionError(f"original captured city mineral flow is unreadable: {minerals!r}")
    support_area = (787, 598, 1012, 755)
    support = any(pixel not in base.home.PANE_BACKGROUND for pixel in image.crop(support_area).getdata())
    if support:
        raise VisionError("original captured High Garden shows an unexpected support icon")
    if editor.NORMAL & set(image.crop((718, 295, 842, 318)).getdata()):
        raise VisionError("original captured city unexpectedly shows Scenario Editor controls")
    return {
        "name": label(image, ocr, (346, 585, 676, 621), TARGET.upper(), ink={OWNED_LABEL}),
        "year": label(image, ocr, (180, 453, 251, 471), "M.Y. 2169", "M.¥. 2169", ink=base.home.CITY_STATUS),
        "energy": reserves,
        "population": {"citizen_bounds": base.citizen_portraits(image, 2),
                       "badge": label(image, ocr, (458, 144, 483, 170), "2", ink={(226, 203, 176)}) if tab == "resource" else None},
        "project": label(image, ocr, (13, 638, 132, 657), "SCOUT PATROL", ink={(53, 61, 115)}),
        "stock": facility.minerals.stock_grid(image, 0),
        "mineral_flow": {"intake": int(match[1]), "consumption": int(match[2]), "bounds": mineral_bounds},
        "queue": queue.read_queue(image, ocr, [], None),
        "tabs": facility.prior.city_tabs(image, ocr, tab),
        "support": {"heading": label(image, ocr, (803, 574, 995, 596), "FORCES SUPPORTED", ink={base.home.BLUE}),
                    "bounds": hq.bounds(image, (782, 569, 1018, 764), {base.city.city.OUTLINE}), "units": []},
        "stationed": {"frame": hq.bounds(image, (242, 698, 766, 764), {base.city.city.OUTLINE}),
                      "flag": hq.bounds(image, (246, 705, 280, 743), hud.FLAG),
                      "stats_bounds": hq.bounds(image, (252, 743, 302, 759), facility.prior.STATS)},
        "controls": {"rename": editor.button(image, ocr, (276, 510, 522, 539), (352, 514, 447, 533), "RENAME"),
                     "ok": editor.button(image, ocr, (528, 510, 772, 539), (628, 514, 674, 533), "OK")},
        "panes": {name: hq.bounds(image, region, {editor.OUTLINE}) for name, region in
                  (("city_map", (314, 97, 710, 297)), ("citizens", (264, 622, 763, 686)),
                   ("facilities", (710, 97, 849, 323)), ("city_resources", (314, 325, 848, 415)))},
    }


def observe(image, ocr, step):
    view = step["view"]
    if view == "scenario":
        return stock.child_menu(image, ocr)
    if view in ("root", "stock", "file"):
        labels, focus = {"root": (("..", stock.STOCK_FOLDER), 0),
                         "stock": (("..", *stock.DIRECTORIES), 1),
                         "file": (("..", "CONQUER.SC"), 1)}[view]
        # The original filename caret blinks. The selected file row is continuously painted.
        return stock.picker(image, ocr, view, labels, focus, None)
    if view in ("briefing", "contact", "hostile", "capture"):
        result = popup(image, ocr, view, step.get("close", False))
        if view == "capture":
            result["campaign"] = viewport(image, ocr)
        return result
    if view == "warning":
        return editor.warning(image, ocr, False)
    if view == "design":
        return design_dialog(image, ocr, step["selected"])
    if view == "morale":
        return {"frame": hq.bounds(image, (340, 275, 683, 494), {editor.OUTLINE}),
                "rows": create.choice_rows(image, ocr, create.MORALE, 350, 670, 295, 22, 17, step["selected"]),
                "ok": editor.button(image, ocr, (350, 462, 671, 486), (492, 466, 527, 481), "OK")}
    if view in ("foreign-guide", "damage-guide"):
        return guide(image, ocr, view == "damage-guide")
    if view == "city":
        return city(image, ocr, step["tab"])
    if view == "initial":
        return {"campaign": viewport(image, ocr), "tile": transfer.tile_readback(image, ocr),
                "home": label(image, ocr, (10, 679, 130, 696), "BUNKER 118", ink={hud.GREEN_TEXT})}
    if view == "stage":
        tile = transfer.tile_readback(image, ocr)
        if tile["coordinates"] != STAGE:
            raise VisionError("original Conquer editor staging cursor is not on the declared tile")
        return {"campaign": viewport(image, ocr), "tile": tile,
                "elevation": label(image, ocr, (140, 620, 233, 638), "ELEV: 10M", ink={hud.GREEN_TEXT}),
                "editor": label(image, ocr, (543, 603, 715, 616), "EDITING: ELEVATIONS", ink={editor.EDITOR_GREEN})}
    if view in ("editor-off", "ready", "damage-map", "captured", "closed"):
        paint = {"campaign": viewport(image, ocr), "rover": rover_hud(image, ocr, step)}
        if view == "editor-off":
            paint["editor_deactivated"] = label(image, ocr, (387, 520, 637, 549), "SCENARIO EDITOR DEACTIVATED.",
                                                 ink={(232, 212, 140)})
        elif view != "closed":
            paint["base_marker"] = anchor(image, ocr, view == "captured")
        return paint
    raise ProtocolError(f"unknown original Conquer viewpoint {view!r}")


def validate_route(trace):
    points = {point["id"]: point for point in trace}
    stock_world = points["stock-world"]["world"]
    before = points["before-attack"]["world"]
    defeated = points["defender-defeated"]["world"]
    captured = points["ordinary-entry-captures-base"]["world"]
    initial, combat, final = (entry["bases"][1] for entry in (before, defeated, captured))
    if initial["name"] != TARGET or initial["xy"] != DESTINATION or initial["production"]["name"] != "Formers":
        raise ProtocolError("original Conquer target or initial project differs")
    if ((initial["owner"], combat["owner"], final["owner"]) != (1, 1, 5)
            or (initial["population"], combat["population"], final["population"]) != (2, 2, 2)):
        raise ProtocolError("original Conquer failed the separated defense and capture ownership transition")
    if not initial["supported_unit_slots"] or combat["supported_unit_slots"] or final["supported_unit_slots"]:
        raise ProtocolError("original Conquer target support differs")
    added = before["units"][-1]
    if ((added["name"], added["owner"], added["xy"], added["home_slot"], added["raw_damage"])
            != ("Unity Rover", 5, STAGE, -1, 0) or before["units"][:-1] != stock_world["units"]):
        raise ProtocolError("original Conquer staging changed actors besides the one new Rover")
    removed, = [entry for entry in before["units"]
                if entry["xy"] == DESTINATION and entry["name"] == "Scout Patrol" and entry["owner"] == 1]
    rover_combat, rover_capture = (entry["units"][-1] for entry in (defeated, captured))
    if (removed["home_slot"] != initial["slot"] or len(defeated["units"]) != len(before["units"]) - 1
            or (rover_combat["xy"], rover_capture["xy"]) != (STAGE, DESTINATION) or rover_combat["raw_damage"] == 0):
        raise ProtocolError("original Conquer battle or following land entry differs")

    def without_slots(actors):
        return [{key: value for key, value in actor.items() if key != "slot"} for actor in actors]

    standing = without_slots(actor for actor in before["units"][:-1] if actor != removed)
    if standing != without_slots(defeated["units"][:-1]) or standing != without_slots(captured["units"][:-1]):
        raise ProtocolError("original Conquer moved or altered an unrelated unit")
    if ((combat["production"]["name"], final["production"]["name"]) != ("Scout Patrol", "Scout Patrol")
            or any(city["production"]["minerals"] != 0 for city in (initial, combat, final))):
        raise ProtocolError("original High Garden production and mineral transition differ")
    if [[actor["owner"] for actor in entry["bases"]] for entry in (before, defeated, captured)] != \
            [[5, 1, 5, 5, 1, 7], [5, 1, 5, 5, 1, 7], [5, 5, 5, 5, 1, 7]]:
        raise ProtocolError("original Conquer changed the owner of an unrelated base")
    opened = points["captured-map"]["world"]
    virgin_soil = captured["bases"][4]
    revised = opened["bases"][4]
    if virgin_soil["name"] != "Virgin Soil" or virgin_soil["production"]["name"] != "Scout Patrol" or \
            revised["production"] != {**virgin_soil["production"], "design": 1, "name": "Formers"}:
        raise ProtocolError("original Virgin Soil project after the capture acknowledgment differs")
    later_bases = [revised if city["slot"] == 4 else city for city in captured["bases"]]
    if opened != {**captured, "bases": later_bases} or revised != {**virgin_soil, "production": revised["production"]}:
        raise ProtocolError("original Conquer acknowledgment changed another observed world field")
    for identity in ("captured-resource", "captured-support", "captured-city-closed"):
        if points[identity]["world"] != opened:
            raise ProtocolError(f"original Conquer world changed during city readback at {identity}")
    capture = points["ordinary-entry-captures-base"]["locations"]
    prior = points["before-attack"]["locations"]["campaign"]["energy"]["amount"]
    after = capture["campaign"]["energy"]["amount"]
    if prior != 91 or after != 178 or after - prior != capture["diverted_credits"]:
        raise ProtocolError("original Conquer notice and treasury movement did not agree")


def capture(driver, ocr, folder, spec):
    source = driver.executable.parent / "scenarios" / spec["asset"]
    if hashlib.sha256(source.read_bytes()).hexdigest() != spec["asset_sha256"]:
        raise ProtocolError("unsupported original shipped Conquer scenario fingerprint")
    driver.start()
    title = stock.classic.settled(driver, ocr, folder / "title.png", stock.classic.MAIN_CENTERS, "START GAME", 0)
    trace = [{"id": "title", "view": "main", "locations": title}]
    rng_readback = None
    for step in spec["steps"]:
        identity = step["id"]
        if step.get("seed_before"):
            rng_readback = seed(driver, folder, spec["seed"])
        press(driver, step["actions"])
        locations = stock.landing.settled(driver, ocr, folder / f"{identity}.png",
                                          lambda image: observe(image, ocr, step))
        point = {"id": identity, "view": step["view"], "locations": locations}
        if step.get("world"):
            point["world"] = read_world(driver)
        trace.append(point)
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    validate_route(trace)
    return {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "scenario_sha256": spec["asset_sha256"],
            "seed_readback": rng_readback, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Classic Conquer case")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-conquer-capture-", dir=args.artifacts))
    print(f"Private Classic Conquer capture frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = stock.MenuVision()
        close.callback(ocr.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, folder, case["input"])
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if fingerprint() != initial:
        raise ProtocolError("original Classic Conquer recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
