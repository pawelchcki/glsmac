#!/usr/bin/env python3
"""Observe original Classic automatic saving and a fresh title-menu recovery."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_conquer_save_resume_original as save
from ui import classic_preferences_gamma_original as preferences
from ui import classic_stock_scenario_turn_original as turn
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-autosave.json"
LAUNCH = HERE / "observations/smac-gog-classic-stock-scenario.json"
stock, editor, paint = turn.stock, turn.editor, turn.paint
native, rng = save.first.native, save.first.rng
AUTOSAVE = "AUTOSAVE EACH TURN."


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint():
    checksum = hashlib.sha256(save.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, LAUNCH, stock.CASES, Path(stock.__file__),
                 Path(turn.__file__), Path(preferences.__file__), rng.HELPER):
        checksum.update(path.read_bytes())
    return checksum.hexdigest()


def world(driver):
    with ExitStack() as close:
        memory = native.ClassicMemory(driver)
        close.callback(memory.close)
        fields = (native.MAP_WIDTH, native.MAP_HEIGHT, native.BASE_COUNT, native.UNIT_COUNT, native.MAP_POINTER)
        width, height, base_count, unit_count, pointer = (memory.word(field) for field in fields)
        if (width, height, base_count) != (48, 48, 2) or unit_count not in (4, 5) or not pointer:
            raise ProtocolError("original Explore actor counts or map dimensions differ")

        def position(raw):
            x, y = struct.unpack_from("<hh", raw)
            return {"x": x, "y": y, "tile_offset_bytes": native.tile_offset(x, y, width, height)}

        def design_name(design):
            if not 0 <= design < 512:
                raise ProtocolError("original Explore unit design lies outside the verified table")
            label = memory.image(native.PROTOTYPE_TABLE + design * native.PROTOTYPE_STRIDE, 32)
            if not label[0]:
                return None
            try:
                return native.name(label)
            except ProtocolError as error:
                raise ProtocolError(f"original Explore design {design} has unreadable native text") from error

        units = []
        for slot in range(unit_count):
            row = memory.image(native.UNIT_TABLE + slot * native.UNIT_STRIDE, native.UNIT_STRIDE)
            owner, design, home = row[14], struct.unpack_from("<h", row, 10)[0], struct.unpack_from("<h", row, 46)[0]
            if not 0 <= owner <= 7 or not -1 <= home < base_count:
                raise ProtocolError("original Explore unit owner or home differs")
            units.append({"slot": slot, **position(row), "owner": owner, "design": design,
                          "name": design_name(design), "home_slot": home, "damage": row[16],
                          "order": row[17], "moves_spent": row[40]})

        bases = []
        for slot in range(base_count):
            row = memory.image(native.BASE_TABLE + slot * native.BASE_STRIDE, native.BASE_STRIDE)
            owner, population = row[4], row[6]
            minerals, waiting, project = (struct.unpack_from("<i", row, offset)[0] for offset in (64, 76, 80))
            if not 1 <= owner <= 7 or not 1 <= population <= 127 or not 0 <= waiting <= 8 or minerals < 0:
                raise ProtocolError("original Explore base population, stock, owner or queue differs")
            label = design_name(project) if project >= 0 else None
            bases.append({"slot": slot, **position(row), "owner": owner, "population": population,
                          "name": native.name(row[19:43]), "production": {"project": project,
                          "design_name": label, "minerals": minerals, "waiting_count": waiting},
                          "supported_unit_slots": [unit["slot"] for unit in units if unit["home_slot"] == slot]})
        if (width, height, base_count, unit_count, pointer) != tuple(memory.word(field) for field in fields):
            raise ProtocolError("original Explore world did not stay settled during the native read")
    players = [{"slot": slot, **{kind: [row["slot"] for row in actors if row["owner"] == slot]
                                 for kind, actors in (("bases", bases), ("units", units))}}
               for slot in range(1, 8)]
    return {"map_dimensions": [width, height], "bases": bases, "units": units, "players": players,
            "native_unit_slots": [unit["slot"] for unit in units if unit["owner"] == 0]}


def seed_turn(driver, receipt, value):
    before = world(driver)
    windows_python = Path(os.environ["SMAC_UI_WINDOWS_PYTHON_ROOT"]).resolve() / "pythonw.exe"
    subprocess.run([str(driver.wine), str(windows_python), rng.win_path(rng.HELPER), rng.win_path(receipt), str(value)],
                   env=driver.env, stdout=driver.log, stderr=driver.log, check=True, timeout=20)
    output = read_json(receipt)
    if output.get("seed") != value or output.get("readback") != {"crt": value, "game": value}:
        raise ProtocolError("original Explore turn seed did not read back")
    if world(driver) != before:
        raise ProtocolError("original Explore seed setup changed an observed actor before turn confirmation")
    return output["readback"]


def autosave_preference(image, ocr, checked):
    panel = preferences.preferences(image, ocr, "basic")
    if [item["checked"] for item in panel["rows"] if item["label"] == AUTOSAVE] != [checked]:
        raise VisionError("waiting for the original Autosave checkbox paint")
    return panel


def load_selector(image, ocr, step, filename):
    if step["folder"] == "saves":
        view = stock.picker(image, ocr, "load", ("..", "AUTO"), 0, None)
        if editor.BLUE in image.crop((375, 487, 665, 502)).getdata():
            raise VisionError("waiting for the original empty Load filename field")
        return {**view, "filename_field": {**view["filename_field"], "text": "", "selected": False}}
    label = filename.upper()
    row_area, field_area = (392, 220, 563, 231), (375, 487, 547, 501)
    for area in (row_area, field_area):
        # The rendered S in the selected extension is ambiguous at this scale.
        visible = paint.text(image, area, stock.NAVY, ocr, compact=True).replace(".5AV", ".SAV")
        if visible != label.replace(" ", ""):
            raise VisionError(f"original autosave filename reads {visible!r}")
    editor.selection(image, True, label, (646, 224))
    return {
        "frame": paint.bounds(image, (355, 152, 686, 548), {editor.OUTLINE}),
        "title": editor.label(image, ocr, (487, 166, 553, 188), "LOAD", stock.files.TEAL),
        "list_frame": paint.bounds(image, (364, 188, 678, 486), {stock.files.LIST_DARK}),
        "rows": [stock.list_row(image, ocr, 0, "..", False),
                 {"label": label, "selected": True,
                  "bounds": paint.bounds(image, (367, 216, 675, 234), editor.SELECTED),
                  "icon": paint.bounds(image, (370, 217, 389, 233), stock.files.ICONS),
                  "glyph_bounds": paint.bounds(image, row_area, {stock.NAVY})}],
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


def native_tutorial(image, ocr, step):
    lines = stock.rows_of_text(image, (20, 672, 700, 716))
    if len(lines) != 2:
        raise VisionError("waiting for both native life tutorial lines")
    first, second = (paint.text(image, row, editor.BLUE, ocr) for row in lines)
    if not first.startswith("MIND WORMS,") or not second.startswith("SQUARES. MIND WORMS"):
        raise VisionError("waiting for the original Mind Worm tutorial")
    area = (290, 585, 570, 603)
    notice = "GOVERNOR OF SPARTA COMMAND BUILDS COLONY POD."
    # The tutorial pointer crosses one letter in the notice.
    visible = paint.text(image, area, turn.hud.TEAL_TEXT, ocr)
    if visible not in (notice, notice.replace("SPARTA", "SPERTA")):
        raise VisionError("waiting for the production notice behind the original tutorial pointer")
    return {
        "campaign": turn.campaign(image, ocr, step["year"], step["energy"]),
        "production_notice": {"label": notice, "bounds": paint.bounds(image, area, {turn.hud.TEAL_TEXT})},
        "tutorial": {
            "topic": "Mind Worms",
            "text_frame": paint.bounds(image, (16, 667, 694, 721), {editor.OUTLINE}),
            "line_bounds": [paint.bounds(image, row, {editor.BLUE}) for row in lines],
            "close": editor.button(image, ocr, (20, 723, 689, 748), (328, 726, 378, 742), "CLOSE"),
            "map_pointer_bounds": paint.bounds(image, (347, 245, 537, 651), {(116, 192, 160)}),
            "actor_flag_bounds": paint.bounds(image, (493, 222, 524, 260), {(255, 0, 0)}),
        },
    }


def observe(image, ocr, menus, step, filename):
    view = step["view"]
    if view == "preferences":
        return autosave_preference(image, ocr, step["enabled"])
    if view == "map":
        if sum(image.getpixel((x, 151)) == turn.paint.FRAME for x in range(200, 855)) > 300:
            raise VisionError("waiting for original Preferences to close")
        return turn.map_frame(image, ocr, menus, step["year"], step["energy"], step.get("built", False))
    if view == "native-tutorial":
        return native_tutorial(image, ocr, step)
    if view == "turn-warning":
        return turn.turn_warning(image, ocr, step["yes"])
    if view == "quit":
        return save.quit_panel(image, ocr, step["choice"])
    if view == "load":
        return load_selector(image, ocr, step, filename)
    raise ProtocolError(f"uncaptured original autosave view {view!r}")


def validate_route(trace):
    points = {point["id"]: point for point in trace}
    initial, filed, bypassed, recovered = (points[identity]["world"] for identity in
                                           ("opening-map", "auto-written", "turn-with-autosave-off", "autosave-loaded"))
    if filed != recovered:
        raise ProtocolError("fresh original title Load did not restore the measured autosaved world")
    if [len(world["units"]) for world in (initial, filed, bypassed)] != [4, 4, 5]:
        raise ProtocolError("original Explore actor counts differ from the observed turn milestones")
    for world in (initial, filed, bypassed):
        if [row["slot"] for row in world["players"]] != list(range(1, 8)):
            raise ProtocolError("original Explore all-player census is incomplete")
    city, = [base for base in filed["bases"] if base["name"] == "Sparta Command"]
    later, = [base for base in bypassed["bases"] if base["name"] == city["name"]]
    pod, = [unit for unit in bypassed["units"] if unit["name"] == "Colony Pod"]
    if city["population"] != 2 or later["population"] != 1 or pod["home_slot"] != later["slot"]:
        raise ProtocolError("original Explore later turn did not yield the observed Sparta Command Colony Pod")
    if (pod["x"], pod["y"], pod["owner"]) != (later["x"], later["y"], later["owner"]):
        raise ProtocolError("original Explore later Colony Pod is not present at its home base")
    current = initial
    for point in trace:
        if point["id"] in ("auto-written", "disabled-year-native-tutorial", "autosave-loaded"):
            current = point["world"]
        if "world" in point and point["world"] != current:
            raise ProtocolError(f"original Explore world changed outside a turn or loaded boundary at {point['id']}")


def capture(driver, ocr, menus, folder, case):
    spec = case["input"]
    game = driver.executable.parent
    directory = game / "saves"
    auto = directory / "auto" / spec["filename"]
    if auto.is_file():
        raise ProtocolError("original autoload fixture was present before launch")
    suite = read_json(stock.CASES)
    previous = validate_observations(read_json(LAUNCH), suite)[spec["launch_case"]]
    launch_case, = suite["cases"]
    launch = stock.capture(driver, ocr, menus, folder, launch_case["input"])
    if canonical(launch) != canonical(previous):
        raise ProtocolError("original Explore autosave route differs from its frozen launcher")

    trace, receipt, exit_receipt = [], None, None
    for step in spec["steps"]:
        identity, view = step["id"], step["view"]
        seeded = None
        if step.get("seed_before"):
            seeded = seed_turn(driver, folder / f"{identity}-seed.json", spec["turn_seed"])
        save.first.press(driver, step["actions"])
        if step.get("restart"):
            previous_process = driver.process
            status = previous_process.wait(timeout=45)
            driver.start()
            if previous_process.pid == driver.process.pid or status != 1:
                raise ProtocolError("original autosave recovery did not launch a new original process")
            exit_receipt = {"status": status, "old_pid": previous_process.pid, "new_pid": driver.process.pid}

        frame = folder / f"{identity}.png"
        if view == "title":
            locations = stock.classic.settled(driver, ocr, frame, stock.classic.MAIN_CENTERS, "START GAME", 0)
        else:
            locations = stock.landing.settled(driver, ocr, frame, lambda image: observe(image, ocr, menus, step, spec["filename"]))
        if step.get("creates"):
            if receipt or not auto.is_file() or not auto.stat().st_size:
                raise ProtocolError("original confirmed turn did not write a nonempty autosave")
            receipt = {"size": auto.stat().st_size, "sha256": digest(auto)}
            shutil.copyfile(auto, folder / "private-automatic.sav")
        files = sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file())
        if files != ([auto.relative_to(directory).as_posix()] if receipt else []):
            raise ProtocolError(f"unexpected original save directory contents at {identity}")
        if receipt and digest(auto) != receipt["sha256"]:
            raise ProtocolError(f"original autosave changed unexpectedly at {identity}")
        point = {"id": identity, "view": view, "locations": locations, "saved_paths": files}
        if seeded is not None:
            point["seed_readback"] = seeded
        if view not in ("title", "load"):
            point["world"] = world(driver)
        trace.append(point)
        (folder / "autosave-progress.json").write_text(json.dumps(trace, indent=2) + "\n")

    if not receipt or not exit_receipt:
        raise ProtocolError("original autosave case lacked either the written file or fresh Load")
    (folder / "private-autosave-receipt.json").write_text(
        json.dumps({"save": receipt, "quit": exit_receipt}, indent=2) + "\n")
    validate_route(trace)
    return {"size": spec["viewport"], "space": stock.spatial.VIEWPORT_SPACE,
            "launch": {"case": spec["launch_case"], "checkpoints": len(launch["trace"]),
                       "observation_sha256": digest(LAUNCH)},
            "save": {"filename": spec["filename"], "confirmed_quit_status": exit_receipt["status"],
                     "fresh_load": True, "bytes_retained": True},
            "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Classic autosave case")
    case, = request["cases"]
    checksum = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-autosave-", dir=args.artifacts))
    print(f"Private Classic autosave capture: {folder}", file=sys.stderr, flush=True)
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
        raise ProtocolError("original Classic autosave adapter changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
