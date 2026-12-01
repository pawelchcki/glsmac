#!/usr/bin/env python3
"""Observe classic original Save opening in the original Alien Crossfire."""

import argparse
from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import ai_production_original as layout
from state_trace import rendered_world_original as world_layout
from ui import classic_conquer_save_resume_original as classic
from ui import classic_save_overwrite_original as launch
from ui import drivers, title_credits_original as title
from ui.faction_setup_native import NativeMemory
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-to-crossfire-load.json"
SOURCE_SAVE = HERE / "observations/smac-gog-classic-conquer-save-resume.json"
first, stock = classic.first, classic.stock
TURN, HUMAN_MASK = 0x009A64D4, 0x009A64E8
MAP_WIDTH, MAP_HEIGHT = 0x00949870, 0x00949874
BASE_COUNT, UNIT_COUNT = 0x009A64CC, 0x009A64C8
PROTOTYPES, PROTOTYPE_STRIDE = 0x009AB868, 52
SPARTAN_LABEL = (232, 84, 84)


def fingerprint():
    digest = hashlib.sha256(launch.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, SOURCE_SAVE, Path(drivers.__file__), Path(title.__file__),
                 Path(world_layout.__file__), Path(layout.__file__),
                 Path(sys.modules[NativeMemory.__module__].__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def native_header(memory):
    return [memory.image_word(address) for address in (TURN, MAP_WIDTH, MAP_HEIGHT, BASE_COUNT, UNIT_COUNT)]


def load_world(driver):
    with ExitStack() as close:
        memory = NativeMemory(driver)
        close.callback(memory.close)
        turn, width, height, base_count, unit_count = native_header(memory)
        human = memory.read(memory.address(HUMAN_MASK), 1)[0]
        if (turn, width, height, base_count, unit_count, human) != (69, 48, 48, 6, 9, 1 << 5):
            raise ProtocolError("unexpected Alien Crossfire Conquer date, dimensions, roster or actor counts")

        def unpack_position(row):
            x, y = struct.unpack_from("<hh", row)
            return {"x": x, "y": y, "tile_offset_bytes": first.native.tile_offset(x, y, width, height)}

        def prototype_name(slot):
            if not 0 <= slot < 512:
                raise ProtocolError("Alien Crossfire Conquer design slot is outside the verified table")
            return memory.text(memory.address(PROTOTYPES + PROTOTYPE_STRIDE * slot)) or None

        units = []
        for slot in range(unit_count):
            row = memory.read(memory.address(layout.UNIT_TABLE + layout.UNIT_STRIDE * slot), layout.UNIT_STRIDE)
            owner, design, home = row[14], first.scalar(row, 10, "<h"), first.scalar(row, layout.HOME_BASE_OFFSET, "<h")
            if not 0 <= owner <= 7 or not -1 <= home < base_count:
                raise ProtocolError("Alien Crossfire Conquer unit owner or home slot differs")
            units.append({"slot": slot, **unpack_position(row), "owner": owner, "prototype_name": prototype_name(design),
                          "design": design, "home_slot": home, "damage": row[16], "order": row[17],
                          "moves_spent": row[40]})

        bases = []
        for slot in range(base_count):
            address = memory.address(layout.BASE_TABLE + layout.BASE_STRIDE * slot)
            row = memory.read(address, layout.BASE_STRIDE)
            owner, population = row[4], row[6]
            waiting, project, minerals = (first.scalar(row, offset) for offset in (76, 80, layout.MINERAL_STORE_OFFSET))
            if not 1 <= owner <= 7 or not 1 <= population <= 127 or not 0 <= waiting <= 8 or minerals < 0:
                raise ProtocolError("Alien Crossfire Conquer city owner, population or stock differs")
            bases.append({"slot": slot, **unpack_position(row),
                          "name": memory.text(address + world_layout.BASE_NAME_OFFSET), "owner": owner,
                          "population": population, "project": project, "minerals": minerals, "waiting_count": waiting,
                          "project_name": prototype_name(project) if project >= 0 else None,
                          "supported_unit_slots": [unit["slot"] for unit in units if unit["home_slot"] == slot]})
        if native_header(memory) != [turn, width, height, base_count, unit_count]:
            raise ProtocolError("Alien Crossfire Conquer native world did not stay settled")
    players = [{"slot": slot, "base_slots": [base["slot"] for base in bases if base["owner"] == slot],
                "unit_slots": [unit["slot"] for unit in units if unit["owner"] == slot]}
               for slot in range(1, 8)]
    return {"native_turn": turn, "human_slots": [slot for slot in range(1, 8) if human & (1 << slot)],
            "map_dimensions": [width, height], "bases": bases, "units": units, "players": players,
            "native_unit_slots": [unit["slot"] for unit in units if unit["owner"] == 0]}


def map_pose(image, ocr, spent):
    if spent:
        return classic.map_pose(image, ocr, "spent")
    return {
        "campaign": first.viewport(image, ocr),
        "tile": classic.scenario.selected_tile(image, ocr, [28, 22]),
        "unit": first.label(image, ocr, (23, 637, 122, 654), "UNITY ROVER", ink=classic.GREEN),
        "home": first.label(image, ocr, (10, 679, 130, 696), "BUNKER 118", ink=classic.GREEN),
        "moves": first.label(image, ocr, (11, 695, 105, 711), "MOVES: 1", "MOVES:1", ink=classic.GREEN),
        "orders": first.label(image, ocr, (11, 709, 121, 725), "NO ORDERS", ink=classic.GREEN),
        "stack": {"frame": classic.hq.bounds(image, (139, 701, 767, 760), {classic.hud.GREEN_OUTLINE}),
                  "stats": first.label(image, ocr, (152, 740, 195, 758), "1-1-2", ink=first.facility.prior.STATS)},
        "base_marker": {
            "caption": first.label(image, ocr, (589, 274, 661, 292), "BUNKER 118", ink={SPARTAN_LABEL}),
            "project": first.label(image, ocr, (566, 289, 682, 306), "(GOV: SCOUT PATROL)", ink={SPARTAN_LABEL}),
        },
    }


def source_capture(args, ocr, folder, spec):
    source_suite = read_json(classic.CASES)
    source_case, = source_suite["cases"]
    old = validate_observations(read_json(SOURCE_SAVE), source_suite)[spec["source_case"]]
    source_spec = source_case["input"]
    filename = source_spec["save"]
    with ExitStack() as close:
        driver = stock.classic.ClassicDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        source_path = driver.executable.parent / "saves" / filename
        if source_path.exists():
            raise ProtocolError("expected no pre-existing Classic transfer save")
        count = launch.launch(driver, ocr, folder, source_spec)
        trace = []
        for step in source_spec["steps"][:spec["source_checkpoints"]]:
            identity = step["id"]
            classic.press(driver, step["actions"], filename)
            paint = stock.landing.settled(driver, ocr, folder / f"{identity}.png",
                                          lambda image: classic.observe(image, ocr, step, filename))
            trace.append({"id": identity, "view": step["view"], "locations": paint, "world": classic.scenario.state(driver)})
        if canonical(trace) != canonical(old["trace"][:spec["source_checkpoints"]]):
            raise ProtocolError("Classic transfer save differs from its frozen source checkpoints")
        if not source_path.is_file() or not source_path.stat().st_size:
            raise ProtocolError("original Classic transfer route never wrote a save")
        stored = folder / filename
        shutil.copyfile(source_path, stored)
        if launch.digest(source_path) != launch.digest(stored):
            raise ProtocolError("private original Classic save copy changed")
        metadata = dict(driver.metadata)
    return stored, trace, count, metadata


def transfer_to_original(args, ocr, folder, spec, saved):
    with ExitStack() as close:
        with Path(os.environ.get("GLSMAC_CONTEXT_BOOTSTRAP_LOCK", folder / "wine-bootstrap.lock")).open("a+b") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            driver = drivers.OriginalDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        target = driver.work / "game" / "saves" / saved.name
        target.parent.mkdir(exist_ok=True)
        if target.exists():
            raise ProtocolError("private Alien Crossfire transfer path is already occupied")
        shutil.copyfile(saved, target)
        checksum = launch.digest(saved)
        driver.reset()
        trace = []
        for step in spec["target_steps"]:
            identity, view = step["id"], step["view"]
            first.press(driver, step["actions"])
            frame = folder / f"{identity}.png"
            point = {"id": identity, "view": view}
            if view == "title":
                observation, _ = title.title(driver, ocr, frame, step["focus"])
                point.update(observation)
            else:
                read = ((lambda image: classic.load_selector(image, ocr, saved.name)) if view == "load"
                        else (lambda image: map_pose(image, ocr, step.get("spent", False))))
                point["locations"] = stock.landing.settled(driver, ocr, frame, read)
            if view == "map":
                point["world"] = load_world(driver)
            else:
                memory = NativeMemory(driver)
                try:
                    header = native_header(memory)
                    # Title states before Load may retain no world. Read only the counters.
                    if header != [0, 0, 0, 0, 0]:
                        raise ProtocolError("Alien Crossfire mounted a world before Load confirmation")
                    point["native_header"] = header
                finally:
                    memory.close()
            if launch.digest(target) != checksum:
                raise ProtocolError(f"Alien Crossfire rewrote the transferred original save at {identity}")
            trace.append(point)
            (folder / "crossfire-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        metadata = dict(driver.metadata)
    return trace, metadata


def validate_route(source, trace):
    points = {point["id"]: point for point in trace}
    loaded, moved = (points[key]["world"] for key in ("crossfire-loaded", "rover-moved-after-crossfire-load"))
    common = {key: source[key] for key in ("map_dimensions", "bases", "units", "players", "native_unit_slots")}
    if common != {key: loaded[key] for key in common}:
        raise ProtocolError("Alien Crossfire did not restore the observed native Classic actor state")
    rover = loaded["units"][2]
    moved_rover = moved["units"][2]
    expected = {**rover, "x": 26, "moves_spent": 9, "tile_offset_bytes": first.native.tile_offset(26, 22, 48, 48)}
    if (rover["x"], rover["y"], rover["moves_spent"]) != (28, 22, 3) or moved_rover != expected:
        raise ProtocolError("Alien Crossfire did not reproduce the original resumed Rover move")
    unchanged = {**moved, "units": [*moved["units"][:2], rover, *moved["units"][3:]]}
    if unchanged != loaded:
        raise ProtocolError("the resumed Alien Crossfire movement affected another measured actor")
    if points["crossfire-load-selected"]["locations"] != points["crossfire-load-reopened"]["locations"]:
        raise ProtocolError("Alien Crossfire Load Cancel did not preserve the original selected save")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original cross-edition Classic save case")
    case, = request["cases"]
    spec = case["input"]
    checksum = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="classic-to-crossfire-load-", dir=args.artifacts))
    print(f"Private cross-edition original save capture: {folder}", file=sys.stderr, flush=True)
    source_folder, target_folder = folder / "classic", folder / "crossfire"
    source_folder.mkdir()
    target_folder.mkdir()
    with ExitStack() as close:
        ocr = stock.MenuVision()
        close.callback(ocr.close)
        stored, source_trace, launch_count, source_metadata = source_capture(args, ocr, source_folder, spec)
        trace, target_metadata = transfer_to_original(args, ocr, target_folder, spec, stored)
        metadata = dict(target_metadata, contract=case["algorithm"], adapter_sha256=checksum,
                        ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)
    if fingerprint() != checksum:
        raise ProtocolError("cross-edition save observer changed during capture")
    validate_route(source_trace[-1]["world"], trace)
    output = {
        "size": spec["viewport"], "space": stock.spatial.VIEWPORT_SPACE,
        "source": {"case": spec["source_case"], "launch_checkpoints": launch_count,
                   "save_checkpoints": len(source_trace), "executable_sha256": source_metadata["executable_sha256"],
                   "observation_sha256": launch.digest(SOURCE_SAVE), "saved_state": source_trace[-1]},
        "result": {"filename": stored.name, "accepted": True, "byte_identical_transfer_and_load": True},
        "trace": trace,
    }
    (folder / "private-transfer-receipt.json").write_text(
        json.dumps({"size": stored.stat().st_size, "sha256": launch.digest(stored)}, indent=2) + "\n")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
