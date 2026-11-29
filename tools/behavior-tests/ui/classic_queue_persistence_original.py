#!/usr/bin/env python3
"""Trace original Classic queue templates in two native saves and a restarted game."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_hotseat_save_resume_original as file_ui
from ui import classic_queue_template_original as queue


scope, base, hq, editor = queue.scope, queue.base, queue.hq, queue.editor
classic, pixels = base.landing.classic, base.pixels
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/classic-queue-persistence.json"
STOCK = DIRECTORY / "observations/smac-gog-classic-advanced-governor.json"
MAIN = DIRECTORY / "observations/smac-gog-classic-menu-locations.json"
DEFAULT_SAVE = "DEIRDRE OF THE GAIANS, 2101.SAV"
FILENAME_VARIANTS = {
    DEFAULT_SAVE: {"DEIRDRE OF THE GAIANS, 2101.S5AV", "DEIRDRE OF THE GAIANS, 2101.5AV",
                   "DEIRDRE OF THE GAIANS, 2101. SAV"},
    "TRCQT.SAV": {"TRCOT.SAV"},
    "TRCQZ.SAV": {"TROQZ.SAV", "TRCOZ.SAV", "TRCOZ.SAY", "TROQOZ.SAV", "TROOZ.SAY"},
}


def fingerprint():
    digest = hashlib.sha256(queue.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, STOCK, MAIN, Path(file_ui.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def filename_glyph(image, ocr, area, color, expected):
    bounds = hq.bounds(image, area, {color})
    crop = image.crop(bounds)
    mask = ocr.Image.new("L", crop.size)
    mask.putdata([0 if pixel == color else 255 for pixel in crop.getdata()])
    mask = ocr.ImageOps.expand(mask, 5, 255)
    readings = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS))
                for scale in (3, 4, 5)]
    accepted = {expected, *FILENAME_VARIANTS.get(expected, ())}
    if sum(reading in accepted for reading in readings) < 2:
        raise base.vision.VisionError(f"Classic queue persistence expected filename {expected!r}, read {readings!r}")
    return {"label": expected, "bounds": bounds}


def file_selector(image, ocr, step):
    dx, dy = step.get("offset", [0, 0])

    def shifted(bounds):
        return tuple(value + (dx, dy)[index % 2] for index, value in enumerate(bounds))

    entries = []
    for index, label in enumerate(("..", "AUTO", *step["files"])):
        top = 186 + 22 * index
        selected = image.getpixel((650 + dx, top + 7 + dy)) in pixels.SELECTED_FILL
        if selected != (index == step["file_focus"]):
            raise base.vision.VisionError("Classic queue persistence file selection differs")
        icon = hq.bounds(image, shifted((363, top - 1, 381, top + 17)), pixels.ICON)
        ink = pixels.NAVY if selected else pixels.BLUE
        glyph_area = shifted((383, top + 1, 508, top + 16))
        if label == "..":
            glyph = {"label": label, "bounds": hq.bounds(image, glyph_area, {ink})}
        else:
            glyph = filename_glyph(image, ocr, glyph_area, ink, label) if label in FILENAME_VARIANTS else (
                hq.text(image, ocr, glyph_area, {ink}, label))
        bounds = hq.bounds(image, shifted((357, top, 665, top + 16)), pixels.SELECTED_FILL) if selected else (
            pixels.union([icon, glyph["bounds"]]))
        entries.append({"label": glyph, "icon_bounds": icon, "selected": selected, "bounds": bounds})
    frame = hq.bounds(image, shifted((359, 473, 666, 498)), {pixels.BLUE})
    caret = [x for x in range(frame[0] + 1, frame[2] - 1) if image.getpixel((x, 493 + dy)) == pixels.BLUE]
    if len(caret) > 1:
        raise base.vision.VisionError("Classic queue persistence filename caret differs")
    right = caret[0] if caret else frame[2] - 1
    entry = {"frame_bounds": frame, "selected": step["entry_selected"]}
    if entry["selected"]:
        selection = hq.bounds(image, (365 + dx, 479 + dy, right, 493 + dy), {pixels.BLUE})
        left, top, edge, bottom = selection
        region, ink = (left + 1, top + 1, edge - 1, bottom - 1), pixels.NAVY
        entry["selection_bounds"] = selection
    else:
        region, ink = (365 + dx, 481 + dy, right, 492 + dy), pixels.BLUE
    title = step["view"].upper()
    expected_name = step["name"]
    entry["glyph"] = filename_glyph(image, ocr, region, ink, expected_name)
    return {
        "title": hq.text(image, ocr, shifted((475, 160, 550, 179)), {pixels.TEAL}, title),
        "frame_bounds": hq.bounds(image, (356, 159, 685, 541), {pixels.INNER_FRAME}) if dy else
        pixels.outer_frame(image, (346, 154, 678, 548)),
        "list_frame_bounds": hq.bounds(image, shifted((355, 180, 667, 476)), {pixels.SELECTOR_TITLE_FRAME}),
        "entries": entries,
        "filename": entry,
        "buttons": {label.lower(): file_ui.round_ui.modal_button(image, ocr, label, shifted(bounds))
                    for label, bounds in (("OK", (360, 501, 511, 525)), ("CANCEL", (512, 501, 665, 525)))},
    }


def summary(image, ocr, restarted):
    offset = 9 if restarted else 0

    def shifted(bounds):
        return tuple(value + offset if index % 2 else value for index, value in enumerate(bounds))

    return {
        "frame_bounds": base.spatial.measure_modal_outline(image, (190, 258, 833, 510)) if restarted else
        pixels.outer_frame(image, (175, 252, 850, 547)),
        "title": file_ui.round_ui.ink(image, ocr, shifted((399, 258, 625, 285)), "DIFFICULTY LEVEL: CITIZEN"),
        "portrait_bounds": hq.bounds(image, shifted((196, 284, 335, 448)), {(30, 53, 30)}),
        "info_frame_bounds": hq.bounds(image, shifted((334, 285, 827, 339)), hq.FRAME),
        "leader": file_ui.round_ui.ink(image, ocr, shifted((456, 287, 698, 310)), file_ui.round_ui.LEADERS["gaia"]),
        "year": file_ui.round_ui.ink(image, ocr, shifted((489, 308, 670, 332)), "MISSION YEAR 2101"),
        "buttons": {label.lower(): file_ui.round_ui.modal_button(image, ocr, label, shifted(region))
                    for label, region in (("OK", (204, 456, 510, 482)), ("CANCEL", (512, 456, 820, 482)))},
    }


def choice_panel(image, ocr, affirmative, mode):
    quit_panel = mode == "quit"
    if quit_panel:
        top = 418
        frame = pixels.outer_frame(image, (149, 253, 872, 551))
        title = editor.label(image, ocr, (393, 260, 634, 282), "SID MEIER'S ALPHA CENTAURI")
        prompt = editor.label(image, ocr, (383, 286, 640, 317), "DO YOU REALLY WANT TO QUIT?")
        words = ("OOPS, NO, WAIT!", "YES, THAT'S AN ORDER MISTER!")
        ok_button = (179, 469, 843, 495)
        ok_glyph = (490, 472, 530, 492)
    else:
        top = 375
        frame = hq.bounds(image, (165, 302, 859, 463), {editor.OUTLINE})
        title = editor.label(image, ocr, (415, 317, 610, 339), "OPERATIONS DIRECTOR")
        prompt = editor.label(image, ocr, (179, 345, 414, 368), "DELETE ALL ITEMS IN QUEUE?")
        words = ("NO", "YES")
        ok_button = (178, 426, 844, 452)
        ok_glyph = (493, 428, 528, 449)
    rows = []
    for index, word in enumerate(words):
        y = top + 22 * index
        selected = image.getpixel((760, y + 8)) in editor.SELECTED
        if selected != (index == int(affirmative)):
            raise base.vision.VisionError(f"Classic queue persistence {mode} selection differs")
        if quit_panel:
            alternate = "OOPS, NO, WAIL" if index == 0 else "YOS, THAT’S AN ORDER MISTER!"
            glyph = hq.text(image, ocr, (184, y + 3, 430, y + 21), {queue.BLACK}, word, alternate=alternate)["bounds"]
        else:
            glyph = hq.bounds(image, (182, y + 3, 221, y + 20), {queue.BLACK})
        rows.append({"label": word, "glyph_bounds": glyph, "selected": selected,
                     "bounds": hq.bounds(image, (180, y, 843, y + 22), editor.SELECTED if selected else editor.NORMAL)})
    paint = {"frame_bounds": frame, "title": title, "prompt": prompt,
             "choices": rows, "ok": editor.button(image, ocr, ok_button, ok_glyph, "OK")}
    if quit_panel:
        paint["illustration_bounds"] = base.spatial.measure_bounds(
            image, (179, 286, 377, 408), lambda color: color != (0, 0, 0),
        )
    return paint


def read_visual(image, ocr, step):
    view = step["view"]
    if view in ("save", "load"):
        return {"paint": file_selector(image, ocr, step)}
    if view == "summary":
        return {"paint": summary(image, ocr, step.get("restarted", False))}
    if view == "main":
        return {"paint": classic.read_menu(ocr, image, classic.MAIN_CENTERS)}
    if view in ("quit", "clear-queue"):
        paint = {view.replace("-", "_"): choice_panel(image, ocr, step["affirmative"], view)}
        if view == "clear-queue":
            paint["queue"] = queue.read_queue(image, ocr, step["waiting"], 1)
        return {"paint": paint}
    if view in ("city-tour", "city", "map"):
        return scope.governor.observe(image, ocr, step)
    observed = queue.read_visual(image, ocr, step)
    if view == "slots":
        # The fifth row clears the city portrait and arrow behind the first four rows.
        menu = observed["paint"]["menu"]
        right = hq.bounds(image, (183, 687, 290, 705), editor.NORMAL)[2]
        if right != (284 if step["named"] else 280):
            raise base.vision.VisionError("Classic queue template slot pane right edge differs")
        menu["bounds"] = hq.bounds(image, (183, 606, right, 766), editor.NORMAL)
        for index, row in enumerate(menu["rows"]):
            top = 606 + 20 * index
            row["bounds"] = hq.bounds(image, (183, top, right, top + 20), editor.NORMAL)
    return observed


def save_receipt(driver, name):
    path = file_ui.named_saves(driver).get(name)
    if path is None or not path.stat().st_size:
        raise ProtocolError(f"Classic queue persistence did not write {name}")
    data = path.read_bytes()
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "visible_template_name_in_save_bytes": b"twin queue" in data.lower()}


def restart(driver):
    former = driver.process
    status = former.wait(timeout=45)
    if status not in (0, 1):
        raise ProtocolError(f"Classic queue persistence normal Quit exited with {status}")
    driver.process = subprocess.Popen([str(driver.wine), str(driver.executable)],
                                      cwd=driver.executable.parent, env=driver.env, stdout=driver.log, stderr=driver.log)
    if driver.process.pid == former.pid:
        raise ProtocolError("Classic queue persistence did not launch a fresh original process")
    return {"old_pid": former.pid, "new_pid": driver.process.pid, "exit_status": status}


def capture(driver, ocr, folder, config, accepted, main):
    prefix = base.landing.capture(driver, ocr, folder, base.pixels, base.hud)
    if canonical(prefix) != canonical(accepted["prefix"]):
        raise ProtocolError("Classic queue persistence differs from the frozen original landing")
    saves = config["save_names"]
    if set(saves) & file_ui.named_saves(driver).keys():
        raise ProtocolError("Classic queue persistence fixture already contains the declared saves")
    raw_trace = {}
    trace, receipts = [], {}
    process_receipt = None
    for step in config["steps"]:
        identity = step["id"]
        queue.execute(driver, step["actions"])
        if step.get("restart"):
            process_receipt = restart(driver)
        point = base.landing.settled(driver, ocr, folder / f"{identity}.png",
                                    lambda image: read_visual(image, ocr, step))
        raw = point.pop("private", {})
        if "reserves" in raw:
            reserves = raw["reserves"]
            amount = reserves["amount"] if isinstance(reserves, dict) else reserves
            opening = raw_trace.get("stock-map", raw)["reserves"]
            if amount != (opening["amount"] if isinstance(opening, dict) else opening):
                raise ProtocolError(f"Classic queue persistence changed Gaian treasury at {identity}")
        raw_trace[identity] = raw
        if step.get("creates"):
            name = step["creates"]
            receipt = save_receipt(driver, name)
            if receipt["visible_template_name_in_save_bytes"] != (name == saves[1]):
                raise ProtocolError(f"Classic queue persistence native template marker differs in {name}")
            receipts[name] = receipt
        if set(receipts) != set(file_ui.named_saves(driver)):
            raise ProtocolError(f"Classic queue persistence wrote an unexpected save at {identity}")
        if any(save_receipt(driver, name) != receipt for name, receipt in receipts.items()):
            raise ProtocolError(f"Classic queue persistence modified an immutable native save at {identity}")
        if step["view"] == "main" and point["paint"] != main:
            raise ProtocolError("Classic queue persistence restart differs from the stock main menu")
        trace.append({"id": identity, "view": step["view"], **point})
        (folder / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    if trace[:3] != accepted["trace"][:3]:
        raise ProtocolError("Classic queue persistence differs from the accepted original city opening")
    location = raw_trace["stock-map"]["tile"]
    if any(raw_trace[identity]["tile"] != location for identity in ("pre-save-loaded", "post-save-loaded")):
        raise ProtocolError("Classic queue persistence did not return to the saved original tile")
    (folder / "private-readbacks.json").write_text(
        json.dumps({"saves": receipts, "process": process_receipt, "checkpoints": raw_trace}, indent=2) + "\n")
    return {
        "prefix": prefix, "size": [1024, 768], "space": base.spatial.VIEWPORT_SPACE, "trace": trace,
        "persistence": {"native_saves_unchanged": True, "normal_quit": True, "fresh_original_process": True,
                        "same_private_profile": True, "selected_tile_restored": True, "treasury_preserved": True,
                        "native_template_name_present_only_in": saves[1]},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Classic queue persistence case")
    case, = request["cases"]
    config = case["input"]
    accepted = validate_observations(read_json(STOCK), read_json(scope.prior.CASES))[config["opening_prefix"]]
    menu_case, = read_json(classic.CASES)["cases"]
    menus = validate_observations(read_json(MAIN), read_json(classic.CASES))[menu_case["id"]]["trace"]
    main_paint = next(point["locations"] for point in menus if point["id"] == "main")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-queue-persistence-", dir=args.artifacts))
    print(f"Private original Classic queue persistence frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = base.vision.MenuVision()
        close.callback(ocr.close)
        driver = classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, folder, config, accepted, main_paint)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if initial != fingerprint():
        raise ProtocolError("Classic queue persistence recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
