#!/usr/bin/env python3
"""Observe protected local Hotseat Save and Exit, reload, and both resumed seats."""

import argparse
import hashlib
from itertools import groupby
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hotseat_first_round_original as round_ui
from ui import classic_hq_reports_original as hq
from ui import classic_landing_locations_original as landing
from ui import map_hud_locations_original as hud
from ui import save_load_locations_original as pixels
from ui import spatial, vision


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-hotseat-save-resume.json"
PREFIX = DIRECTORY / "observations/smac-gog-classic-hotseat-first-round.json"
ENTRY_BLUE = (120, 164, 212)
SELECTION = (100, 81, 63)
BLACK = (0, 0, 0)
MASK_CELL = (".##...", ".###.#", "######", ".##...", "####..", "#.##..")
SAVE_DEFAULT = "DEIRDRE OF THE GAIANS, 2102.SAV"
MASK_LENGTH = 8


def fingerprint():
    digest = hashlib.sha256(round_ui.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, PREFIX, round_ui.CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def privacy(image, ocr, regions):
    if any(image.crop(region).getbbox() is not None for region in regions):
        raise vision.VisionError("Classic Hotseat covered dialog exposes viewport paint")
    if not {hud.TEAL_TEXT, hud.GREEN_TEXT}.isdisjoint(image.crop((784, 726, 902, 754)).getdata()):
        raise vision.VisionError("Classic Hotseat covered dialog exposes campaign values")
    return {"covered_regions": regions, "campaign_values_hidden": True, "hud": round_ui.map_chrome(image, ocr, True)}


def password_input(image, x, top, masked=False, selected=False):
    surface = []
    for y in range(top + 1, top + 20, 2):
        for color, run in groupby(range(x, 847), key=lambda col: image.getpixel((col, y)) in {BLACK, ENTRY_BLUE, SELECTION}):
            columns = list(run)
            if color and len(columns) > 410:
                surface.append((columns[0], y, columns[-1] + 1))
    if not surface or len({(left, right) for left, _, right in surface}) != 1:
        raise vision.VisionError("Classic Hotseat password entry surface differs")
    left, y, right = surface[0]
    if left != x:
        raise vision.VisionError("Classic Hotseat password entry does not start at its observed position")
    data = {"entry_bounds": [left, y, right, surface[-1][1] + 1], "entered": masked, "selected": selected}
    field = (x, top + 4, x + MASK_LENGTH * 6 - 1, top + 10)
    selected_paint = SELECTION in set(image.crop(field).getdata())
    if selected_paint != selected:
        raise vision.VisionError("Classic Hotseat masked password selection differs")
    if not masked:
        if ENTRY_BLUE in set(image.crop(field).getdata()):
            raise vision.VisionError("Classic Hotseat password entry unexpectedly contains text")
        return data
    foreground = BLACK if selected else ENTRY_BLUE
    for y, cell in enumerate(MASK_CELL, field[1]):
        glyphs = "".join("#" if image.getpixel((col, y)) == foreground else "." for col in range(field[0], field[2]))
        if glyphs != (cell * MASK_LENGTH)[:-1]:
            raise vision.VisionError("Classic Hotseat did not render the declared password mask")
    data["masked_glyphs"] = {"count": MASK_LENGTH, "bounds": hq.bounds(image, field, {foreground})}
    if selected:
        data["selection_bounds"] = hq.bounds(image, (x, top, x + MASK_LENGTH * 6 + 1, top + 20), {SELECTION})
    return data


def handoff(image, ocr, step):
    mode = step["password"]
    protected = mode.startswith("protected")
    masked = not mode.endswith("empty")
    input_x = 302 if protected else 405
    prompt = "ENTER PASSWORD:" if protected else "SET PASSWORD OR PRESS ENTER:"
    seat, year = step["seat"], step["year"]
    return {
        **privacy(image, ocr, [[0, 0, 1024, 253], [0, 254, 146, 508], [877, 254, 1024, 508]]),
        "frame": hq.bounds(image, (172, 253, 853, 470), hq.FRAME),
        "title": round_ui.ink(image, ocr, (395, 259, 627, 279), "HOTSEAT/EMAIL MULTIPLAYER"),
        "heading": round_ui.ink(image, ocr, (434, 307, 595, 330), "NEXT PLAYER TURN"),
        "leader": round_ui.ink(image, ocr, (413, 349, 614, 370), round_ui.LEADERS[seat]),
        "year": round_ui.ink(image, ocr, (436, 388, 593, 412), f"MISSION YEAR {year}"),
        "password": {
            "prompt": round_ui.ink(image, ocr, (181, 441, input_x - 3, 462), prompt, ENTRY_BLUE),
            **password_input(image, input_x, 440, masked, mode.endswith("selected")),
        },
        "buttons": [round_ui.modal_button(image, ocr, "SAVE AND EXIT", (178, 473, 510, 496)),
                    round_ui.modal_button(image, ocr, "OK", (513, 473, 843, 496))],
    }


def verify_password(image, ocr, masked):
    return {
        **privacy(image, ocr, [[0, 0, 1024, 253], [0, 254, 146, 508], [877, 254, 1024, 508]]),
        "frame": hq.bounds(image, (172, 253, 853, 348), hq.FRAME),
        "title": round_ui.ink(image, ocr, (441, 261, 579, 280), "PASSWORD"),
        "heading": round_ui.ink(image, ocr, (178, 291, 411, 313), "PLEASE VERIFY NEW PASSWORD"),
        "password": {"prompt": round_ui.ink(image, ocr, (180, 319, 258, 341), "PASSWORD:", ENTRY_BLUE),
                     **password_input(image, 261, 320, masked)},
        "buttons": [round_ui.modal_button(image, ocr, label, region) for label, region in (
            ("OK", (179, 353, 510, 376)), ("CANCEL", (513, 353, 843, 376)),
        )],
    }


def path_selector(image, ocr, kind, named, filename):
    loading = kind == "load"
    dx, dy = (9, 9) if loading else (0, 0)

    def shifted(region):
        return [value + (dx, dy)[index % 2] for index, value in enumerate(region)]

    frame = (hq.bounds(image, (356, 159, 685, 541), {pixels.INNER_FRAME}) if loading
             else pixels.outer_frame(image, (346, 154, 678, 548)))
    listing = []
    rows = [("..", 186, not loading), ("AUTO", 208, False)]
    if loading:
        rows.append((filename, 230, True))
    for label, top, selected in rows:
        row = shifted((357, top, 665, top + 16))
        focused = image.getpixel((650 + dx, top + 7 + dy)) in pixels.SELECTED_FILL
        if focused != selected:
            raise vision.VisionError("Classic Hotseat selector row focus differs")
        icon = hq.bounds(image, shifted((363, top - 1, 381, top + 17)), pixels.ICON)
        color = pixels.NAVY if focused else pixels.BLUE
        area = shifted((383, top + 1, 508, top + 16))
        glyph = hq.bounds(image, area, {color})
        if label != "..":
            round_ui.ink(image, ocr, area, label, color, compact=label == filename)
        row_bounds = hq.bounds(image, row, pixels.SELECTED_FILL) if focused else pixels.union([icon, glyph])
        listing.append({"label": label, "selected": focused, "bounds": row_bounds, "glyph": glyph, "icon": icon})
    field = hq.bounds(image, shifted((359, 473, 666, 498)), {pixels.BLUE})
    selected = kind == "load" or not named
    caret = [x for x in range(field[0] + 1, field[2] - 1) if image.getpixel((x, 493 + dy)) == pixels.BLUE]
    if len(caret) > 1:
        raise vision.VisionError("Classic Hotseat selector filename caret is ambiguous")
    entry_right = caret[0] if caret else field[2] - 1
    text = filename if loading or named else SAVE_DEFAULT
    entry = {"frame": field, "selected": selected}
    if selected:
        entry["selection_bounds"] = hq.bounds(
            image, (365 + dx, 479 + dy, entry_right, 493 + dy), {pixels.BLUE},
        )
        left, top, right, bottom = entry["selection_bounds"]
        face = (left + 1, top + 1, right - 1, bottom - 1)
    else:
        face = (365 + dx, 481 + dy, entry_right, 492 + dy)
    if text == SAVE_DEFAULT:
        entry["text"] = hq.text(image, ocr, face, {pixels.NAVY}, text,
                                alternate="DEIRDRE OF THE GAIANS, 2102.5AV")
    else:
        entry["text"] = round_ui.ink(image, ocr, face, text, pixels.NAVY if selected else pixels.BLUE, compact=True)
    result = {
        "frame": frame,
        "title": round_ui.ink(image, ocr, shifted((475, 160, 550, 179)), kind.upper(), pixels.TEAL),
        "list_frame": hq.bounds(image, shifted((355, 180, 667, 476)), {pixels.SELECTOR_TITLE_FRAME}),
        "entries": listing,
        "filename": entry,
        "buttons": [round_ui.modal_button(image, ocr, label, shifted(region)) for label, region in (
            ("OK", (360, 501, 511, 525)), ("CANCEL", (512, 501, 665, 525)),
        )],
    }
    if not loading:
        result.update(privacy(image, ocr, [[0, 0, 1024, 153], [0, 154, 327, 507], [696, 154, 1024, 507]]))
    return result


def load_summary(image, ocr):
    return {
        "frame": spatial.measure_modal_outline(image, (190, 258, 833, 510)),
        "title": round_ui.ink(image, ocr, (399, 270, 625, 292), "DIFFICULTY LEVEL: CITIZEN"),
        "portrait_frame": hq.bounds(image, (196, 294, 335, 455), {(30, 53, 30)}),
        "info_frame": hq.bounds(image, (334, 295, 827, 347), hq.FRAME),
        "leader": round_ui.ink(image, ocr, (456, 299, 698, 321), round_ui.LEADERS["gaia"]),
        "year": round_ui.ink(image, ocr, (489, 319, 670, 341), "MISSION YEAR 2102"),
        "buttons": [round_ui.modal_button(image, ocr, label, area) for label, area in (
            ("OK", (204, 467, 510, 491)), ("CANCEL", (512, 467, 820, 491)),
        )],
    }


def tile_paint(image):
    return hashlib.sha256(image.crop((143, 620, 239, 696)).tobytes()).hexdigest()


def resumed_map(image, ocr, seat):
    paint = round_ui.map_chrome(image, ocr, False)
    energy, reserves = hq.map_reserves(image, ocr)
    paint["campaign"] = {"year": round_ui.ink(image, ocr, (784, 726, 900, 741), "MISSION YEAR 2102",
                                               hud.TEAL_TEXT, compact=True), "energy": energy}
    paint["scout"] = {
        "type": round_ui.ink(image, ocr, (32, 637, 118, 655), "SCOUT PATROL", hud.GREEN_TEXT, compact=True),
        "moves": round_ui.ink(image, ocr, (12, 696, 78, 709), "MOVES:1", hud.GREEN_TEXT, compact=True),
        "order": round_ui.ink(image, ocr, (10, 708, 131, 724), "HOLD", hud.GREEN_TEXT, compact=True),
        "faction_flag": hq.bounds(image, (16, 579, 41, 609), round_ui.SCOUT_FLAGS[seat]),
    }
    paint["no_orders_banner"] = round_ui.ink(
        image, ocr, (286, 522, 733, 543),
        "MISSION YEAR 2102: NO UNITS NEED NEW ORDERS. PRESS ENTER FOR NEXT TURN.", (232, 212, 140),
    )
    return paint, {"reserves": reserves, "tile_label_sha256": tile_paint(image),
                   "minimap_viewport": hq.bounds(image, (780, 597, 1018, 721), {(255, 255, 255)})}


def read_view(image, ocr, step, filename):
    kind = step["view"]
    if kind == "handoff" and "password" in step:
        return {"paint": handoff(image, ocr, step)}
    if kind == "verify":
        return {"paint": verify_password(image, ocr, step.get("masked", False))}
    if kind in ("save", "load"):
        return {"paint": path_selector(image, ocr, kind, step.get("named", False), filename)}
    if kind == "summary":
        return {"paint": load_summary(image, ocr)}
    if kind == "resumed-map":
        paint, private = resumed_map(image, ocr, step["seat"])
        return {"paint": paint, "private": private}
    data = round_ui.read_view(image, ocr, step)
    if kind == "active":
        data["private"]["tile_label_sha256"] = tile_paint(image)
    return data


def dispatch(driver, step, entries):
    if "click" in step:
        driver.click(*step["click"])
    if step.get("key") == "Hold":
        subprocess.run(["xdotool", "keydown", "--clearmodifiers", "h", "sleep", ".18", "keyup", "h"],
                       env=driver.env, check=True, timeout=10)
    elif "key" in step:
        driver.key(step["key"])
    if "type" in step:
        try:
            subprocess.run(["xdotool", "type", "--clearmodifiers", "--delay", "75", "--", entries[step["type"]]],
                           env=driver.env, check=True, timeout=10)
        except subprocess.SubprocessError:
            raise ProtocolError("Classic Hotseat text input failed") from None


def named_saves(driver):
    return {file.name.upper(): file for file in (driver.work / "game" / "saves").glob("*")
            if file.is_file() and file.suffix.lower() == ".sav"}


def observe_step(driver, ocr, folder, step, read):
    point = landing.settled(driver, ocr, folder / f"{step['id']}.png", read)
    return {"id": step["id"], "view": step["view"], **point}


def capture(driver, ocr, folder, config, prefix_steps, expected_prefix):
    filename = config["save_name"]
    password = secrets.token_hex(MASK_LENGTH // 2)
    wrong = ("0" if password[0] != "0" else "1") + password[1:]
    entries = {"correct": password, "wrong": wrong, "filename": filename}
    if filename in named_saves(driver):
        raise ProtocolError("Classic Hotseat fixture already contains the declared save")
    driver.start()
    prefix_ids = []
    for step, expected in zip(prefix_steps, expected_prefix, strict=True):
        dispatch(driver, step, entries)
        point = observe_step(driver, ocr, folder, step, lambda image: round_ui.read_view(image, ocr, step))
        point.pop("private", None)
        if canonical(point) != canonical(expected):
            raise ProtocolError(f"Classic Hotseat prefix differs at {step['id']}")
        prefix_ids.append(point["id"])

    trace, private, receipt = [], {}, None
    for step in config["steps"]:
        identity = step["id"]
        if identity == "save-open":
            before_cancel = set(named_saves(driver))
        dispatch(driver, step, entries)
        if step.get("wait_for_exit_and_relaunch"):
            process = driver.process
            status = process.wait(timeout=45)
            saved = named_saves(driver).get(filename)
            if saved is None or not saved.stat().st_size:
                raise ProtocolError("Classic Hotseat Save and Exit did not write the declared file")
            digest = hashlib.sha256(saved.read_bytes()).hexdigest()
            receipt = {"exit_status": status, "size": saved.stat().st_size, "sha256": digest}
            shutil.copyfile(saved, folder / filename)
            driver.start()
            if driver.process.pid == process.pid:
                raise ProtocolError("Classic Hotseat did not launch a fresh game process")
        if identity == "load-open" and hashlib.sha256(named_saves(driver)[filename].read_bytes()).hexdigest() != receipt["sha256"]:
            raise ProtocolError("Classic Hotseat load selector did not point to the saved file")
        point = observe_step(driver, ocr, folder, step, lambda image: read_view(image, ocr, step, filename))
        if "private" in point:
            private[identity] = point.pop("private")
        if identity == "save-canceled" and set(named_saves(driver)) != before_cancel:
            raise ProtocolError("Cancel changed the visible classic Hotseat save set")
        trace.append(point)
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-save-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    (folder / "private-world-readbacks.json").write_text(json.dumps(private, indent=2) + "\n")
    for seat in ("gaian", "hive"):
        ready, held, resumed = (private[f"{seat}-{phase}"] for phase in ("active", "held", "resumed"))
        if (ready["reserves"] != held["reserves"] or ready["tile_panel_sha256"] != held["tile_panel_sha256"] or
                held["tile_label_sha256"] != resumed["tile_label_sha256"]):
            raise ProtocolError("Classic Hotseat visible scout tile labels changed across save and resume")
    return {"size": [1024, 768], "space": spatial.VIEWPORT_SPACE, "matched_prefix": prefix_ids, "trace": trace,
            "persistence": {"save_name": filename, "canceled_did_not_create_save": True, "process_restarted": True,
                            "saved_file_loaded": True, "both_seat_tile_labels_preserved": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared classic Hotseat save/resume case")
    case, = request["cases"]
    config = case["input"]
    prefix_case, = read_json(round_ui.CASES)["cases"]
    prefix = validate_observations(read_json(PREFIX), read_json(round_ui.CASES))[config["prefix"]]["trace"]
    base_steps = prefix_case["input"]["steps"]
    last = next(index for index, point in enumerate(prefix) if point["id"] == config["prefix_end"]) + 1
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-hotseat-resume-", dir=args.artifacts))
    print(f"Private original Hotseat save and frames: {folder}", file=sys.stderr, flush=True)
    ocr = vision.MenuVision()
    try:
        driver = round_ui.classic.ClassicDriver(args.assets, args.wine, folder)
        try:
            result = capture(driver, ocr, folder, config, base_steps[:last], prefix[:last])
            metadata = driver.metadata
        finally:
            driver.close()
    finally:
        ocr.close()
    if initial != fingerprint():
        raise ProtocolError("Classic Hotseat save/resume recorder changed during capture")
    write_response(dict(metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
