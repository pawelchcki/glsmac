#!/usr/bin/env python3
"""Observe original Classic same-file overwrite decline and acceptance."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_conquer_save_resume_original as prior
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-save-overwrite.json"
SAVE_PREFIX = HERE / "observations/smac-gog-classic-conquer-save-resume.json"
first, stock, editor, hq = prior.first, prior.stock, prior.editor, prior.hq


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint():
    checksum = hashlib.sha256(prior.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, SAVE_PREFIX):
        checksum.update(path.read_bytes())
    return checksum.hexdigest()


def launch(driver, ocr, folder, spec):
    suite = read_json(first.CASES)
    case, = suite["cases"]
    route = case["input"]
    game = driver.executable.parent
    if digest(game / "scenarios" / route["asset"]) != route["asset_sha256"]:
        raise ProtocolError("unsupported original Classic Conquer scenario fingerprint")
    expected = validate_observations(read_json(prior.LAUNCH), suite)[spec["launch_prefix"]]["trace"]
    driver.start()
    title = stock.classic.settled(driver, ocr, folder / "title.png", stock.classic.MAIN_CENTERS, "START GAME", 0)
    trace = [{"id": "title", "view": "main", "locations": title}]
    for step in route["steps"][:spec["launch_checkpoints"] - 1]:
        first.press(driver, step["actions"])
        image = folder / f"{step['id']}.png"
        locations = stock.landing.settled(driver, ocr, image, lambda frame: first.observe(frame, ocr, step))
        point = {"id": step["id"], "view": step["view"], "locations": locations}
        if step.get("world"):
            point["world"] = first.read_world(driver)
        trace.append(point)
    if canonical(trace) != canonical(expected[:spec["launch_checkpoints"]]):
        raise ProtocolError("original overwrite route differs from its frozen Conquer launch")
    return len(trace)


def save_rows(image, ocr, filename):
    return [prior.save_row(image, ocr, index, label, index == 2)
            for index, label in enumerate(("..", "AUTO", filename))]


def existing_selector(image, ocr, filename):
    area = (367, 480, 433, 492)
    if stock.paint.text(image, area, prior.NAVY, ocr, compact=True) != filename:
        raise VisionError("waiting for the selected original Save filename")
    return {
        "frame": stock.paint.outer_frame(image, (346, 153, 679, 548)),
        "title": editor.label(image, ocr, (479, 158, 548, 185), "SAVE", stock.files.TEAL),
        "list_frame": hq.bounds(image, (355, 180, 667, 477), {stock.files.LIST_DARK}),
        "entries": save_rows(image, ocr, filename),
        "filename": {
            "frame": hq.bounds(image, (361, 475, 663, 498), {editor.BLUE}),
            "text": filename,
            "glyph_bounds": hq.bounds(image, area, {prior.NAVY}),
            # Exclude the blinking caret column beside the selected filename.
            "selection_bounds": hq.bounds(image, (365, 479, 434, 493), {editor.BLUE}),
            "selected": True,
        },
        "ok": editor.button(image, ocr, (361, 500, 511, 528), (423, 507, 453, 521), "OK"),
        "cancel": editor.button(image, ocr, (511, 500, 663, 528), (552, 507, 626, 521), "CANCEL"),
    }


def confirmation(image, ocr, filename):
    area = (370, 289, 654, 310)
    message = stock.paint.text(image, area, editor.BLUE, ocr).replace("TRACE. SAV", "TRACE.SAV")
    if message != f"{filename} ALREADY EXISTS. OVERWRITE?":
        raise VisionError(f"original overwrite warning reads {message!r}")
    buttons = {}
    for label, face, glyph in (
        ("OK", (268, 320, 510, 345), (372, 323, 407, 340)),
        ("CANCEL", (513, 320, 754, 345), (599, 323, 664, 340)),
    ):
        selected = any(pixel in editor.SELECTED for pixel in image.crop(face).getdata())
        buttons[label.lower()] = {**editor.button(image, ocr, face, glyph, label), "selected": selected}
    return {
        "frame": stock.paint.outer_frame(image, (248, 252, 775, 552)),
        "title_frame": hq.bounds(image, (260, 256, 763, 285), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (475, 259, 548, 279), "WARNING"),
        "prompt_frame": hq.bounds(image, (260, 285, 763, 318), {editor.OUTLINE}),
        "prompt": {"label": message, "bounds": hq.bounds(image, area, {editor.BLUE})},
        "buttons": buttons,
        "background_save": {
            "title": editor.label(image, ocr, (479, 158, 548, 185), "SAVE", stock.files.TEAL),
            "visible_list_frame": hq.bounds(image, (355, 180, 667, 254), {stock.files.LIST_DARK}),
            "visible_entries": save_rows(image, ocr, filename),
        },
    }


def observe(image, ocr, step, filename):
    view = step["view"]
    if view == "existing-save":
        return existing_selector(image, ocr, filename)
    if view == "overwrite":
        return confirmation(image, ocr, filename)
    if view == "map":
        for left, right, y in ((354, 670, 154), (261, 763, 255)):
            if sum(image.getpixel((x, y)) == stock.paint.FRAME for x in range(left, right)) >= 300:
                raise VisionError("waiting for both original Save dialogs to close")
    if step.get("pose") == "loaded-spent":
        return {
            **prior.map_pose(image, ocr, "spent"),
            "base_marker": {
                "caption": first.label(image, ocr, (732, 249, 805, 266), "BUNKER 118", ink={first.OWNED_LABEL}),
                "project": first.label(image, ocr, (710, 266, 827, 282), "(GOV: SCOUT PATROL)", ink={first.OWNED_LABEL}),
            },
        }
    return prior.observe(image, ocr, step, filename)


def validate_route(trace, starting):
    for point in trace:
        if "world" not in point:
            continue
        world = point["world"]
        if {key: value for key, value in world.items() if key != "units"} != {
            key: value for key, value in starting.items() if key != "units"
        } or world["units"][:2] + world["units"][3:] != starting["units"][:2] + starting["units"][3:]:
            raise ProtocolError(f"original overwrite changed unrelated world state at {point['id']}")
    points = {point["id"]: point for point in trace}
    warning = points["overwrite-warning"]["locations"]
    if (any(button["selected"] for button in warning["buttons"].values())
            or warning != points["warning-after-tab"]["locations"]
            or warning != points["overwrite-warning-reopened"]["locations"]):
        raise ProtocolError("original overwrite warning changed observed button paint")
    selector = points["initial-save-selected"]["locations"]
    if selector != points["overwrite-cancelled"]["locations"] or selector != points["replacement-save-selected"]["locations"]:
        raise ProtocolError("original overwrite Cancel did not retain the selected Save entry")
    if points["declined-load-selector"]["locations"] != points["replacement-load-selector"]["locations"]:
        raise ProtocolError("original fresh Loads did not select the same saved file")
    first_save = points["game-saved"]["world"]
    second_save = points["overwrite-replaced"]["world"]
    for world, (x, y, moves) in zip((starting, first_save, second_save),
                                    ((30, 22, 0), (28, 22, 3), (26, 22, 9)), strict=True):
        rover = world["units"][2]
        if rover != {**starting["units"][2], "x": x, "y": y, "moves_spent": moves,
                     "tile_offset_bytes": first.native.tile_offset(x, y, 48, 48)}:
            raise ProtocolError("original overwrite Rover identity, position or movement differs")
    expected = starting
    movement_checkpoints = {
        "rover-moved-to-save-tile": first_save,
        "rover-moved-again": second_save,
        "declined-save-loaded": first_save,
        "replacement-rover-move": second_save,
    }
    for point in trace:
        if "world" in point:
            expected = movement_checkpoints.get(point["id"], expected)
            if point["world"] != expected:
                raise ProtocolError(f"original overwrite changed the observed world at {point['id']}")


def capture(driver, ocr, folder, case):
    spec = case["input"]
    filename = spec["save"]
    if filename != "TRACE.SAV":
        raise ProtocolError("unexpected private overwrite filename")
    save = driver.executable.parent / "saves" / filename
    if save.exists():
        raise ProtocolError("overwrite fixture path is already occupied in private tree")
    count = launch(driver, ocr, folder, spec)
    starting = prior.scenario.state(driver)
    frozen_suite = read_json(prior.CASES)
    frozen_case, = frozen_suite["cases"]
    frozen = validate_observations(read_json(SAVE_PREFIX), frozen_suite)[frozen_case["id"]]["trace"]
    trace, receipts, exits = [], {}, []
    first_save_steps = spec["first_save_checkpoints"]
    for index, step in enumerate(spec["steps"]):
        identity, view = step["id"], step["view"]
        prior.press(driver, step["actions"], filename)
        if step.get("restart"):
            previous = driver.process
            exit_status = previous.wait(timeout=45)
            driver.start()
            if previous.pid == driver.process.pid or exit_status != 1:
                raise ProtocolError("original overwrite reload did not follow a confirmed quit and fresh process")
            exits.append({"status": exit_status, "old_pid": previous.pid, "new_pid": driver.process.pid})
        frame = folder / f"{identity}.png"
        if view == "title":
            locations = stock.classic.settled(driver, ocr, frame, stock.classic.MAIN_CENTERS, "START GAME", 0)
        else:
            locations = stock.landing.settled(driver, ocr, frame, lambda image: observe(image, ocr, step, filename))
        version = step.get("disk")
        if step.get("write"):
            if version in receipts or not save.is_file() or not save.stat().st_size:
                raise ProtocolError(f"original Save did not write a new nonempty fixture at {identity}")
            checksum = digest(save)
            if any(checksum == receipt["sha256"] for receipt in receipts.values()):
                raise ProtocolError("original accepted overwrite retained the earlier save bytes")
            receipts[version] = {"sha256": checksum, "size": save.stat().st_size}
            shutil.copyfile(save, folder / f"{version}.sav")
        if version is not None:
            if not save.is_file() or digest(save) != receipts[version]["sha256"]:
                raise ProtocolError(f"private original save changed unexpectedly at {identity}")
        elif save.exists():
            raise ProtocolError(f"original Save created the fixture early at {identity}")
        point = {"id": identity, "view": view, "locations": locations}
        if view not in ("title", "load"):
            point["world"] = prior.scenario.state(driver)
        if index < first_save_steps and canonical(point) != canonical(frozen[index]):
            raise ProtocolError(f"original overwrite differs from frozen first save at {identity}")
        if version is not None:
            point["disk"] = version
        trace.append(point)
        (folder / "overwrite-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    (folder / "private-overwrite-receipts.json").write_text(json.dumps({"saves": receipts, "quits": exits}, indent=2) + "\n")
    validate_route(trace, starting)
    return {
        "size": [1024, 768],
        "space": stock.spatial.VIEWPORT_SPACE,
        "launch": {"case": spec["launch_prefix"], "checkpoints": count, "observation_sha256": digest(prior.LAUNCH)},
        "first_save": {"case": frozen_case["id"], "checkpoints": first_save_steps, "observation_sha256": digest(SAVE_PREFIX)},
        "save": {"filename": filename, "fresh_process_loads": len(exits), "confirmed_quit_statuses": [row["status"] for row in exits]},
        "starting_world": starting,
        "trace": trace,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Classic Save overwrite case")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-save-overwrite-", dir=args.artifacts))
    print(f"Private Classic Save overwrite artifacts: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = stock.MenuVision()
        close.callback(ocr.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, folder, case)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=initial,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if fingerprint() != initial:
        raise ProtocolError("original Classic Save overwrite recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
