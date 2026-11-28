#!/usr/bin/env python3
"""Trace painted classic Planetfall, first-base and map HUD controls."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import classic_custom_rules_locations_original as rules
from ui import classic_faction_identity_locations_original as faction
from ui import classic_menu_locations_original as classic
from ui import drivers, spatial, vision


CASES = Path(__file__).with_name("cases") / "classic-landing-locations.json"
CLOSE_TOUR = (365, 735)


def caption(image, ocr, helper, region, label, color, compact=False):
    observed = helper.text(image, region, color, ocr, compact=compact).replace("’", "'")
    expected = label.replace(" ", "") if compact else label
    if observed != expected:
        raise vision.VisionError(f"waiting for original {label} paint")
    return {"label": label, "bounds": rules.measure(image, region, {color})}


def button(image, ocr, helper, face, glyph, label):
    measured = caption(image, ocr, helper, glyph, label, rules.BLACK)
    return {"label": label, "glyph_bounds": measured["bounds"],
            "plate_bounds": rules.measure(image, face, rules.FILL[False])}


def read_planetfall(image, ocr, helper):
    return {
        "frame": spatial.measure_modal_outline(image, (390, 540, 1024, 767)),
        "heading": caption(image, ocr, helper, (530, 569, 866, 586), "PLANETFALL!", rules.BLUE_TEXT),
        "message_glyph_bounds": rules.measure(image, (404, 589, 1013, 724), {rules.BLUE_TEXT}),
        "buttons": [button(image, ocr, helper, (402, 724, 1015, 750), (640, 731, 765, 745), "OK")],
    }


def read_base_name(image, ocr, helper):
    return {
        "frame": helper.outer_frame(image, (249, 252, 775, 555)),
        "heading": caption(image, ocr, helper, (264, 257, 762, 283),
                           "ENTER A NAME FOR YOUR FIRST BASE.", rules.BLUE_TEXT),
        "prompt": caption(image, ocr, helper, (273, 289, 321, 316), "NAME:", (120, 164, 212)),
        "initial_name": caption(image, ocr, helper, (323, 294, 423, 314), "GAIA'S LANDING", rules.BLACK, compact=True),
        "name_selection_bounds": rules.measure(image, (310, 286, 600, 330), {(100, 81, 63)}),
        "buttons": [button(image, ocr, helper, (265, 334, 758, 357), (475, 336, 551, 352), "OK")],
    }


def read_tour(image, ocr, helper):
    tour = button(image, ocr, helper, (12, 722, 247, 750), (100, 729, 170, 745), "TOUR")
    close = button(image, ocr, helper, (250, 722, 487, 750), (323, 729, 403, 745), "CLOSE")
    tour["glyph_bounds"] = rules.measure(image, (100, 732, 170, 743), {rules.BLACK})
    close["glyph_bounds"] = rules.measure(image, (323, 732, 403, 743), {rules.BLACK})
    left, top, right, bottom = close["plate_bounds"]
    x, y = CLOSE_TOUR
    if not left <= x < right or not top <= y < bottom:
        raise vision.VisionError("original Tour close target is outside measured paint")
    return {"message_glyph_bounds": rules.measure(image, (5, 569, 478, 722), {rules.BLUE_TEXT}),
            "buttons": [tour, close]}


def read_map(image, ocr, helper, hud):
    panes = {label: hud.frame(image, box, color) for label, box, color in (
        ("unit", (4, 568, 138, 763), hud.GREEN_OUTLINE),
        ("tile", (138, 568, 242, 701), hud.GREEN_OUTLINE),
        ("occupants", (138, 701, 765, 762), hud.GREEN_OUTLINE),
        ("central", (264, 578, 760, 680), hud.GREEN_OUTLINE),
        ("left-info", (267, 582, 496, 678), hud.DARK_OUTLINE),
        ("right-info", (496, 582, 726, 678), hud.DARK_OUTLINE),
        ("campaign", (784, 724, 902, 760), hud.DARK_OUTLINE),
    )}
    buttons = {}
    for label, box, anchor, glyph in (
        ("MENU", (0, 521, 130, 555), (20, 539), (20, 529, 108, 549)),
        ("COMMLINK", (892, 521, 1024, 557), (920, 539), (913, 529, 1009, 549)),
    ):
        ink = caption(image, ocr, helper, glyph, label, hud.ORANGE_TEXT)
        buttons[label] = {"plate_bounds": hud.button_face(image, box, anchor, hud.HUD_BUTTON),
                          "glyph_bounds": ink["bounds"]}
    turn = caption(image, ocr, helper, (833, 574, 977, 591), "TURN COMPLETE", hud.ORANGE_TEXT)
    buttons["TURN COMPLETE"] = {"glyph_bounds": turn["bounds"],
                                "plate_bounds": rules.measure(image, (780, 569, 1019, 598), {hud.ORANGE_TEXT})}
    labels = [caption(image, ocr, helper, box, label, color, compact=True) for label, box, color in (
        ("MISSION YEAR 2101", (784, 726, 900, 741), hud.TEAL_TEXT),
        ("SCOUT PATROL", (32, 637, 118, 655), hud.GREEN_TEXT),
        ("(1-1-1)", (32, 652, 118, 668), hud.GREEN_TEXT),
        ("VERY GREEN (+)", (10, 668, 131, 682), hud.GREEN_TEXT),
        ("INDEPENDENT", (12, 682, 90, 696), hud.GREEN_TEXT),
        ("MOVES:1", (12, 696, 78, 709), hud.GREEN_TEXT),
        ("NO ORDERS", (10, 708, 131, 724), hud.GREEN_TEXT),
    )]
    return {"panes": panes, "buttons": buttons, "labels": labels}


def settled(driver, ocr, path, read):
    previous = None
    deadline = time.monotonic() + 55
    last_error = "no screenshot"
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            with ocr.Image.open(path) as screenshot:
                image = screenshot.convert("RGB")
                if image.size != (1024, 768):
                    raise vision.VisionError("classic landing screenshot used the wrong viewport")
                data = read(image)
            if data == previous:
                return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), **data}
            previous = data
            last_error = "classic landing geometry has not settled"
        except vision.VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(0.2)
    raise vision.VisionError(f"classic landing observation {path.name} timed out: {last_error}")


def capture(driver, ocr, artifacts, helper, hud):
    driver.start()
    route = []
    for identity, key, centers, first, focus in rules.SETUP:
        if key:
            driver.key(key)
        data = classic.settled(driver, ocr, artifacts / f"{identity}.png", centers, first, focus)
        route.append({"id": identity, "locations": data})
    identity, key, view, focus = rules.RULES[0]
    driver.key(key)
    data = rules.settled(driver, ocr, artifacts / f"{identity}.png", view, focus)
    route.append({"id": identity, "locations": data})
    for identity, focus in (("faction-gaian", 0), ("identity-name-open", None)):
        driver.key("Enter")
        data = faction.settled(driver, ocr, artifacts / f"{identity}.png", focus)
        route.append({"id": identity, "locations": data})
    trace = []
    for identity, action, read in (
        ("planetfall", "Enter", lambda image: read_planetfall(image, ocr, helper)),
        ("first-base-name", "Enter", lambda image: read_base_name(image, ocr, helper)),
        ("guided-tour-offer", "Enter", lambda image: read_tour(image, ocr, helper)),
        ("map-after-close", CLOSE_TOUR, lambda image: read_map(image, ocr, helper, hud)),
    ):
        if isinstance(action, str):
            driver.key(action)
        else:
            driver.click(*action)
        data = settled(driver, ocr, artifacts / f"{identity}.png", read)
        trace.append({"id": identity, "action": action, "locations": data})
    return {"route": route, "trace": trace}


def main():
    from ui import map_hud_locations_original as hud
    from ui import save_load_locations_original as helper

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared classic first-base landing case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    artifacts = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private classic landing captures: {artifacts}", file=sys.stderr, flush=True)
    modules = (rules, faction, classic, drivers, hud, helper, spatial, vision)
    sources = (Path(__file__), *(Path(module.__file__) for module in modules))
    fingerprint = hashlib.sha256(b"".join(source.read_bytes() for source in sources)).hexdigest()
    ocr = vision.MenuVision()
    try:
        driver = classic.ClassicDriver(args.assets, args.wine, artifacts)
        try:
            output = capture(driver, ocr, artifacts, helper, hud)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    finally:
        ocr.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
