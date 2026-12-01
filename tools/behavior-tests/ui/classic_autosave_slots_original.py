#!/usr/bin/env python3
"""Observe Classic Alpha Centauri's consecutive automatic save slots and Loads."""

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
from ui import classic_autosave_original as prior
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-autosave-slots.json"
FIRST_SAVE = HERE / "observations/smac-gog-classic-autosave.json"
stock, editor, paint = prior.stock, prior.editor, prior.paint


def fingerprint():
    checksum = hashlib.sha256(prior.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, FIRST_SAVE):
        checksum.update(path.read_bytes())
    return checksum.hexdigest()


def read_filename(image, ocr, area, ink, filename):
    # At this scale the original paint for S in the extension can read as 5.
    visible = paint.text(image, area, ink, ocr, compact=True).replace(".5AV", ".SAV")
    if visible != filename.upper().replace(" ", ""):
        raise VisionError(f"original autosave slot renders {visible!r} rather than {filename!r}")


def slot_selector(image, ocr, selected, filenames):
    rows = [stock.list_row(image, ocr, 0, "..", False)]
    for index, filename in enumerate(filenames, 1):
        top = 194 + 22 * index
        focused = editor.selection(image, index == selected, filename, (646, top + 8))
        ink = stock.NAVY if focused else editor.BLUE
        area = (392, top + 4, 563, top + 15)
        read_filename(image, ocr, area, ink, filename)
        icon = paint.bounds(image, (370, top + 1, 389, top + 17), stock.files.ICONS)
        glyph = paint.bounds(image, area, {ink})
        bounds = (paint.bounds(image, (367, top, 675, top + 18), editor.SELECTED)
                  if focused else paint.union([icon, glyph]))
        rows.append({"label": filename, "selected": focused, "bounds": bounds,
                     "icon": icon, "glyph_bounds": glyph})
    filename = filenames[selected - 1]
    read_filename(image, ocr, (375, 487, 547, 501), stock.NAVY, filename)
    return {
        "frame": paint.bounds(image, (355, 152, 686, 548), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (487, 166, 553, 188), "LOAD", stock.files.TEAL),
        "list_frame": paint.bounds(image, (364, 188, 678, 486), {stock.files.LIST_DARK}),
        "rows": rows,
        "filename_field": {
            "bounds": paint.bounds(image, (368, 481, 674, 508), {editor.BLUE}),
            "selection": paint.bounds(image, (375, 488, 548, 501), {editor.BLUE}),
            "glyph_bounds": paint.bounds(image, (375, 489, 546, 500), {stock.NAVY}),
            "text": filename,
            "selected": True,
        },
        "ok": editor.button(image, ocr, (371, 510, 520, 534), (424, 513, 465, 531), "OK"),
        "cancel": editor.button(image, ocr, (521, 510, 671, 534), (549, 513, 642, 531), "CANCEL"),
    }


def recovered_tutorial(image, ocr, step):
    lines = stock.rows_of_text(image, (20, 672, 700, 716))
    if len(lines) != 2 or not paint.text(image, lines[0], editor.BLUE, ocr).startswith("MIND WORMS,"):
        raise VisionError("waiting for the original recovered Mind Worm tutorial")
    notice_area = (290, 585, 570, 603)
    if prior.turn.hud.TEAL_TEXT in image.crop(notice_area).getdata():
        raise VisionError("waiting for the fresh Load's empty production-notice area")
    return {
        "campaign": prior.turn.campaign(image, ocr, step["year"], step["energy"]),
        "production_notice_visible": False,
        "tutorial": {
            "topic": "Mind Worms",
            "text_frame": paint.bounds(image, (16, 667, 694, 721), {editor.OUTLINE}),
            "line_bounds": [paint.bounds(image, row, {editor.BLUE}) for row in lines],
            "close": editor.button(image, ocr, (20, 723, 689, 748), (328, 726, 378, 742), "CLOSE"),
            "map_pointer_bounds": paint.bounds(image, (347, 325, 537, 651), {(116, 192, 160)}),
            "actor_flag_bounds": paint.bounds(image, (493, 317, 524, 360), {(255, 0, 0)}),
        },
    }


def observe(image, ocr, menus, step, filenames):
    if step["view"] == "load-slots":
        return slot_selector(image, ocr, step["selected"], filenames)
    if step["view"] == "recovered-tutorial":
        return recovered_tutorial(image, ocr, step)
    return prior.observe(image, ocr, menus, step, filenames[0])


def validate_route(trace):
    points = {point["id"]: point for point in trace}
    expected = points["opening-map"]["world"]
    first = points["auto-written"]["world"]
    second = points["second-autosave-written"]["world"]
    if [len(world["units"]) for world in (expected, first, second)] != [4, 4, 5]:
        raise ProtocolError("original Explore consecutive saves did not bracket the Colony Pod birth")
    if first == second or first != points["older-slot-loaded"]["world"] or second != points["newest-slot-loaded"]["world"]:
        raise ProtocolError("original title Loads did not restore both independently saved worlds")
    at_boundary = {
        "auto-written": first,
        "second-autosave-written": second,
        "newest-slot-loaded-tutorial": second,
        "older-slot-loaded": first,
    }
    for point in trace:
        expected = at_boundary.get(point["id"], expected)
        if "world" in point and point["world"] != expected:
            raise ProtocolError(f"original Explore world changed outside a saved or loaded boundary at {point['id']}")


