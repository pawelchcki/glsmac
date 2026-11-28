#!/usr/bin/env python3
"""Record the original Probe Team menu, infiltration report and team loss."""

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import base_operations_locations_original as report, first_contact_original as first
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import former_work_sources as sources, workshop_production_original as production
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/probe-infiltration.json"
WINDOWS_HELPER = DIRECTORY / "probe_infiltration_win.py"
ORIGINAL = first.original
SPATIAL = first.spatial
COMBAT = first.combat
UNIT_ID = "unit:player:1:probe-team"
INFILTRATED = 0x1000
REPORT_INK = (104, 140, 196)
REPORT_VALUE = (88, 140, 44)
MISSIONS = ("INFILTRATE DATALINKS", "PROCURE RESEARCH DATA", "ACTIVATE SABOTAGE VIRUS", "DRAIN ENERGY RESERVES",
            "INCITE DRONE RIOTS", "ASSASSINATE PROMINENT RESEARCHERS")


def fingerprint():
    digest = hashlib.sha256(first.fingerprint().encode("ascii"))
    digest.update(report.fingerprint().encode("ascii"))
    for source in (Path(__file__), WINDOWS_HELPER, CASES, Path(sources.__file__), Path(production.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


class ProbeDriver(first.ContactDriver):
    def reset(self):
        game = self.work / "game"
        (game / "Alpha Centauri.Ini").write_text(
            "[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n"
            "[PREFERENCES]\nForceOldVoxelAlgorithm=1\n",
        )
        command = [str(self.wine), str(ORIGINAL.transport.runtime / "pythonw.exe")]
        command.extend(map(ORIGINAL.transport.winpath,
                           (WINDOWS_HELPER, game / "terranx.exe", self.events, self.arm, self.stop)))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def source_bonus(game, fixture):
    file, = [path for path in game.iterdir() if path.is_file() and path.name.lower() == "gaians.txt"]
    lines, rows = sources.block_rows(file.read_bytes(), fixture["faction"])
    index = rows[1]
    raw = lines[index]
    content = raw.rstrip("\r\n")
    if ";" in content or "UNIT" in {part.strip() for part in content.split(",")}:
        raise ProtocolError("Original Gaian faction source already defines a starting unit")
    lines[index] = f"{content.rstrip().rstrip(',')}, UNIT, {fixture['faction_starting_unit_id']}" + raw[len(content):]
    updated = "".join(lines).encode("latin1")
    file.write_bytes(updated)
    return hashlib.sha256(updated).hexdigest()


def stage_probe(driver, fixture):
    raw = ORIGINAL.native(driver)
    expected = deepcopy(raw)
    probe, = [unit for unit in expected["units"] if (unit["owner"], unit["prototype_id"]) == (1, 6)]
    previous_xy = [probe["x"], probe["y"]]
    target = fixture["staged_tile"]
    foreign, = [base for base in raw["bases"] if base["owner"] == 2]
    if (raw["turn"] != 1 or previous_xy != fixture["unstack_tile"] or probe["movement_spent"] != 3
            or [foreign["x"], foreign["y"]] != fixture["rival_base_tile"]
            or any([row["x"], row["y"]] == target for row in raw["bases"] + raw["units"])
            or any([row["x"], row["y"]] == previous_xy for row in raw["bases"] + raw["units"]
                   if row is not raw["units"][probe["runtime_id"]])):
        raise ProtocolError("Original Probe Team has not entered its declared standalone starting tile")
    diplomacy = first.live.native_diplomacy(driver)
    memory = ORIGINAL.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        array = memory.image_word(first.locations.MAP_TILE_POINTER)
        width = raw["map"]["width"] // 2
        stride = first.locations.MAP_RECORD_BYTES

        def tile(x, y):
            return array + stride * (width * y + x // 2)

        with Path(memory.file.name).open("r+b", buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    status = next(line for line in (process / "status").read_text().splitlines() if line.startswith("State:"))
                    if status.split()[1] == "T":
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError("Original Probe Team placement could not stop the private game process")

                def put(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writer.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError("Original Probe Team placement failed exact readback")

                start, destination = tile(*previous_xy), tile(*target)
                before, after = memory.read(start, stride), memory.read(destination, stride)
                start_items = struct.unpack_from("<I", before, 8)[0]
                target_items = struct.unpack_from("<I", after, 8)[0]
                if (start_items & 3 != 2 or target_items & 3 or after[0] >> 5 < 3 or after[4] & 2
                        or after[7] != 2 or before[2] & 15 != 1):
                    raise ProtocolError("Original Probe Team placement uses unexpected map cells")
                put(start + 8, struct.pack("<I", start_items & ~2))
                put(start + 2, bytes([(before[2] & 0xF0) | 15]))
                put(destination + 8, struct.pack("<I", target_items | 2))
                put(destination + 2, bytes([(after[2] & 0xF0) | 1]))
                address = memory.address(first.units.UNIT_TABLE + first.units.UNIT_STRIDE * probe["runtime_id"])
                put(address, struct.pack("<hh", *target))
                probe.update(x=target[0], y=target[1])
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    if ORIGINAL.native(driver) != expected or first.live.native_diplomacy(driver) != diplomacy:
        raise ProtocolError("Original Probe Team placement changed unrelated observed state")


def dark_control(vision, image, region, name):
    bounds = SPATIAL.measure_bounds(image, region, SPATIAL.CONTROL_FILL.__contains__)
    x, y, right, bottom = bounds
    label = report.text_geometry(image, vision.vision, (x + 4, y + 3, right - 4, bottom - 3), (0, 0, 0))
    if label["text"] != name:
        raise VisionError(f"Original Probe Team control {name} is unreadable")
    return {"label": name, "bounds": bounds, "glyph_bounds": label["bounds"]}


def mission_paint(vision, image):
    header = (403, 188, 625, 212)
    body = (380, 214, 825, 240)
    caption = COMBAT.setup.contrasted(vision.vision, image, header, dark=False)
    message = COMBAT.setup.contrasted(vision.vision, image, body, dark=False)
    if caption != "OPERATIONS DIRECTOR" or "LINKED TO THE HIVE NETWORK" not in message:
        raise VisionError("Original Probe Team mission choice has not appeared")
    choices = []
    for index, name in enumerate(MISSIONS):
        center = 357 + index * 22
        label = COMBAT.setup.contrasted(vision.vision, image, (184, center - 9, 480, center + 9), dark=True)
        bounds = COMBAT.locations.measure_filled_control(image, 180, 840, center, (center - 13, center + 13))
        selected = image.getpixel((818, center))[1] > 125
        if label != name or selected != (index == 0):
            raise VisionError("Original mission choice set or default highlight differs")
        choices.append({"label": label, "bounds": bounds, "selected": selected})
    return {"caption": COMBAT.glyph_element(image, "caption", caption, header, COMBAT.DIALOG_INK),
            "network": COMBAT.glyph_element(image, "message", "LINKED TO THE HIVE NETWORK", body, COMBAT.DIALOG_INK),
            "choices": choices,
            "controls": [dark_control(vision, image, bounds, label) for bounds, label in (
                ((180, 485, 509, 510), "OK"), ((511, 485, 841, 510), "CANCEL"),
            )]}


def intelligence_paint(vision, image, native):
    expected = (
        ("caption", "GAIAN INTELLIGENCE FILES", (401, 8, 623, 30), REPORT_INK),
        ("leader", "CHAIRMAN YANG OF THE HIVE", (345, 31, 575, 49), REPORT_INK),
        ("headquarters", "THE HIVE", (470, 132, 579, 145), REPORT_VALUE),
        ("energy_caption", "ENERGY RESERVES:", (348, 145, 488, 161), REPORT_INK),
        ("energy", str(native["relationships"]["player:2"]["energy"]), (479, 145, 548, 161), REPORT_VALUE),
        ("technology_row", "DOCTRINE: LOYALTY (*)", (12, 594, 219, 614), (16, 228, 0)),
        ("base_row", "THE HIVE", (788, 594, 985, 615), (16, 228, 0)),
    )
    rows = {}
    for identity, label, search, color in expected:
        visible = report.text_geometry(image, vision.vision, search, color)
        if visible["text"] != label:
            raise VisionError(f"Original intelligence report {identity} disagrees with the observed Hive information")
        rows[identity] = visible
    rows["controls"] = [dark_control(vision, image, bounds, label) for bounds, label in (
        ((262, 503, 512, 535), "DATALINKS"), ((512, 503, 767, 535), "CLOSE"),
    )]
    return rows


def loss_paint(vision, image):
    header = (403, 257, 619, 279)
    success, loss = (384, 285, 850, 309), (382, 313, 730, 335)
    texts = [COMBAT.setup.contrasted(vision.vision, image, area, dark=False) for area in (header, success, loss)]
    if texts[0] != "OPERATIONS DIRECTOR" or "MISSION SUCCESS" not in texts[1] or "TEAM HAS BEEN LOST" not in texts[2]:
        raise VisionError("Original mission-success and team-loss notice has not appeared")
    return {"caption": COMBAT.glyph_element(image, "caption", texts[0], header, COMBAT.DIALOG_INK),
            "success": COMBAT.glyph_element(image, "success", "MISSION SUCCESS", success, COMBAT.DIALOG_INK),
            "loss": COMBAT.glyph_element(image, "loss", "TEAM LOST", loss, COMBAT.DIALOG_INK),
            "controls": [dark_control(vision, image, (180, 418, 842, 445), "OK")]}


def probe_state(driver, raw, fixture):
    world = first.stock.colony_state(driver, raw)
    for unit in world["units"]:
        unit["id"] = f"unit:{unit['owner']}:{unit['prototype']}"
    if len({unit["id"] for unit in world["units"]}) != len(world["units"]):
        raise ProtocolError("Original mission cannot identify all units in the fixture")
    memory = ORIGINAL.NativeMemory(driver)
    try:
        selection = [memory.image_word(address, signed=True) for address in (production.MAP_MODE, production.MAP_SELECTION)]
        record = None
        alive = [unit for unit in world["units"] if unit["id"] == UNIT_ID]
        if alive:
            address = first.units.UNIT_TABLE + first.units.UNIT_STRIDE * alive[0]["native_slot"]
            raw = memory.read(memory.address(address), first.units.UNIT_STRIDE)
            record = {"native_morale": raw[36], "visibility_mask": raw[39], "probe_action": raw[44],
                      "probe_sabotage": raw[45], "home_native_slot": struct.unpack_from("<h", raw, 46)[0]}
    finally:
        memory.close()
    grid = first.locations.tiles_at_checkpoint(driver, world["map"])["tiles"]
    by_xy = {(tile[1], tile[2]): tile for tile in grid}
    tiles = []
    for role in ("starting_base_tile", "unstack_tile", "staged_tile", "rival_base_tile"):
        x, y = fixture[role]
        row = by_xy[x, y]
        tiles.append({"role": role, "x": x, "y": y, "visible_mask": row[6], "territory_owner": row[7],
                      "occupant": row[8], "base_present": bool(row[9] & 1), "vehicle_present": bool(row[9] & 2)})
    return world, {"map_mode": selection[0], "selected_native_slot": selection[1], "probe": record, "tiles": tiles}


def observe(driver, vision, frame, action, fixture):
    previous, failure = None, None
    phase = action["args"]["view"]
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = first.live.native_diplomacy(driver)
        try:
            if native["modal"] != int(phase != "map") or native["session"]:
                raise VisionError("Original Probe Team popup phase has not settled")
            raw = ORIGINAL.native(driver)
            if raw["turn"] != 1:
                raise ProtocolError("Original Probe Team case advanced the year")
            world, selection = probe_state(driver, raw, fixture)
            if selection["map_mode"] != 1 or selection["selected_native_slot"] != action["args"]["selection"]:
                raise VisionError("Original Probe Team map selection has not settled")
            with vision.Image.open(frame) as png:
                image = png.convert("RGB")
            if image.size != (1024, 768):
                raise ProtocolError("Original Probe Team requires a 1024×768 viewport")
            if phase == "mission":
                paint = mission_paint(vision, image)
            elif phase == "intelligence":
                paint = intelligence_paint(vision, image, native)
            elif phase == "loss":
                paint = loss_paint(vision, image)
            else:
                vision.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
                paint = {}
            world.update(diplomacy=native, probe_context=selection,
                         probe_ui=dict(paint, view=phase, space=SPATIAL.VIEWPORT_SPACE, size=list(image.size)))
            if world == previous:
                return world
            previous = world
        except VisionError as error:
            failure, previous = error, None
        time.sleep(.25)
    raise ProtocolError(f"Original Probe Team phase did not settle at {frame}: {failure}")


def verify_mission(points, events):
    worlds = [point["state"] for point in points]
    initial, final = worlds[0], worlds[-1]
    identities = {unit["id"] for unit in initial["units"]}
    if len(initial["bases"]) != 7 or len(identities) != 8 or UNIT_ID not in identities:
        raise ProtocolError("Original Probe Team fixture requires all seven factions and the extra agent")
    for index, state in enumerate(worlds):
        if any(state[field] != initial[field] for field in ("turn", "map", "players", "bases", "research")):
            raise ProtocolError("Original Probe Team changed an unrelated player, base or research field")
        expected = deepcopy(initial["units"])
        if index in (2, 3, 4, 5):
            probe = expected[1]
            probe.update(x=21 if index == 2 else 1, y=67 if index == 2 else 5, movement_spent_thirds=3)
        elif index >= 6:
            del expected[1]
            for slot, unit in enumerate(expected):
                unit["native_slot"] = slot
        if state["units"] != expected:
            raise ProtocolError("Original Probe Team fixture changed unrelated vehicles or did not account for the original loss")
        relations = deepcopy(initial["diplomacy"]["relationships"])
        if index >= 5:
            relations["player:1"]["status"][2] = INFILTRATED
        if state["diplomacy"]["relationships"] != relations:
            raise ProtocolError("Original Probe Team changed unrelated relationship or energy fields")
    if first.pair_status(initial["diplomacy"]) != [0, 0]:
        raise ProtocolError("Original Probe Team fixture began with an existing relationship")
    kinds = [event["kind"] for event in events]
    if ("infiltration-status-write" not in kinds or "vehicle-remove" not in kinds
            or kinds.index("infiltration-status-write") >= kinds.index("vehicle-remove")
            or any(event["turn"] != 1 or event["active"] != 1 for event in events)
            or events[-1]["pair_status"] != [INFILTRATED, 0]):
        raise ProtocolError("Original Probe Team did not link observed infiltration and vehicle removal")
    removed, = [event["unit"] for event in events if event["kind"] == "vehicle-remove"]
    if (removed["slot"], removed["owner"], removed["prototype_id"]) != (1, 1, 6):
        raise ProtocolError("Original mission removed an unexpected unit")
    final["probe_mission"] = {"mission": "infiltrate-datalinks", "target_base": "base:player:2:1:3:0",
                              "lost_unit": UNIT_ID, "events": events}


def capture(args, case, directory):
    fixture = case["input"]["fixture"]
    observer = ORIGINAL.base.FactionVision()
    vision = ORIGINAL.transport.base.ContextVision()
    driver = None
    try:
        driver = ProbeDriver(args.assets, args.wine, directory)
        game = driver.work / "game"
        maps = game / "maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        data = ORIGINAL.base.arid_map()
        (maps / "PLANET.MP").write_bytes(data)
        faction_hash = source_bonus(game, fixture)
        ORIGINAL.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        points = []
        for action in case["input"]["actions"]:
            identity, kind, control = action["id"], action["kind"], action["args"]
            if kind == "stage-probe-position":
                stage_probe(driver, fixture)
            if kind == "approach-rival-base":
                driver.arm_after_hold(1)
            if "key" in control:
                ORIGINAL.base.raw_key(driver, control["key"])
            elif "click" in control:
                driver.click(*control["click"])
            state = observe(driver, vision, directory / f"{identity}.png", action, fixture)
            points.append({"id": identity, "after_action": identity, "state": state})
            (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        verify_mission(points, driver.finish())
        (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        output = {"checkpoints": points}
        validate_reference_output(output, case["input"])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(), gaian_input_sha256=faction_hash,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original Probe Team infiltration input")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="probe-infiltration-", dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError("Original Probe Team recorder changed during capture")
    write_response(dict(metadata, contract=ALGORITHM, profile=case["input"]["fixture"]["profile"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Probe Team failed: {error}", file=sys.stderr)
        raise
