#!/usr/bin/env python3
"""Observe original Classic single-player saving and fresh-process resumption."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_conquer_eradication_original as scenario
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-conquer-save-resume.json"
LAUNCH = HERE / "observations/smac-gog-classic-conquer-capture.json"
first, stock, hq, editor, hud = scenario.first, scenario.stock, scenario.hq, scenario.editor, scenario.hud
ROOT_ROWS = ("..", "__REDIST", "__SUPPORT", "ALTERNATIVE ART", "APP", "COLOR BLIND PALETTE",
             "COMMONAPPDATA", "FACS", "FX", "MAPS", "MOVIES", "PROJS", "SAVES")
SAVE_DEFAULT = "SANTIAGO OF THE SPARTANS, 2169.SAV"
NAVY = stock.NAVY
SCROLL = {(53, 61, 115), (17, 50, 79)}
GREEN = scenario.GREEN


def fingerprint():
    digest = hashlib.sha256(scenario.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, LAUNCH):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def save_row(image, ocr, index, name, selected):
    top = 185 + index * 22
    editor.selection(image, selected, name, (635, top + 7))
    ink = NAVY if selected else editor.BLUE
    area = (382, top + 1, 641, top + 17)
    glyph = hq.bounds(image, area, {ink})
    if name not in ("..", "__REDIST", "__SUPPORT", "FX"):
        read = stock.paint.text(image, area, ink, ocr, compact=True)
        if read != name.replace(" ", ""):
            raise VisionError(f"original Save directory row {index} reads {read!r}")
    # The tiny FX and leading-underscore directory names are verified on disk.
    icon = hq.bounds(image, (362, top + 1, 381, top + 17), stock.files.ICONS)
    bounds = hq.bounds(image, (359, top, 666, top + 18), editor.SELECTED) if selected else stock.paint.union([icon, glyph])
    return {"label": name, "bounds": bounds, "glyph_bounds": glyph, "icon": icon, "selected": selected}


def save_selector(image, ocr, folder, named, filename):
    in_root = folder == "root"
    entries = ROOT_ROWS if in_root else ("..", "AUTO")
    fields = {
        "frame": stock.paint.outer_frame(image, (346, 153, 679, 548)),
        "title": editor.label(image, ocr, (479, 158, 548, 185), "SAVE", stock.files.TEAL),
        "list_frame": hq.bounds(image, (355, 180, 667, 477), {stock.files.LIST_DARK}),
        "entries": [save_row(image, ocr, index, label, index == int(not in_root)) for index, label in enumerate(entries)],
        "ok": editor.button(image, ocr, (361, 500, 511, 528), (417, 503, 459, 524), "OK"),
        "cancel": editor.button(image, ocr, (511, 500, 663, 528), (547, 503, 633, 524), "CANCEL"),
    }
    name = filename if named else SAVE_DEFAULT if in_root else "AUTO"
    left, right = 364 if named else 366, 433 if named else 560 if in_root else 390
    ink = editor.BLUE if named else NAVY
    area = (left, 479, right, 493)
    parsed = stock.paint.text(image, area, ink, ocr, compact=True)
    if parsed != name.replace(" ", "") and (name, parsed) != ("AUTO", "LAUTO"):
        raise VisionError(f"original Save filename reads {parsed!r}")
    fields["filename"] = {
        "frame": hq.bounds(image, (361, 475, 663, 498), {editor.BLUE}),
        "text": name,
        "glyph_bounds": hq.bounds(image, area, {ink}),
        "selected": not named,
    }
    if in_root:
        fields["scrollbar"] = {key: hq.bounds(image, box, SCROLL) for key, box in (
            ("up", (682, 176, 705, 201)), ("thumb", (681, 200, 706, 224)), ("down", (681, 463, 706, 489)),
        )}
    return fields


def load_selector(image, ocr, filename):
    fields = stock.picker(image, ocr, "load", ("..", "AUTO", filename), 2, None)
    area = (375, 487, 441, 501)
    observed = stock.paint.text(image, area, NAVY, ocr, compact=True)
    if observed != filename:
        raise VisionError(f"original Load filename reads {observed!r}")
    fields["filename_field"].update(text=filename, glyph_bounds=hq.bounds(image, area, {NAVY}), selected=True)
    return fields


def shift(area, dx):
    left, top, right, bottom = area
    return (left + dx, top, right + dx, bottom)


def map_pose(image, ocr, pose):
    spent = pose == "spent"
    tile = scenario.selected_tile(image, ocr, [25, 23] if spent else [28, 22])
    fields = {
        "campaign": first.viewport(image, ocr),
        "tile": tile,
        "unit": first.label(image, ocr, (23, 637, 122, 654),
                            "SCOUT PATROL" if spent else "UNITY ROVER", ink=GREEN),
        "home": (hq.text(image, ocr, (13, 681, 75, 694), GREEN, "IRONHOLM", scales=(2, 3, 4))
                 if spent else first.label(image, ocr, (10, 679, 130, 696), "BUNKER 118", ink=GREEN)),
        "moves": first.label(image, ocr, (11, 695, 105, 711), "MOVES: 1", "MOVES:1", ink=GREEN),
        "orders": first.label(image, ocr, (11, 709, 121, 725), "NO ORDERS", ink=GREEN),
        "stack": {"frame": hq.bounds(image, (139, 701, 767, 760), {hud.GREEN_OUTLINE}),
                  "stats": first.label(image, ocr, (152, 740, 195, 758),
                                       "1-1-1" if spent else "1-1-2", ink=first.facility.prior.STATS)},
    }
    if not spent:
        dx = 96 if pose == "loaded" else 0
        fields["base_marker"] = {
            "caption": first.label(image, ocr, shift((493, 274, 565, 292), dx), "BUNKER 118", ink={first.OWNED_LABEL}),
            "project": first.label(image, ocr, shift((470, 289, 586, 306), dx), "(GOV: SCOUT PATROL)", ink={first.OWNED_LABEL}),
        }
    return fields


def quit_panel(image, ocr, choice):
    rows = []
    for index, (top, right, text, alternate) in enumerate((
        (419, 319, "OOPS, NO, WAIT!", "OOPS, NO, WAIL"),
        (441, 398, "YES, THAT’S AN ORDER MISTER!", "YOS, THAT’S AN ORDER MISTER!"),
    )):
        active = index == choice
        editor.selection(image, active, text, (810, top + 8))
        rows.append({"label": first.label(image, ocr, (185, top + 2, right, top + 20),
                                          text, alternate, ink={editor.BLACK}),
                     "bounds": hq.bounds(image, (181, top, 841, top + 21), editor.SELECTED if active else editor.NORMAL),
                     "selected": active})
    return {
        "frame": hq.bounds(image, (166, 255, 860, 550), {editor.OUTLINE}),
        "title": first.label(image, ocr, (398, 260, 623, 283), "SID MEIER’S ALPHA CENTAURI", "SID MEIER'S ALPHA CENTAURI"),
        "prompt": first.label(image, ocr, (384, 287, 846, 316), "DO YOU REALLY WANT TO QUIT?"),
        "illustration": stock.spatial.measure_bounds(image, (177, 286, 378, 408), lambda pixel: max(pixel) >= 32),
        "choices": rows,
        "ok": editor.button(image, ocr, (179, 469, 843, 497), (492, 474, 531, 492), "OK"),
    }


def press(driver, actions, filename):
    for action in actions:
        if isinstance(action, dict) and "type" in action:
            if action["type"] != filename:
                raise ProtocolError("original Conquer case typed a different save filename")
            subprocess.run(["xdotool", "type", "--clearmodifiers", "--delay", "75", "--", filename],
                           env=driver.env, check=True, timeout=10)
        else:
            first.press(driver, [action])


def observe(image, ocr, step, filename):
    view = step["view"]
    if view == "map":
        return map_pose(image, ocr, step["pose"])
    if view == "save":
        return save_selector(image, ocr, step["folder"], step.get("named", False), filename)
    if view == "load":
        return load_selector(image, ocr, filename)
    if view == "quit":
        return quit_panel(image, ocr, step["choice"])
    raise ProtocolError(f"unknown original Conquer save viewpoint {view!r}")


def validate_route(trace, starting):
    points = {point["id"]: point for point in trace}
    saved = points["game-saved"]["world"]
    spent = points["live-rover-moved-again"]["world"]
    ready, moved, exhausted = (world["units"][2] for world in (starting, saved, spent))
    if [(row["x"], row["y"], row["moves_spent"]) for row in (ready, moved, exhausted)] != [
        (30, 22, 0), (28, 22, 3), (26, 22, 9),
    ]:
        raise ProtocolError("original Bunker 118 Rover locations or movement differ")
    for world in (saved, spent):
        if (world["bases"] != starting["bases"] or world["players"] != starting["players"]
                or world["units"][:2] + world["units"][3:] != starting["units"][:2] + starting["units"][3:]):
            raise ProtocolError("original Conquer movement changed an unrelated actor")
    if (saved != points["rover-moved-to-save-tile"]["world"] or saved != points["fresh-save-restored"]["world"]
            or spent != points["same-move-after-reload"]["world"]):
        raise ProtocolError("fresh original Load did not restore and reproduce the movement boundary")
    old, loaded = (points[identity]["locations"]["base_marker"]["caption"]["bounds"]
                   for identity in ("game-saved", "fresh-save-restored"))
    if [value - before for value, before in zip(loaded, old, strict=True)] != [96, 0, 96, 0]:
        raise ProtocolError("original fresh Load selected its parked actor with an unexpected camera location")


def capture(driver, ocr, folder, spec):
    prior = read_json(first.CASES)
    prefix, = prior["cases"]
    expected = validate_observations(read_json(LAUNCH), prior)[spec["launch_prefix"]]["trace"]
    game = driver.executable.parent
    asset = game / "scenarios" / prefix["input"]["asset"]
    if hashlib.sha256(asset.read_bytes()).hexdigest() != prefix["input"]["asset_sha256"]:
        raise ProtocolError("unsupported original Classic Conquer scenario fingerprint")
    filename = spec["save"]
    if filename != "TRACE.SAV":
        raise ProtocolError("unexpected fixture save name")
    save = game / "saves" / filename
    if save.exists():
        raise ProtocolError("fixture save already exists in the private original tree")
    driver.start()
    title = stock.classic.settled(driver, ocr, folder / "title.png", stock.classic.MAIN_CENTERS, "START GAME", 0)
    launch = [{"id": "title", "view": "main", "locations": title}]
    for step in prefix["input"]["steps"][:spec["launch_checkpoints"] - 1]:
        first.press(driver, step["actions"])
        image = folder / f"{step['id']}.png"
        locations = stock.landing.settled(driver, ocr, image, lambda frame: first.observe(frame, ocr, step))
        point = {"id": step["id"], "view": step["view"], "locations": locations}
        if step.get("world"):
            point["world"] = first.read_world(driver)
        launch.append(point)
    if canonical(launch) != canonical(expected[:spec["launch_checkpoints"]]):
        raise ProtocolError("original Conquer save route differs from its frozen stock launch")
    if not all((game / name).is_dir() for name in ("__redist", "__support", "fx")):
        raise ProtocolError("original Save displayed unexpected source directories")

    trace, receipt = [], {}
    starting = scenario.state(driver)
    for step in spec["steps"]:
        identity, view = step["id"], step["view"]
        press(driver, step["actions"], filename)
        if step.get("restart"):
            previous = driver.process
            receipt.update(exit_status=previous.wait(timeout=45), old_pid=previous.pid)
            driver.start()
            receipt["new_pid"] = driver.process.pid
            if receipt["old_pid"] == receipt["new_pid"]:
                raise ProtocolError("original Classic restart did not start a fresh process")
        frame = folder / f"{identity}.png"
        if view == "title":
            locations = stock.classic.settled(driver, ocr, frame, stock.classic.MAIN_CENTERS, "START GAME", step["focus"])
        else:
            locations = stock.landing.settled(driver, ocr, frame, lambda image: observe(image, ocr, step, filename))
        if step.get("save_confirmed"):
            payload = save.read_bytes()
            if not payload:
                raise ProtocolError("original Classic Save created an empty file")
            receipt.update(size=len(payload), sha256=hashlib.sha256(payload).hexdigest())
            shutil.copyfile(save, folder / filename)
        point = {"id": identity, "view": view, "locations": locations}
        if view in ("map", "save", "quit"):
            point["world"] = scenario.state(driver)
        trace.append(point)
        (folder / "save-resume-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        if receipt and hashlib.sha256(save.read_bytes()).hexdigest() != receipt["sha256"]:
            raise ProtocolError(f"private original save changed after confirmation at {identity}")
    (folder / "private-save-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    validate_route(trace, starting)
    return {"size": [1024, 768], "space": stock.spatial.VIEWPORT_SPACE,
            "launch": {"case": spec["launch_prefix"], "checkpoints": len(launch),
                       "observation_sha256": hashlib.sha256(LAUNCH.read_bytes()).hexdigest()},
            "save": {"filename": filename, "fresh_process": True, "contents_unchanged": True,
                     "confirmed_quit_status": receipt["exit_status"]},
            "starting_world": starting, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Classic Conquer save case")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-conquer-save-resume-", dir=args.artifacts))
    print(f"Private Classic Conquer save and resume frames: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = stock.MenuVision()
        close.callback(ocr.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, folder, case["input"])
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if fingerprint() != initial:
        raise ProtocolError("original Classic Conquer save recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
