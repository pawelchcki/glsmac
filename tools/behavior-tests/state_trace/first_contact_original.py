#!/usr/bin/env python3
"""Record first contact from a hidden rival and an ordinary original map move."""

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_production_original as units, ai_rival_expansion_stock_original as stock
from state_trace import ai_turn_order_original as tracing, diplomacy_live_original as live
from state_trace import original, world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import hive_diplomacy_locations_original as hud, live_combat_original as combat
from ui import native_widget_tree as widgets, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/first-contact.json"
WINDOWS_HELPER = DIRECTORY / "first_contact_win.py"
CONTACTED = 0xC801000C
VEHICLE_VISIBILITY_OFFSET = 39
ENCOUNTER_X, ENCOUNTER_Y = 0x0068D43C, 0x0068D440
CHOICES = ("SWITCH TO MAIN VIEWSCREEN", "CLOSE THE CHANNEL", "DISPLAY FACTION LEADER PROFILE")


def fingerprint():
    digest = hashlib.sha256(tracing.fingerprint().encode("ascii"))
    digest.update(hud.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, WINDOWS_HELPER, Path(locations.__file__), Path(stock.__file__),
                   Path(combat.__file__), Path(combat.locations.__file__), Path(combat.setup.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


class ContactDriver(tracing.DebugDriver):
    def reset(self):
        game = self.work / "game"
        (game / "Alpha Centauri.Ini").write_text(
            "[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n"
            "[PREFERENCES]\nForceOldVoxelAlgorithm=1\n",
        )
        command = [str(self.wine), str(original.transport.runtime / "pythonw.exe")]
        command.extend(map(original.transport.winpath,
                           (WINDOWS_HELPER, game / "terranx.exe", self.events, self.arm, self.stop)))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)

    def finish(self):
        self.stop.touch()
        if self.process.wait(timeout=15) != 0:
            raise ProtocolError("Original first-contact watcher did not stop cleanly")
        rows = [json.loads(line) for line in self.events.read_text().splitlines()]
        if rows[:2] != [{"kind": "started"}, {"kind": "ready"}] or rows[-1:] != [{"kind": "finished"}]:
            raise ProtocolError("Incomplete original first-contact hardware trace")
        return rows[2:-1]


def pair_status(native):
    rows = native["relationships"]
    return [rows["player:1"]["status"][2], rows["player:2"]["status"][1]]


def stage_hidden_scout(driver, first, fixture):
    expected = deepcopy(first)
    rival, = [unit for unit in expected["units"] if unit["owner"] == 2]
    if [rival["x"], rival["y"]] != fixture["rival_origin"] or rival["prototype_id"] != 2:
        raise ProtocolError("Original Hive Scout is outside its natural starting state")
    baseline_diplomacy = live.native_diplomacy(driver)
    if pair_status(baseline_diplomacy) != [0, 0]:
        raise ProtocolError("Original starting directed contact fields must be clear")
    memory = original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        array = memory.image_word(locations.MAP_TILE_POINTER)
        half_width = first["map"]["width"] // 2

        def tile_address(x, y):
            return array + locations.MAP_RECORD_BYTES * (y * half_width + x // 2)

        with Path(memory.file.name).open("r+b", buffering=0) as writer:
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    status = next(line for line in (process / "status").read_text().splitlines()
                                  if line.startswith("State:"))
                    if status.split()[1] == "T":
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError("Original private process did not stop for initial Scout placement")

                def put(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writer.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError("Original hidden Scout placement failed exact readback")

                x, y = fixture["hidden_rival_tile"]
                origin = tile_address(rival["x"], rival["y"])
                target = tile_address(x, y)
                tile = memory.read(target, locations.MAP_RECORD_BYTES)
                flags = struct.unpack_from("<I", tile, 8)[0]
                address = memory.address(units.UNIT_TABLE + units.UNIT_STRIDE * rival["runtime_id"])
                visibility = memory.read(address + VEHICLE_VISIBILITY_OFFSET, 1)[0]
                if (flags & 3 or tile[4] & 2 or visibility & 2 or tile[0] >> 5 < 3
                        or not memory.word(origin + 8) & locations.VEHICLE_PRESENT):
                    raise ProtocolError("Original placement requires a hidden, unoccupied land tile")
                put(origin + 8, struct.pack("<I", memory.word(origin + 8) & ~locations.VEHICLE_PRESENT))
                put(target + 8, struct.pack("<I", flags | locations.VEHICLE_PRESENT))
                put(target + 2, bytes([(tile[2] & 0xF0) | 2]))
                put(address, struct.pack("<hh", x, y))
                rival.update(x=x, y=y)
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    if original.native(driver) != expected or live.native_diplomacy(driver) != baseline_diplomacy:
        raise ProtocolError("Original placement changed observed state outside the declared rival position")


def native_locations(driver, world, fixture):
    memory = original.NativeMemory(driver)
    try:
        for unit in world["units"]:
            record = memory.address(units.UNIT_TABLE + units.UNIT_STRIDE * unit["native_slot"])
            unit["visible_to_factions"] = memory.read(record + VEHICLE_VISIBILITY_OFFSET, 1)[0]
        root = memory.address(hud.COMMLINK_LIST)
        if memory.word(root) != memory.address(hud.COMMLINK_LIST_CLASS):
            raise ProtocolError("Original Commlink window class differs")
        window = {"visible": bool(memory.word(root + widgets.WIN_VISIBLE) & 1),
                  "bounds": list(struct.unpack("<iiii", memory.read(root + widgets.WIN_RECT, 16)))}
        encounter_xy = [memory.image_word(address, signed=True) for address in (ENCOUNTER_X, ENCOUNTER_Y)]
    finally:
        memory.close()
    by_xy = {(row[1], row[2]): row for row in locations.tiles_at_checkpoint(driver, world["map"])["tiles"]}
    tiles = []
    for role in ("human_origin", "human_step", "hidden_rival_tile"):
        x, y = fixture[role]
        row = by_xy[x, y]
        tiles.append({"role": role, "x": x, "y": y, "offset_bytes": row[0], "visible_to_factions": row[6],
                      "territory_owner": row[7], "occupant": row[8], "items": row[9]})
    return {"native_encounter_xy": encounter_xy, "tiles": tiles, "commlink_window": window}


def contact_paint(vision, image, args, native, window):
    view = args["view"]
    if image.size != (1024, 768) or window["visible"] != (view == "commlink"):
        raise VisionError("Original contact viewport or Commlink visibility has not settled")
    if view == "incoming":
        if (native["modal"], native["session"], native["peer_slot"]) != (1, 1, 2):
            raise VisionError("Original first-contact session has not opened")
        prompt = combat.read_incoming_call(vision, image)
        if prompt["selected"] != args["selection"] or not all(
            fragment in reading for fragment, reading in zip(CHOICES, prompt["entries"], strict=True)
        ):
            raise VisionError("Original first-contact choices or selected row have not settled")
        elements = prompt["locations"]["elements"]
        message = elements[1]["label"]
        channel = re.search(r"CHANNEL\s+(\d+)", message)
        if channel is None or "CHAIRMAN YANG OF THE HIVE" not in message:
            raise VisionError("Original first-contact transmission peer is unreadable")
        elements[1]["label"] = "CHAIRMAN YANG OF THE HIVE"
        for index, choice in enumerate(CHOICES):
            elements[3 + index]["label"] = choice
        return {"view": view, "channel": int(channel[1]), "selected": prompt["selected"],
                "choices": list(CHOICES), **prompt["locations"]}
    if view == "commlink":
        live.read_ui(image, vision.vision, view, native)
    elif native["modal"] or native["session"]:
        raise VisionError("Original map and closed contact panel have not settled")
    paint = hud.map_paint(image, vision.vision, "commlink-open" if view == "commlink" else "map")
    if view == "commlink":
        status_box = (971, 359, 1021, 384)
        status = live.text(image, vision.vision, status_box)
        if status != "TRUCE":
            raise VisionError("Original new Commlink row does not show Truce")
        paint["status_glyphs"] = spatial.measure_bounds(image, status_box, lambda pixel: pixel == (0, 97, 235))
        paint.update({"peer": "YANG", "status": status})
    return dict(paint, view=view, space=spatial.VIEWPORT_SPACE, size=list(image.size))


def observe(driver, vision, path, action, fixture):
    previous, failure = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(path)
        native = live.native_diplomacy(driver)
        try:
            raw = original.native(driver)
            if raw["turn"] != 1:
                raise ProtocolError("Original first-contact trace advanced the game year")
            world = stock.colony_state(driver, raw)
            contact = native_locations(driver, world, fixture)
            with vision.Image.open(path) as screenshot:
                painted = contact_paint(vision, screenshot.convert("RGB"), action["args"], native, contact["commlink_window"])
            world.update(diplomacy=native, contact_locations=contact, contact_ui=painted)
            if world == previous:
                return world
            previous = world
        except VisionError as error:
            failure, previous = error, None
        time.sleep(.25)
    raise ProtocolError(f"Original first-contact phase did not settle at {path}: {failure}")


def verify_contact(points, events, fixture):
    worlds = [point["state"] for point in points]
    first = worlds[0]
    if [pair_status(state["diplomacy"]) for state in worlds] != [[0, 0]] * 4 + [[CONTACTED] * 2] * 3:
        raise ProtocolError("Original contact status did not settle at the declared dismissal boundary")
    if (len(first["units"]) != 7 or len(first["bases"]) != 7 or len(first["players"]) != 7
            or [state["contact_ui"].get("channel") for state in worlds[2:4]] != [10, 10]):
        raise ProtocolError("Original first-contact event did not keep the declared roster or notice channel")
    for index, state in enumerate(worlds):
        world_fields = ("players", "bases", "research")
        if any(state[field] != first[field] for field in world_fields):
            raise ProtocolError("Original first contact changed an unrelated roster, base, or research field")
        expected = deepcopy(first["units"])
        if index >= 1:
            expected[1].update(x=fixture["hidden_rival_tile"][0], y=fixture["hidden_rival_tile"][1])
        if index >= 2:
            expected[0].update(x=fixture["human_step"][0], y=fixture["human_step"][1], movement_spent_thirds=3)
            expected[0]["visible_to_factions"] = state["units"][0]["visible_to_factions"]
            expected[1]["visible_to_factions"] |= 2
        if state["units"] != expected:
            raise ProtocolError("Original first contact changed vehicles beyond the declared move and discovery")
        expected_relations = deepcopy(first["diplomacy"]["relationships"])
        if index >= 2:
            expected_relations["player:1"]["last_spoke"][2] = 1
        if index >= 4:
            expected_relations["player:1"]["status"][2] = CONTACTED
            expected_relations["player:2"]["status"][1] = CONTACTED
        if state["diplomacy"]["relationships"] != expected_relations:
            raise ProtocolError("Original first contact changed an unrelated relationship field")
    kinds = [event["kind"] for event in events]
    if (kinds[:2] != ["encounter", "communicate"]
            or set(kinds[2:]) != {"contact-status-write"}
            or events[0]["pair_status"] != [0, 0] or events[1]["pair_status"] != [0, 0]
            or events[-1]["pair_status"] != [CONTACTED, CONTACTED]
            or any(event["turn"] != 1 or event["active"] != 1 for event in events)):
        raise ProtocolError("Original first-contact watcher did not bind the encounter and subsequent status writes")
    encounter, communication = events[:2]
    if ([encounter["observer"], encounter["peer"], encounter["x"], encounter["y"]] != [1, 2, *fixture["human_step"]]
            or [communication["speaker"], communication["peer"], communication["option"]] != [1, 2, 0]):
        raise ProtocolError("Original first-contact native encounter refers to unexpected slots or tile")
    worlds[-1]["first_contact_trace"] = {"events": events}


def capture(args, case, directory):
    fixture = case["input"]["fixture"]
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = ContactDriver(args.assets, args.wine, directory)
        maps = driver.work / "game/maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        first = original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        points = []
        for action in case["input"]["actions"]:
            identity, kind, control = action["id"], action["kind"], action["args"]
            if kind == "stage-foreign-placement":
                stage_hidden_scout(driver, first, fixture)
            if kind == "move-human-scout":
                driver.arm_after_hold(0)
            if "key" in control:
                original.base.raw_key(driver, control["key"])
            elif "click" in control:
                driver.click(*control["click"])
            state = observe(driver, vision, directory / f"{identity}.png", action, fixture)
            points.append({"id": identity, "after_action": identity, "state": state})
            (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        verify_contact(points, driver.finish(), fixture)
        (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        output = {"checkpoints": points}
        validate_reference_output(output, case["input"])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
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
        raise ProtocolError("Undeclared original first-contact input")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="first-contact-", dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError("Original first-contact recorder changed during execution")
    write_response(dict(metadata, contract=ALGORITHM, profile=case["input"]["fixture"]["profile"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original first contact failed: {error}", file=sys.stderr)
        raise
