#!/usr/bin/env python3
"""Observe the original Classic Play-by-Email turn file across two local game copies."""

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
from ui import classic_conquer_capture_original as input_ui
from ui import classic_conquer_save_resume_original as file_ui
from ui import classic_hotseat_dogpile_round_original as dogpile
from ui import classic_hotseat_dogpile_world_original as native
from ui import classic_hotseat_save_resume_original as persistence
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-pbem-transfer.json"
SETUP_EVIDENCE = dogpile.PRIOR
ROUND_EVIDENCE = HERE / "observations/smac-gog-classic-hotseat-dogpile-round.json"
stock, classic, hotseat, editor = dogpile.stock, dogpile.classic, dogpile.hotseat, dogpile.editor
paint, landing = dogpile.paint, dogpile.landing


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint():
    checksum = hashlib.sha256(persistence.fingerprint().encode("ascii") + input_ui.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, SETUP_EVIDENCE, ROUND_EVIDENCE, dogpile.setup.CASES,
                 dogpile.CASES, Path(dogpile.setup.__file__), Path(dogpile.__file__), Path(native.__file__),
                 Path(file_ui.__file__)):
        checksum.update(path.read_bytes())
    return checksum.hexdigest()


def actor_state(driver):
    with ExitStack() as close:
        memory = native.ClassicMemory(driver)
        close.callback(memory.close)
        observed = native.read_locations(memory)
        for unit in observed["units"]:
            address = native.UNIT_TABLE + native.UNIT_STRIDE * unit["native_slot"] + 46
            home = input_ui.scalar(memory.image(address, 2), 0, "<h")
            if not -1 <= home < len(observed["bases"]):
                raise ProtocolError("original Dogpile PBEM unit home is outside the measured base table")
            unit["home_slot"] = home
    if (len(observed["bases"]), len(observed["units"])) != (21, 64):
        raise ProtocolError("original Dogpile PBEM actor census differs from its bounded fixture")
    map_record = observed["map"]
    return {"map_dimensions": [map_record["width"], map_record["height"]],
            **{key: observed[key] for key in ("players", "bases", "units", "neutral_unit_ids", "checks")}}


def root_save_selector(image, ocr):
    area = (366, 480, 440, 492)
    name = "SCENARIO.SAV"
    if paint.text(image, area, file_ui.NAVY, ocr, compact=True) != name:
        raise VisionError("waiting for the original Scenario.SAV default handoff filename")
    return {
        "frame": paint.outer_frame(image, (346, 153, 679, 548)),
        "title": editor.label(image, ocr, (479, 158, 548, 185), "SAVE", stock.files.TEAL),
        "list_frame": paint.bounds(image, (355, 180, 667, 477), {stock.files.LIST_DARK}),
        "entries": [file_ui.save_row(image, ocr, index, label, index == 0)
                    for index, label in enumerate(file_ui.ROOT_ROWS)],
        "filename": {
            "frame": paint.bounds(image, (361, 475, 663, 498), {editor.BLUE}),
            "text": name,
            "glyph_bounds": paint.bounds(image, area, {file_ui.NAVY}),
            "selected": True,
        },
        "ok": editor.button(image, ocr, (361, 500, 511, 528), (423, 507, 453, 521), "OK"),
        "cancel": editor.button(image, ocr, (511, 500, 663, 528), (552, 507, 626, 521), "CANCEL"),
        "scrollbar": {key: paint.bounds(image, box, file_ui.SCROLL) for key, box in (
            ("up", (682, 176, 705, 201)), ("thumb", (681, 200, 706, 224)), ("down", (681, 463, 706, 489)),
        )},
    }