def capture(driver, ocr, menus, folder, case):
    spec = case["input"]
    filenames = spec["filenames"]
    root = driver.executable.parent / "saves"
    auto_paths = [root / "auto" / filename for filename in filenames]
    if any(path.exists() for path in auto_paths):
        raise ProtocolError("expected an empty starting original autosave fixture")
    launch_suite = read_json(stock.CASES)
    expected_launch = validate_observations(read_json(prior.LAUNCH), launch_suite)[spec["launch_case"]]
    original_launch_case, = launch_suite["cases"]
    launch = stock.capture(driver, ocr, menus, folder, original_launch_case["input"])
    if canonical(launch) != canonical(expected_launch):
        raise ProtocolError("original autosave progression did not match the frozen Explore launch")

    previous_suite = read_json(prior.CASES)
    previous = validate_observations(read_json(FIRST_SAVE), previous_suite)[spec["first_save_case"]]
    prefix = previous["trace"][:spec["first_save_checkpoints"]]
    trace, receipts, years_by_slot, exits = [], {}, {}, []
    for index, step in enumerate(spec["steps"]):
        identity, view = step["id"], step["view"]
        seed = None
        if step.get("seed_before"):
            seed = prior.seed_turn(driver, folder / f"{identity}-seed.json", spec["turn_seed"])
        prior.save.first.press(driver, step["actions"])
        if step.get("restart"):
            process = driver.process
            status = process.wait(timeout=45)
            driver.start()
            if process.pid == driver.process.pid or status != 1:
                raise ProtocolError("original autosave slot Load did not use a fresh process")
            exits.append({"status": status, "old_pid": process.pid, "new_pid": driver.process.pid})

        frame = folder / f"{identity}.png"
        if view == "title":
            locations = stock.classic.settled(driver, ocr, frame, stock.classic.MAIN_CENTERS, "START GAME", 0)
        else:
            locations = stock.landing.settled(driver, ocr, frame, lambda image: observe(image, ocr, menus, step, filenames))
        if year := step.get("writes_year"):
            newest, older = auto_paths
            if year in receipts or not newest.is_file() or not newest.stat().st_size:
                raise ProtocolError(f"original turn did not write a new slot 1 at {identity}")
            payload = newest.read_bytes()
            checksum = hashlib.sha256(payload).hexdigest()
            if years_by_slot:
                previous_year = years_by_slot[newest]
                previous_copy = folder / f"private-autosave-{previous_year}.sav"
                if older.read_bytes() != previous_copy.read_bytes():
                    raise ProtocolError("original rotation did not retain the prior bytes in slot 2")
                if checksum == receipts[previous_year]["sha256"]:
                    raise ProtocolError("original rotation did not replace slot 1 with a new saved state")
                years_by_slot[older] = previous_year
            years_by_slot[newest] = year
            receipts[year] = {"size": len(payload), "sha256": checksum}
            shutil.copyfile(newest, folder / f"private-autosave-{year}.sav")
        observed_files = {path for path in root.rglob("*") if path.is_file()}
        if observed_files != set(years_by_slot):
            raise ProtocolError(f"unexpected original autosave directory inventory at {identity}")
        for path, year in years_by_slot.items():
            if prior.digest(path) != receipts[year]["sha256"]:
                raise ProtocolError(f"original autosave chronology changed unexpectedly at {identity}")

        point = {"id": identity, "view": view, "locations": locations,
                 "saved_paths": sorted(path.relative_to(root).as_posix() for path in observed_files)}
        if seed is not None:
            point["seed_readback"] = seed
        if view not in ("title", "load", "load-slots"):
            point["world"] = prior.world(driver)
        if index < len(prefix) and canonical(point) != canonical(prefix[index]):
            raise ProtocolError(f"original autosave progression differs from the frozen initial save at {identity}")
        point["slot_years"] = [years_by_slot.get(path) for path in auto_paths]
        trace.append(point)
        (folder / "autosave-slots-progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    if len(receipts) != 2 or len(exits) != 2:
        raise ProtocolError("original did not rotate and freshly load both measured autosave slots")
    (folder / "private-slot-receipts.json").write_text(json.dumps({
        "files_by_year": receipts, "quits": exits,
    }, indent=2) + "\n")
    validate_route(trace)
    return {
        "size": spec["viewport"], "space": stock.spatial.VIEWPORT_SPACE,
        "launch": {"case": spec["launch_case"], "checkpoints": len(launch["trace"]),
                   "observation_sha256": prior.digest(prior.LAUNCH)},
        "first_save": {"case": spec["first_save_case"], "checkpoints": len(prefix),
                       "observation_sha256": prior.digest(FIRST_SAVE)},
        "autosaves": {"filenames": filenames, "fresh_loads": len(exits), "older_bytes_retained": True,
                      "confirmed_quit_statuses": [row["status"] for row in exits]},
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
        raise ProtocolError("expected the declared original Classic autosave slots case")
    case, = request["cases"]
    checksum = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-autosave-slots-", dir=args.artifacts))
    print(f"Private Classic autosave slot capture: {folder}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        ocr = stock.MenuVision()
        close.callback(ocr.close)
        menus = editor.menus.glyphs.IngameMenuVision()
        close.callback(menus.close)
        driver = stock.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        output = capture(driver, ocr, menus, folder, case)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=checksum,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if fingerprint() != checksum:
        raise ProtocolError("original Classic autosave slots adapter changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
