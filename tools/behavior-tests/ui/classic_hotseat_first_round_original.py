#!/usr/bin/env python3
"""Measure original classic Hotseat setup and the first local round from paint."""

import argparse
import hashlib
from itertools import groupby
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_custom_rules_locations_original as rules
from ui import classic_faction_identity_locations_original as faction
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import classic_menu_locations_original as classic
from ui import map_hud_locations_original as hud
from ui import multiplayer_locations_original as multiplayer_geometry
from ui import multiplayer_setup_original as multiplayer
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-hotseat-first-round.json"
MAIN_CASES = DIRECTORY / "cases/classic-menu-locations.json"
MAIN_REFERENCE = DIRECTORY / "observations/smac-gog-classic-menu-locations.json"
BLUE = rules.BLUE_TEXT
BLACK = rules.BLACK
LEADERS = {"gaia": "LADY DEIRDRE OF THE GAIANS", "hive": "CHAIRMAN YANG OF THE HIVE"}
SCOUT_FLAGS = {"gaia": {(0, 235, 0)}, "hive": {(0, 0, 255)}}


def fingerprint():
    digest = hashlib.sha256(hq.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, MAIN_CASES, MAIN_REFERENCE,
                 Path(multiplayer.__file__), Path(multiplayer_geometry.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def ink(image, ocr, region, expected, color=BLUE, compact=False):
    return landing.caption(image, ocr, pixels, region, expected, color, compact=compact)


def menu_palette(image, ocr, centers, first, focus, heading=None):
    frame = classic.read_menu(ocr, image, centers)
    buttons = frame["buttons"]
    if buttons[0]["label"] != first or not buttons[focus]["selected"]:
        raise vision.VisionError("Classic Hotseat menu contents or focus differ")
    if heading:
        name, top = heading
        frame["caption"] = ink(image, ocr, (697, top + 3, 964, top + 26), name)
        frame["caption_plate"] = hq.bounds(image, (680, top - 4, 977, top + 28), {(35, 59, 34)})
    return frame


def transport(image, ocr, selected):
    modal = multiplayer.read_modal(ocr, image, multiplayer.MODALS[0])
    if modal is None:
        raise vision.VisionError("Classic Multiplayer Setup is absent")
    state, _ = modal
    if state["selected"] != [selected]:
        raise vision.VisionError("Classic Multiplayer transport focus differs")
    elements = multiplayer_geometry.modal_locations(image, state)
    for entry in elements:
        if entry["role"] in {"option", "button"}:
            left, top, right, bottom = entry["bounds"]
            entry["glyph_bounds"] = hq.bounds(image, (left + 4, top + 2, right - 4, bottom - 1), {BLACK})
    return {"state": state, "elements": elements}


def leader_name(image, ocr, leader):
    if leader == "DEIRDRE":
        return faction.read_name(ocr, image)
    highlighted = rules.measure(image, (420, 682, 580, 719), {(100, 81, 63)})
    left, top, right, bottom = highlighted
    text = ink(image, ocr, (left + 2, top + 1, right - 2, bottom - 2), leader, BLACK)
    prompt = ink(image, ocr, (349, 685, 444, 707), "NAME (MALE):", (120, 164, 212))
    return {
        "identity_frame": spatial.measure_modal_outline(image, (329, 642, 1024, 765)),
        "title": faction.title(ocr, image, (550, 659, 812, 677), "ENTER YOUR NAME"),
        "profile": faction.profile(image),
        "field_outline": rules.measure(image, (344, 677, 1013, 717), {(49, 78, 44)}),
        "prompt_glyph_bounds": prompt["bounds"], "name_glyph_bounds": text["bounds"],
        "name_selection_bounds": highlighted, "selected_name": text["label"],
        "buttons": faction.footers(ocr, image, (348, 569, 791), 215, ("CHANGE GENDER", "OK", "CANCEL")),
    }


def modal_button(image, ocr, label, region):
    bounds = hq.bounds(image, region, rules.FILL[False])
    left, top, right, bottom = bounds
    return {"label": label, "bounds": bounds,
            "glyph_bounds": ink(image, ocr, (left + 8, top + 3, right - 8, bottom - 3), label, BLACK)["bounds"]}


def seats(image, ocr, count, focus):
    shift = 0 if count == 1 else 10
    players = [ink(image, ocr, (196, 341 - shift, 825, 365 - shift), LEADERS["gaia"])]
    if count == 2:
        players.append(ink(image, ocr, (196, 352, 825, 375), LEADERS["hive"]))
    options = []
    for name, y in (("NO", 413 + shift), ("YES", 435 + shift)):
        selected = image.getpixel((810, y + 6)) in rules.FILL[True]
        if selected != (name == focus):
            raise vision.VisionError("Classic Hotseat add-player control focus differs")
        glyph = hq.text(image, ocr, (199, y + 2, 229, y + 17), {BLACK}, name,
                        alternate="YOS" if name == "YES" else None, scales=(4, 5, 6))
        options.append({"label": name, "selected": selected,
                        "bounds": hq.bounds(image, (196, y, 826, y + 20), rules.FILL[selected]),
                        "glyph_bounds": glyph["bounds"]})
    button_regions = ((196, 464 + shift, 509, 486 + shift), (513, 464 + shift, 825, 486 + shift))
    return {
        "frame": spatial.measure_modal_outline(image, (182, 254, 843, 514)),
        "title": ink(image, ocr, (409, 271 - shift, 627, 295 - shift), "HOTSEAT/EMAIL GAME"),
        "heading": ink(image, ocr, (195, 302 - shift, 826, 325 - shift),
                       "HUMAN-CONTROLLED FACTIONS CURRENTLY IN GAME:"),
        "participants": players,
        "prompt": ink(image, ocr, (195, 380 + shift, 825, 407 + shift),
                      "DO YOU WISH TO ADD ANOTHER HUMAN PLAYER TO THIS GAME?"),
        "options": options,
        "buttons": [modal_button(image, ocr, label, region)
                    for label, region in zip(("OK", "CANCEL"), button_regions, strict=True)],
    }


def duplicate_faction(image, ocr):
    return {
        "frame": spatial.measure_modal_outline(image, (181, 326, 843, 441)),
        "title": ink(image, ocr, (398, 337, 627, 358), "HOTSEAT/EMAIL GAME"),
        "message": ink(image, ocr, (194, 368, 815, 389), "SORRY, THAT FACTION HAS ALREADY BEEN TAKEN."),
        "buttons": [modal_button(image, ocr, "OK", (195, 399, 827, 422))],
    }


def map_chrome(image, ocr, covered):
    panes = {
        name: hud.frame(image, region, color)
        for name, region, color in (
            ("unit", (4, 568, 138, 763), hud.GREEN_OUTLINE),
            ("tile", (138, 568, 242, 701), hud.GREEN_OUTLINE),
            ("occupants", (138, 701, 765, 762), hud.GREEN_OUTLINE),
            ("campaign", (784, 724, 902, 760), hud.DARK_OUTLINE),
        )
    }
    panes["central"] = hq.bounds(image, (264, 578, 760, 680), {hud.GREEN_OUTLINE})
    if covered:
        panes["covered-info"] = hud.frame(image, (267, 582, 726, 678), hud.DARK_OUTLINE)
        panes["overview"] = hud.frame(image, (780, 597, 1018, 722), hud.GREEN_OUTLINE)
    controls = {}
    for label, box, anchor, glyph in (
        ("menu", (0, 521, 130, 555), (20, 539), (20, 529, 108, 549)),
        ("commlink", (892, 521, 1024, 557), (920, 539), (913, 529, 1009, 549)),
    ):
        text = ink(image, ocr, glyph, label.upper(), hud.ORANGE_TEXT)
        controls[label] = {"bounds": hud.button_face(image, box, anchor, hud.HUD_BUTTON), "label": text}
    controls["turn-complete"] = {
        "bounds": hq.bounds(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT}),
        "label": ink(image, ocr, (833, 574, 977, 591), "TURN COMPLETE", hud.ORANGE_TEXT),
    }
    for key, label, region in (("messages", "M", (730, 583, 757, 609)), ("information", "I", (730, 651, 757, 676))):
        bounds = hq.bounds(image, region, spatial.CONTROL_FILL)
        left, top, right, bottom = bounds
        controls[key] = {"bounds": bounds, "label": {"label": label, "bounds": hq.bounds(
            image, (left + 2, top + 2, right - 2, bottom - 2), {BLACK},
        )}}
    controls["globe"] = {"bounds": hq.bounds(image, (900, 722, 961, 761), {(53, 61, 115)} if covered
                                              else {(92, 124, 188), (120, 164, 212)})}
    controls["map-display"] = {"bounds": hq.bounds(image, (957, 722, 1024, 765), {(53, 61, 115)})}
    return {"panes": panes, "controls": controls}


def empty_password_surface(image):
    # Odd rows distinguish solid input fill from the background. Column 404 is the caret.
    spans = []
    for y in range(435, 466, 2):
        for color, run in groupby(range(405, 848), key=lambda x: image.getpixel((x, y))):
            columns = list(run)
            if color == BLACK and len(columns) > 410:
                spans.append((columns[0], y, columns[-1] + 1))
    if len(spans) < 2 or len({(left, right) for left, _, right in spans}) != 1:
        raise vision.VisionError("Classic Hotseat empty password entry fill differs")
    left, top, right = spans[0]
    return [left, top, right, spans[-1][1] + 1]


def handoff(image, ocr, seat, year):
    black_fields = [(0, 0, 1024, 253), (0, 254, 146, 508), (877, 254, 1024, 508)]
    if any(image.crop(region).getbbox() is not None for region in black_fields):
        raise vision.VisionError("Classic Hotseat handoff does not cover the world viewport")
    if not {BLUE, (120, 164, 212)}.isdisjoint(image.crop((413, 441, 840, 459)).getdata()):
        raise vision.VisionError("Classic Hotseat password field unexpectedly has text")
    if not {hud.TEAL_TEXT, hud.GREEN_TEXT}.isdisjoint(image.crop((784, 726, 902, 754)).getdata()):
        raise vision.VisionError("Classic Hotseat handoff exposes campaign values")
    return {
        "frame": hq.bounds(image, (172, 253, 853, 470), hq.FRAME),
        "title": ink(image, ocr, (395, 259, 627, 279), "HOTSEAT/EMAIL MULTIPLAYER"),
        "heading": ink(image, ocr, (434, 307, 595, 330), "NEXT PLAYER TURN"),
        "leader": ink(image, ocr, (413, 349, 614, 370), LEADERS[seat]),
        "year": ink(image, ocr, (436, 388, 593, 412), f"MISSION YEAR {year}"),
        "password": {
            "entry_bounds": empty_password_surface(image),
            "prompt": ink(image, ocr, (180, 440, 402, 463), "SET PASSWORD OR PRESS ENTER:", (120, 164, 212)),
            "entered": False,
        },
        "buttons": [modal_button(image, ocr, "SAVE AND EXIT", (178, 473, 510, 496)),
                    modal_button(image, ocr, "OK", (513, 473, 843, 496))],
        "covered_regions": black_fields, "campaign_values_hidden": True,
        "hud": map_chrome(image, ocr, True),
    }


def active_map(image, ocr, seat, order):
    frame = map_chrome(image, ocr, False)
    energy, reserves = hq.map_reserves(image, ocr)
    frame["campaign"] = {
        "year": ink(image, ocr, (784, 726, 900, 741), "MISSION YEAR 2101", hud.TEAL_TEXT, compact=True),
        "energy": energy,
    }
    frame["scout"] = {
        "type": ink(image, ocr, (32, 637, 118, 655), "SCOUT PATROL", hud.GREEN_TEXT, compact=True),
        "weapon-armor-moves": ink(image, ocr, (32, 652, 118, 668), "(1-1-1)", hud.GREEN_TEXT, compact=True),
        "morale": ink(image, ocr, (10, 668, 131, 682), "VERY GREEN (+)" if seat == "gaia" else "GREEN",
                      hud.GREEN_TEXT, compact=True),
        "support": ink(image, ocr, (12, 682, 90, 696), "INDEPENDENT", hud.GREEN_TEXT, compact=True),
        "moves": ink(image, ocr, (12, 696, 78, 709), "MOVES:1", hud.GREEN_TEXT, compact=True),
        "order": ink(image, ocr, (10, 708, 131, 724), order, hud.GREEN_TEXT, compact=True),
        "faction_flag": hq.bounds(image, (16, 579, 41, 609), SCOUT_FLAGS[seat]),
        "portrait": spatial.measure_bounds(image, (51, 578, 91, 620), lambda pixel: max(pixel) > 85),
    }
    banner_region = (364, 521, 653, 544)
    if order == "HOLD":
        frame["ready_to_end"] = ink(image, ocr, banner_region, "ALL UNITS HAVE MOVED. PRESS ENTER FOR NEXT TURN.",
                                    (232, 212, 140))
    elif (232, 212, 140) in set(image.crop(banner_region).getdata()):
        raise vision.VisionError("Classic Hotseat unexpectedly displays the end-turn prompt")
    details = {
        "reserves": reserves,
        "tile_panel_sha256": hashlib.sha256(image.crop((143, 572, 239, 696)).tobytes()).hexdigest(),
        "minimap_viewport": hq.bounds(image, (780, 597, 1018, 721), {(255, 255, 255)}),
        "info_pane": hq.bounds(image, (267, 582, 726, 678), {hud.DARK_OUTLINE}),
    }
    return frame, details


def read_view(image, ocr, step):
    kind = step["view"]
    if kind == "main":
        return {"paint": menu_palette(image, ocr, classic.MAIN_CENTERS, "START GAME", 0)}
    if kind == "transport":
        return {"paint": transport(image, ocr, step["selected"])}
    if kind == "hotseat-menu":
        return {"paint": menu_palette(image, ocr, classic.MAIN_CENTERS[-3:], "NEW MULTIPLAYER GAME", 0,
                                       ("HOTSEAT/EMAIL GAME", 479))}
    if kind == "map-type":
        return {"paint": menu_palette(image, ocr, classic.MAIN_CENTERS[2:], "MAKE RANDOM MAP", 0)}
    if kind == "planet-size":
        return {"paint": menu_palette(image, ocr, classic.MAIN_CENTERS[1:], "TINY PLANET", 2,
                                       ("SELECT SIZE OF PLANET", 254))}
    if kind == "difficulty":
        return {"paint": menu_palette(image, ocr, classic.MAIN_CENTERS[1:], "CITIZEN", 0,
                                       ("PICK A DIFFICULTY LEVEL", 254))}
    if kind == "game-rules":
        rules_menu = rules.read_rules_menu(ocr, image, 0)
        rules_menu["caption"] = ink(image, ocr, (695, 482, 967, 504), "GAME RULES")
        rules_menu["caption_plate"] = hq.bounds(image, (680, 473, 977, 507), {(35, 59, 34)})
        return {"paint": rules_menu}
    if kind == "roster":
        return {"paint": faction.read_roster(ocr, image, step["focus"])}
    if kind == "name":
        return {"paint": leader_name(image, ocr, step["leader"])}
    if kind == "seats":
        return {"paint": seats(image, ocr, step["count"], step["focus"])}
    if kind == "duplicate":
        return {"paint": duplicate_faction(image, ocr)}
    if kind == "handoff":
        return {"paint": handoff(image, ocr, step["seat"], step["year"])}
    if kind == "guide":
        guide = landing.read_tour(image, ocr, pixels)
        guide["panel_frame"] = hq.bounds(image, (5, 555, 484, 760), hq.FRAME)
        connector = hq.bounds(image, (220, 150, 697, 552), {(116, 192, 160)})
        return {"paint": guide, "private": {"connector": connector}}
    result, details = active_map(image, ocr, step["seat"], step["order"])
    return {"paint": result, "private": details}


def capture(driver, ocr, directory, config, expected_main):
    driver.start()
    trace = []
    details = {}
    for step in config["steps"]:
        if "click" in step:
            driver.click(*step["click"])
        if step.get("key") == "Hold":
            subprocess.run(["xdotool", "keydown", "--clearmodifiers", "h", "sleep", ".18", "keyup", "h"],
                           env=driver.env, check=True, timeout=10)
        elif "key" in step:
            driver.key(step["key"])
        point = landing.settled(driver, ocr, directory / f"{step['id']}.png", lambda image: read_view(image, ocr, step))
        if step["id"] == "main" and point["paint"] != expected_main:
            raise ProtocolError("Classic Hotseat did not begin from the accepted main menu")
        if "private" in point:
            details[step["id"]] = point.pop("private")
        trace.append({"id": step["id"], "view": step["view"], **point})
        (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (directory / "private-world-readbacks.json").write_text(json.dumps(details, indent=2) + "\n")
    for seat in ("gaian", "hive"):
        ready, held = (details[f"{seat}-{state}"] for state in ("active", "held"))
        if any(ready[key] != held[key] for key in ("reserves", "tile_panel_sha256")):
            raise ProtocolError("Classic Hotseat Hold changed that player's treasury or visible tile panel")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "trace": trace,
            "preserved_during_hold": {"gaian": {"reserves": True, "tile_panel": True},
                                      "hive": {"reserves": True, "tile_panel": True}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Hotseat first round")
    case, = request["cases"]
    menu_case, = validate_observations(read_json(MAIN_REFERENCE), read_json(MAIN_CASES)).values()
    first, *_ = menu_case["trace"]
    if first["id"] != "main":
        raise ProtocolError("Classic Hotseat main-menu reference has no opening")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="classic-hotseat-", dir=args.artifacts))
    print(f"Private classic Hotseat frames: {directory}", file=sys.stderr, flush=True)
    ocr = vision.MenuVision()
    try:
        driver = classic.ClassicDriver(args.assets, args.wine, directory)
        try:
            result = capture(driver, ocr, directory, case["input"], first["locations"])
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
    if initial != fingerprint():
        raise ProtocolError("Classic Hotseat recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
