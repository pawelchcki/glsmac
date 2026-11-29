#!/usr/bin/env python3
"""Observe the original Voice of Planet and Ascent production sequence."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import audio_visual_locations_original as preferences
from ui import credits_motion_original as credits
from ui import datalinks_category_sweep_original as datalinks
from ui import energy_market_original as market
from ui import highest_score_original as scores
from ui import energy_market_victory_original as dialogs
from ui import spatial
from ui import workshop_naval_launch_original as production
from ui.vision import VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/transcendence-projects.json"
DOCUMENT = UI / "transcendence-projects.md"
ALGORITHM = "ui.transcendence_projects.v1"
VOICE, ASCENT = -101, -102
PROJECTS = {VOICE: "THE VOICE OF PLANET", ASCENT: "THE ASCENT TO TRANSCENDENCE"}
STAGED_PREFS = ("SECRET PROJECT MOVIES.", "INTERLUDES.")
PICKER = production.picker
HURRY_SELECTED = {(104, 140, 196), (120, 164, 212)}


def fingerprint():
    digest = sha256((original.fingerprint() + market.fingerprint() + production.fingerprint()
                     + datalinks.fingerprint() + preferences.fingerprint() + scores.fingerprint()).encode())
    for path in (Path(__file__), CASES, DOCUMENT, Path(dialogs.__file__), Path(credits.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(driver):
    game = driver.work / "game"
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.casefold() == ".mp":
            path.unlink()
    terrain = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.casefold() == "gaians.txt")
    initial = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if initial.count(marker) != 1:
        raise ProtocolError("Original Threshold fixture requires the stock Gaian technology line")
    adjusted = initial.replace(marker, b"TECH, Ecology, TECH, Thresh, SOCIAL,")
    gaia.write_bytes(adjusted)
    return {"map_sha256": sha256(terrain).hexdigest(), "gaian_stock_sha256": sha256(initial).hexdigest(),
            "gaian_fixture_sha256": sha256(adjusted).hexdigest()}


def city(image, ocr, project):
    return {
        "base_name": dialogs.caption(image, ocr, (386, 583, 645, 618), "GAIA'S LANDING", {(16, 228, 0)}),
        "current_project_glyph_bounds": dialogs.bounds(
            image, (15, 637, 129, 674), {(53, 61, 115)} if project == 1 else {(235, 235, 235)}),
        "facility_glyph_bounds": dialogs.bounds(image, (716, 122, 841, 155), {(59, 111, 128)}),
        "change": dialogs.button(image, ocr, (138, 713, 240, 736), "CHANGE"),
        "hurry": dialogs.button(image, ocr, (138, 735, 240, 759), "HURRY"),
        "ok": dialogs.button(image, ocr, (526, 512, 771, 537)),
    }


def picker(driver, image, ocr, world, active_project, selected):
    base, = (row for row in world["bases"] if row["owner"] == 1)
    memory = original.NativeMemory(driver)
    try:
        anchor = production.map_anchors
        address = memory.address(anchor.BASES_ADDRESS + base["runtime_id"] * anchor.BASE_RECORD_BYTES)
        native = production.native_picker(memory, address)
    finally:
        memory.close()
    options = native["items"]
    labels = [" ".join(row["label"].split()).upper() for row in options]
    target = PROJECTS[active_project]
    other = ASCENT if active_project == VOICE else VOICE
    if labels.count(target) != 1 or PROJECTS[other] in labels:
        raise ProtocolError(f"Original picker has unexpected Transcendence offers: {labels}")
    index = native["selected_index"]
    target_index = labels.index(target)
    if (index == target_index) != selected:
        raise VisionError("Original Transcendence picker focus has not settled")
    paint = PICKER.painted_picker(image, ocr, {"options": options, "selected_index": index})
    card = paint["cards"][target_index]
    x, y, right, _ = production.native_cell_region(card["index"])
    title_bottom = y + (34 if active_project == ASCENT else 23)
    card["option"]["label_bounds"] = dialogs.bounds(image, (x + 2, y + 4, right - 1, title_bottom),
                                                     PICKER.TITLE_COLORS)
    return {"native": native, "paint": paint, "target": card}


def hurry(image, ocr, project, price, funds, selected):
    full = funds >= price
    header_top = 297 if full else 308
    first_row = 376 if full else 387
    caption = dialogs.caption(image, ocr, (408, header_top, 617, header_top + 20), "OPERATIONS DIRECTOR")
    messages = [market.glyph(image, ocr, (210, top, 819, top + 19)) for top in (header_top + 28, header_top + 48)]
    text = " ".join(row["label"] for row in messages)
    quoted = re.search(r"ENERGY COST OF (\d+)\.\s*WE HAVE (\d+)", text)
    if quoted is None or tuple(map(int, quoted.groups())) != (price, funds) or PROJECTS[project] not in text:
        raise VisionError(f"Original production quote differs for {PROJECTS[project]}: {text}")
    labels = [("cancel", "NEVER MIND"), ("partial", "MAKE PARTIAL PAYMENT")]
    if full:
        labels.insert(1, ("full", f"SPEND {price} ENERGY CREDITS"))
    choices = []
    for index, (name, label) in enumerate(labels):
        top = first_row + 22 * index
        ink = dialogs.caption(image, ocr, (214, top + 2, 500, top + 19), label, {(0, 0, 0)})
        active = image.getpixel((799, top + 8)) in HURRY_SELECTED
        if active != (name == selected):
            raise VisionError("Original Transcendence payment selection has not settled")
        choices.append({**ink, "id": name, "selected": active,
                        "bounds": dialogs.bounds(image, (210, top, 812, top + 20), dialogs.CONTROL)})
    bottom = 449 if full else 438
    return {"title": caption, "quote_glyph_bounds": [row["glyph_bounds"] for row in messages],
            "price": price, "treasury": funds, "choices": choices,
            "ok": dialogs.button(image, ocr, (210, bottom - 1, 812, bottom + 23))}


def project_article(image, ocr, project, link=False):
    paint = datalinks.locations(image, ocr, True)
    if (paint["library"]["title"], paint["article"]["title"]) != ("SECRET PROJECTS", PROJECTS[project]):
        raise VisionError("Original project Datalinks article has not settled")
    cost = 480 if project == VOICE else 1600
    paint["cost"] = dialogs.caption(image, ocr, (480, 80, 575, 101), f"COST: {cost}", {(116, 156, 56)})
    paint["prerequisite_glyph_bounds"] = dialogs.bounds(
        image, (485, 113, 738, 131), {(116, 156, 56), (184, 192, 96)})
    if link:
        paint["ascent_link"] = {
            "label": "ASCENT TO TRANSCENDENCE",
            "bounds": dialogs.bounds(image, (430, 280, 620, 299), {(184, 192, 96)}),
        }
    return paint


def build_notice(image, ocr, project):
    choices = []
    for index, (top, label) in enumerate(((420, "ZOOM TO BASE CONTROL"), (442, "PROCEED"))):
        highlighted = image.getpixel((810, top + 8)) in HURRY_SELECTED
        if highlighted != (index == 0):
            raise VisionError("Original construction result has a different initial focus")
        choices.append({**dialogs.caption(image, ocr, (185, top + 1, 416, top + 19), label, {(0, 0, 0)}),
                        "bounds": dialogs.bounds(image, (182, top, 841, top + 20), dialogs.CONTROL),
                        "selected": highlighted})
    return {
        "title": dialogs.caption(image, ocr, (414, 260, 610, 284), "OPERATIONS DIRECTOR"),
        "event": dialogs.caption(image, ocr, (385, 289, 828, 311), "BUILDS " + PROJECTS[project]),
        "illustration_bounds": spatial.measure_bounds(image, (177, 288, 377, 407), lambda pixel: max(pixel) > 32),
        "choices": choices,
        "suppress_popup_bounds": dialogs.bounds(image, (183, 471, 509, 494), dialogs.CONTROL),
        "ok": dialogs.button(image, ocr, (513, 471, 841, 494)),
    }


def gallery(image, ocr, project, close):
    control = dialogs.button(image, ocr, (822, 745, 1024, 768), "CLOSE" if close else "BACK",
                             {(32, 8, 6), (136, 12, 12)})
    art = (431, 284, 591, 382) if close else (212, 202, 813, 562)
    background = {"art_paint_bounds": spatial.measure_bounds(image, art, lambda pixel: max(pixel) >= 160)}
    if not close:
        year = 2102 if project == VOICE else 2103
        caption = dialogs.caption(image, ocr, (252, 128, 771, 144), str(year), dialogs.GREEN)
        source = market.glyph(image, ocr, (252, 128, 771, 144), dialogs.GREEN)["label"]
        if PROJECTS[project].removeprefix("THE ") not in source:
            raise VisionError("Original project chronicle lacks the completed project")
        background["chronicle"] = {**caption, "project": project, "year": year}
    return {"control": control, **background}


def voice_operational(image, ocr):
    return {
        "title": dialogs.caption(image, ocr, (420, 261, 605, 285), "THE VOICE OF PLANET"),
        "message_glyph_bounds": dialogs.bounds(image, (385, 289, 845, 387), market.DIALOG_INK),
        "illustration_bounds": spatial.measure_bounds(image, (177, 288, 377, 407), lambda pixel: max(pixel) > 80),
        "ok": dialogs.button(image, ocr, (182, 419, 840, 445)),
    }


def observe(driver, vision, folder, identity, turn, modal, render):
    error, previous = None, None
    frame = folder / f"{identity}.png"
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            world = original.native(driver)
            live = market.diplomacy.native_diplomacy(driver)
            if world["turn"] != turn or live["modal"] != modal or live["session"]:
                raise VisionError("Original Transcendence context has not settled")
            with vision.Image.open(frame) as screenshot:
                image = screenshot.convert("RGB")
            if image.size != (1024, 768):
                raise ProtocolError("Original Transcendence viewport differs from the declared size")
            paint = render(image, vision.vision, world)
            point = {"id": identity, "world": world, "diplomacy": live, "paint": paint}
            if point == previous:
                return point
            previous = point
        except VisionError as failure:
            previous, error = None, failure
        time.sleep(.25)
    raise ProtocolError(f"Original Transcendence checkpoint {identity} did not settle: {error}")


def score(image, ocr):
    archive = scores.resign
    rows = []
    for top, bottom, color, label, value in (
        (34, 49, archive.GREEN, "POPULATION", "+1"),
        (49, 63, archive.GREEN, "TECHNOLOGY", "+2"),
        (63, 77, archive.GREEN, "SECRET PROJECTS", "+50"),
        (77, 91, archive.GREEN, "OBJECTIVES ACHIEVED", "+1994"),
        (91, 107, archive.GREEN, "RARE LIFE FORMS -25%", "-511"),
        (116, 137, archive.BRIGHT_GREEN, "ALPHA CENTAURI SCORE", "1536"),
    ):
        rows.append({
            "label": dialogs.caption(image, ocr, (195, top, 429, bottom), label, {color}),
            "value": scores.ink(image, ocr, (780, top, 830, bottom), color, value),
        })
    icon_palette = {(53, 61, 115), archive.BLUE, (120, 164, 212)}
    icons = []
    for index, left in enumerate(range(263, 516, 42)):
        area = (left, 713, left + 36, 756)
        icons.append({"index": index, "bounds": dialogs.bounds(image, area, icon_palette),
                      "highlighted": (120, 164, 212) in image.crop(area).getdata()})
    if [entry["index"] for entry in icons if entry["highlighted"]] != [6]:
        raise VisionError("Original Transcendence score icon is not selected")
    return {
        "title": archive.glyph(image, ocr, (382, 8, 651, 27), archive.SCORE_BLUE, "GAIAN ALPHA CENTAURI SCORE"),
        "frame_bounds": dialogs.bounds(image, (190, 6, 833, 507), {(59, 90, 51)}),
        "rows": rows,
        "datalinks": archive.control(image, ocr, (262, 506, 512, 533), (330, 512, 442, 528), "DATALINKS"),
        "close": dialogs.button(image, ocr, (512, 506, 762, 533), "CLOSE"),
        "hud_caption": archive.glyph(image, ocr, (405, 580, 695, 602), archive.SCORE_BLUE,
                                     "GAIAN ALPHA CENTAURI SCORE, M.Y. 2103"),
        "hud_icons": icons,
    }


def capture(case, args, folder):
    with ExitStack() as cleanup:
        observer = original.base.FactionVision()
        cleanup.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        cleanup.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, folder)
        cleanup.callback(driver.close)
        sources = source_fixture(driver)
        config = case["input"]
        world = original.setup(driver, observer, vision, folder, config["seed"])
        if world["players"][0]["owned_tech_ids"] != [6, 56]:
            raise ProtocolError("Original Gaian fixture lacks the declared Threshold of Transcendence")
        points = []

        def add(result):
            points.append(result)
            (folder / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
            return result

        def point(identity, turn, modal, read_paint):
            return add(observe(driver, vision, folder, identity, turn, modal, read_paint))

        def painted(identity, turn, modal, reader, *arguments):
            return point(identity, turn, modal, lambda image, ocr, _: reader(image, ocr, *arguments))

        def click(control):
            market.click(driver, control["bounds"])

        def key(symbol):
            original.base.raw_key(driver, symbol)

        def pref_panel(identity):
            seen = preferences.observe(driver, folder / f"{identity}.png", vision, "open", world)
            add({"id": identity, "world": original.native(driver),
                 "diplomacy": market.diplomacy.native_diplomacy(driver),
                 "preferences": seen})
            return seen["panel"]

        def view_picker(identity, turn, project, focused):
            return point(identity, turn, 1,
                         lambda image, ocr, original_world: picker(driver, image, ocr, original_world, project, focused))

        def choose_project(turn, project, city_before):
            name = "voice" if project == VOICE else "ascent"
            click(city_before["paint"]["change"])
            offered = view_picker(name + "-picker", turn, project, False)
            click(offered["paint"]["target"])
            chosen = view_picker(name + "-selected", turn, project, True)
            ok, = (button for button in chosen["paint"]["paint"]["buttons"] if button["id"] == "ok")
            click(ok)
            applied = painted(name + "-production", turn, 0, city, project)
            if applied["world"]["bases"][0]["project_id"] != project:
                raise ProtocolError(f"Original city did not select {PROJECTS[project]}")
            return applied

        def quote_project(turn, project, before, price, balance):
            name = "voice" if project == VOICE else "ascent"
            click(before["paint"]["hurry"])
            return painted(name + "-quote", turn, 1, hurry, project, price, balance, "cancel")

        def buy_project(turn, project, quote, price, balance, minerals):
            name = "voice" if project == VOICE else "ascent"
            full, = [row for row in quote["paint"]["choices"] if row["id"] == "full"]
            click(full)
            selected = painted(name + "-pay-selected", turn, 1, hurry, project, price, balance, "full")
            click(selected["paint"]["ok"])
            paid = painted(name + "-paid", turn, 0, city, project)
            if (paid["diplomacy"]["relationships"]["player:1"]["energy"], paid["world"]["bases"][0]["raw_minerals"]) != (
                    balance - price, minerals):
                raise ProtocolError("Original project Hurry payment failed to apply its observed price and mineral stock")
            return paid

        def complete_year(identity, year, expected_project):
            built = painted(identity, year, 1, build_notice, expected_project)
            click(built["paint"]["ok"])
            name = "voice" if expected_project == VOICE else "ascent-completed"
            return painted(name + "-article", year, 1, project_article, expected_project, expected_project == VOICE)

        def finish_gallery(name, year, project):
            chronicle = painted(name + "-chronicle", year, 1, gallery, project, False)
            click(chronicle["paint"]["control"])
            memorial = painted(name + "-memorial", year, 1, gallery, project, True)
            click(memorial["paint"]["control"])

        def end_turn(ready):
            market.click(driver, ready["paint"]["turn_complete"]["glyph_bounds"])

        painted("opening", 1, 0, market.paint_map)
        key("ctrl+i")
        panel = pref_panel("preferences-open")
        for name in STAGED_PREFS:
            row, = (entry for entry in panel["checkbox_list"]["rows"] if entry["label"] == name)
            if row["checked"]:
                market.click(driver, row["checkbox_paint"])
            panel = pref_panel("preferences-" + name.rstrip(".").lower().replace(" ", "-"))
        if any(row["checked"] for row in panel["checkbox_list"]["rows"] if row["label"] in STAGED_PREFS):
            raise ProtocolError("Original project movie and interlude preferences are still enabled")
        market.click(driver, panel["buttons"]["OK"]["painted_bounds"])
        painted("preferences-committed", 1, 0, market.paint_map)
        initial_funds = config["balance"]
        market.fund(driver, initial_funds)
        key("Return")
        first_city = painted("initial-city", 1, 0, city, 1)
        voice = choose_project(1, VOICE, first_city)
        quote = quote_project(1, VOICE, voice, 7536, initial_funds)
        buy_project(1, VOICE, quote, 7536, initial_funds, 480)
        key("Escape")
        original.timing.hold_units(driver)
        end_turn(painted("voice-ready", 1, 0, market.paint_map))
        voice_info = complete_year("voice-built", 2, VOICE)
        click(voice_info["paint"]["ascent_link"])
        linked = painted("ascent-linked-article", 2, 1, project_article, ASCENT)
        click(linked["paint"]["footer"]["back"])
        restored = painted("voice-article-after-back", 2, 1, project_article, VOICE, True)
        click(restored["paint"]["footer"]["exit"])
        finish_gallery("voice", 2, VOICE)
        after_voice = painted("city-with-voice", 2, 0, city, 0)
        ascent = choose_project(2, ASCENT, after_voice)
        after_voice_funds = ascent["diplomacy"]["relationships"]["player:1"]["energy"]
        if after_voice_funds != initial_funds - 7536 + 2:
            raise ProtocolError("Original reserve after Voice of Planet differs from the declared fixture")
        quote = quote_project(2, ASCENT, ascent, 51168, after_voice_funds)
        if config["choice"] == "cancel":
            click(quote["paint"]["ok"])
            denied = painted("ascent-unpaid", 2, 0, city, ASCENT)
            if denied["world"] != ascent["world"] or denied["diplomacy"] != ascent["diplomacy"]:
                raise ProtocolError("Cancel changed the original Ascent project or reserve")
        else:
            buy_project(2, ASCENT, quote, 51168, after_voice_funds, 1600)
            key("Escape")
            end_turn(painted("ascent-ready", 2, 0, market.paint_map))
            click(painted("voice-operational", 3, 1, voice_operational)["paint"]["ok"])
            ascent_info = complete_year("ascent-built", 3, ASCENT)
            click(ascent_info["paint"]["footer"]["exit"])
            finish_gallery("ascent", 3, ASCENT)
            motion = credits.observe(driver, vision, folder, (credits.LOWER_BAND,))
            add({"id": "transcendence-credits", "world": original.native(driver),
                 "diplomacy": market.diplomacy.native_diplomacy(driver), "paint": motion})
            driver.click(511, 590)
            painted("transcendence-score", 3, 1, score)
        if [point["id"] for point in points] != config["checkpoints"]:
            raise ProtocolError("Undeclared original Transcendence checkpoint sequence")
        metadata = dict(driver.metadata, **sources, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    return metadata, {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": points}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Transcendence cases")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results, reference = [], None
    for case in request["cases"]:
        folder = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(case, args, folder)
        if reference is not None and metadata != reference:
            raise ProtocolError("Original Transcendence runtime changed between cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("Original Transcendence recorder changed during capture")
    write_response(dict(reference, contract=ALGORITHM, adapter_sha256=initial), results)


if __name__ == "__main__":
    main()