def observe(image, ocr, step, filename):
    view = step["view"]
    if view == "hive-map":
        return dogpile.setup.active_hive_map(image, ocr)
    if view == "turn-warning":
        return dogpile.end_turn(image, ocr, step["yes"], 449)
    if view == "covered":
        return dogpile.covered_spartan(image, ocr)
    if view == "save":
        root = step["folder"] == "root"
        selector = (root_save_selector(image, ocr) if root else
                    file_ui.save_selector(image, ocr, "saves", step.get("named", False), filename))
        regions = [[0, 0, 1024, 153], [0, 154, 327, 507], [726 if root else 696, 154, 1024, 507]]
        return {**selector, **persistence.privacy(image, ocr, regions)}
    if view == "load":
        return persistence.path_selector(image, ocr, "load", False, filename)
    if view == "spartan-guide":
        return dogpile.spartan_guide(image, ocr)
    if view == "spartan-map":
        return {"campaign": dogpile.turns.campaign(image, ocr, 2251, 486),
                "unit": dogpile.selected_unit(image, ocr, True), "hud": hotseat.map_chrome(image, ocr, False)}
    if view in ("main", "transport", "hotseat-menu"):
        return hotseat.read_view(image, ocr, step)["paint"]
    raise ProtocolError(f"unknown original PBEM viewpoint {view!r}")


def validate_route(sender, recipient):
    source = {step["id"]: step for step in sender}
    target = {step["id"]: step for step in recipient}
    covered = source["sender-spartan-covered"]
    dismissed = source["sender-save-cancelled"]
    if covered["locations"] != dismissed["locations"]:
        raise ProtocolError("original PBEM Save Cancel did not restore the covered handoff")
    if source["sender-save-root"]["locations"] != source["sender-save-root-reopened"]["locations"]:
        raise ProtocolError("original PBEM Save did not restore the original file selector")
    world = covered["world"]
    active = target["recipient-spartan-map"]
    if any(point["world"] != world for point in (*sender, *recipient[:-1]) if "world" in point):
        raise ProtocolError("original PBEM transfer changed the covered native actor state")
    after = active["world"]
    if any(after[key] != value for key, value in world.items() if key != "units"):
        raise ProtocolError("opening the original PBEM turn changed the map or base roster")

    changes = []
    for before, current in zip(world["units"], after["units"], strict=True):
        if before == current:
            continue
        fields = ("raw_order", "raw_moves_spent")
        if before["owner"] != 5 or any(current[key] != value for key, value in before.items() if key not in fields):
            raise ProtocolError("opening the PBEM turn changed an unrelated native actor field")
        changes.append({"native_slot": before["native_slot"],
                        **{f"{key}_before": before[key] for key in fields},
                        **{f"{key}_after": current[key] for key in fields}})
    if [unit["native_slot"] for unit in changes] != [11, 33, 37]:
        raise ProtocolError("original PBEM Spartan turn start did not refresh the expected three units")

    selected = active["locations"]["unit"]
    speeder, = [unit for unit in after["units"] if (unit["owner"], unit["x"], unit["y"], unit["name"]) ==
                (5, *selected["tile_xy"], "Trained Chaos Speeder")]
    if speeder["home_slot"] < 0 or after["bases"][speeder["home_slot"]]["name"].upper() != selected["home"]["label"]:
        raise ProtocolError("original PBEM recipient's painted Speeder home did not match native readback")
    return changes


def step_input(driver, step, filename):
    if step.get("type_filename"):
        persistence.dispatch(driver, {"type": "filename"}, {"filename": filename})
    input_ui.press(driver, step["actions"])


def record_step(driver, ocr, folder, step, filename):
    step_input(driver, step, filename)
    identity = step["id"]
    picture = folder / f"{identity}.png"
    locations = landing.settled(driver, ocr, picture, lambda image: observe(image, ocr, step, filename))
    point = {"id": identity, "view": step["view"], "locations": locations}
    if step.get("world"):
        point["world"] = actor_state(driver)
    return point


def sender_capture(args, folder, ocr, spec):
    filename = spec["filename"]
    setup_suite = read_json(dogpile.setup.CASES)
    base, = setup_suite["cases"]
    expected_setup = validate_observations(read_json(SETUP_EVIDENCE), setup_suite)[spec["setup_case"]]
    round_suite = read_json(dogpile.CASES)
    expected_round = validate_observations(read_json(ROUND_EVIDENCE), round_suite)[spec["round_case"]]["trace"]
    expected_round = {step["id"]: step["locations"] for step in expected_round}
    with ExitStack() as close:
        driver = classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        file = driver.executable.parent / "saves" / filename
        if file.parent.exists() and any(row.is_file() for row in file.parent.rglob("*.SAV")):
            raise ProtocolError("original PBEM sender directory is not empty")
        prefix = dogpile.setup.capture(driver, ocr, folder, base["input"])
        if canonical(prefix) != canonical(expected_setup):
            raise ProtocolError("fresh PBEM sender does not match its frozen original Dogpile setup")
        trace = []
        for step in spec["sender_steps"]:
            if step.get("writes"):
                step_input(driver, step, filename)
                exit_status = driver.process.wait(timeout=45)
                if exit_status != 1 or not file.is_file() or not file.stat().st_size:
                    raise ProtocolError("original Save and Exit did not finalize the PBEM turn file")
                point = {"id": step["id"], "view": step["view"],
                         "save_receipt": {"file": filename, "original_exit_status": exit_status}}
            else:
                if file.exists():
                    raise ProtocolError("original PBEM turn file appeared before Save and Exit confirmed")
                point = record_step(driver, ocr, folder, step, filename)
            if prior := step.get("matches_round"):
                if canonical(point["locations"]) != canonical(expected_round[prior]):
                    raise ProtocolError(f"original PBEM sender differs from the verified Dogpile round at {prior}")
            trace.append(point)
            (folder / "sender-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        saved = folder / filename
        shutil.copyfile(file, saved)
        if file.read_bytes() != saved.read_bytes():
            raise ProtocolError("private copy changed the original PBEM turn file")
        setup = {"case": spec["setup_case"], "checkpoints": len(prefix["trace"]),
                 "scenario_sha256": prefix["scenario_sha256"], "observation_sha256": digest(SETUP_EVIDENCE)}
        identity = {"game_copy": driver.work, "prefix": driver.env["WINEPREFIX"], "pid": driver.process.pid}
    return saved, trace, setup, identity


def recipient_capture(args, folder, ocr, spec, saved, sender):
    with ExitStack() as close:
        driver = classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        destination = driver.executable.parent / "saves" / saved.name
        destination.parent.mkdir(exist_ok=True)
        if destination.exists() or any(row.is_file() for row in destination.parent.rglob("*.SAV")):
            raise ProtocolError("original PBEM recipient save directory is not empty")
        shutil.copyfile(saved, destination)
        payload = saved.read_bytes()
        driver.start()
        if driver.work == sender["game_copy"] or driver.env["WINEPREFIX"] == sender["prefix"] or driver.process.pid == sender["pid"]:
            raise ProtocolError("original PBEM recipient did not use a separate copy, prefix and process")
        trace = []
        for step in spec["recipient_steps"]:
            point = record_step(driver, ocr, folder, step, saved.name)
            if destination.read_bytes() != payload:
                raise ProtocolError(f"original PBEM recipient changed the transferred file at {point['id']}")
            trace.append(point)
            (folder / "recipient-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        metadata = dict(driver.metadata)
    return trace, metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Classic Play-by-Email transfer case")
    case, = request["cases"]
    spec = case["input"]
    checksum = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-pbem-transfer-", dir=args.artifacts))
    print(f"Private original Classic Play-by-Email transfer: {folder}", file=sys.stderr, flush=True)
    sender, recipient = folder / "sender", folder / "recipient"
    sender.mkdir()
    recipient.mkdir()
    with ExitStack() as close:
        ocr = dogpile.MenuVision()
        close.callback(ocr.close)
        saved, source, setup, source_identity = sender_capture(args, sender, ocr, spec)
        target, metadata = recipient_capture(args, recipient, ocr, spec, saved, source_identity)
        metadata.update(ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if fingerprint() != checksum:
        raise ProtocolError("original PBEM transfer recorder changed during capture")
    activation_changes = validate_route(source, target)
    output = {"size": spec["viewport"], "space": stock.spatial.VIEWPORT_SPACE,
              "setup": setup, "trace": [*source, *target], "activation_changes": activation_changes,
              "transfer": {"file": saved.name, "separate_game_copies": True, "byte_identical": True,
                           "sender_checkpoints": len(source), "recipient_checkpoints": len(target)}}
    (folder / "private-turn-file-receipt.json").write_text(
        json.dumps({"size": saved.stat().st_size, "sha256": digest(saved)}, indent=2) + "\n")
    write_response(dict(metadata, adapter_sha256=checksum, contract=case["algorithm"]),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
