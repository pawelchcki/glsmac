#!/usr/bin/env python3
"""Record a staged encounter resolved by an original ordinary Hive AI turn."""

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
from state_trace import ai_opening_original as opening, ai_production_original as units
from state_trace import ai_rival_expansion_stock_original as stock, ai_turn_order_original as tracing
from state_trace import base_operations_locations_original as report, original, world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import multiplayer_setup_original as ui, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/ai-rival-attack.json"
WINDOWS_HELPER = DIRECTORY / "ai_rival_attack_win.py"
RELATION_TABLE = 0x0096C9F8
FACTION_STRIDE = 0x20CC
HUMAN = 1
HIVE = 2


def fingerprint():
    digest = hashlib.sha256(tracing.fingerprint().encode("ascii"))
    digest.update(report.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, WINDOWS_HELPER, Path(ui.__file__), Path(locations.__file__), Path(stock.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


class AttackDriver(tracing.DebugDriver):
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
            raise ProtocolError("Original attack observer did not stop cleanly")
        rows = [json.loads(line) for line in self.events.read_text().splitlines()]
        if rows[:2] != [{"kind": "started"}, {"kind": "ready"}] or rows[-1:] != [{"kind": "finished"}]:
            raise ProtocolError("Incomplete original attack hardware trace")
        return rows[2:-1]


def relation_address(memory, owner, peer):
    return memory.address(RELATION_TABLE + owner * FACTION_STRIDE + peer * 4)


def relations(memory):
    return {(owner, peer): memory.word(relation_address(memory, owner, peer))
            for owner in range(1, 8) for peer in range(8)}


def stage_encounter(driver, raw, fixture):
    positions = {HUMAN: fixture["defender_tile"], HIVE: fixture["attacker_tile"]}
    expected = deepcopy(raw)
    expected_units = {row["owner"]: row for row in expected["units"]}
    if (raw["turn"] != 1 or len(raw["bases"]) != 7 or len(raw["units"]) != 7
            or set(expected_units) != set(range(1, 8))):
        raise ProtocolError("Original attack fixture requires the unmodified seven-faction startup")
    involved = {owner: expected_units[owner] for owner in positions}
    if ((involved[HUMAN]["x"], involved[HUMAN]["y"]) != (19, 67)
            or (involved[HIVE]["x"], involved[HIVE]["y"]) != (1, 3)
            or any(row["prototype_id"] != 2 or row["damage"] for row in involved.values())):
        raise ProtocolError("Original participants are outside the declared healthy Scout Patrol startup")
    if involved[HUMAN]["order_code"] != 2:
        raise ProtocolError("Original Gaian Scout must be held through ordinary UI before staging")

    memory = original.NativeMemory(driver)
    try:
        actor_pid = int(Path(memory.file.name).parent.name)
        base = memory.image_word(locations.MAP_TILE_POINTER)
        half_width = raw["map"]["width"] // 2

        def tile_address(x, y):
            return base + locations.MAP_RECORD_BYTES * (y * half_width + x // 2)

        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            os.kill(actor_pid, signal.SIGSTOP)
            try:
                before_relations = relations(memory)
                after_relations = dict(before_relations)

                def put(address, data):
                    memory.read(address, len(data))
                    if os.pwrite(writable.fileno(), data, address) != len(data) or memory.read(address, len(data)) != data:
                        raise ProtocolError("Original attack fixture write failed exact readback")

                for owner, actor in involved.items():
                    x, y = positions[owner]
                    origin = tile_address(actor["x"], actor["y"])
                    target = tile_address(x, y)
                    tile = memory.read(target, locations.MAP_RECORD_BYTES)
                    flags = struct.unpack_from("<I", tile, 8)[0]
                    if (flags & 3 or not tile[4] & 1 << HIVE or tile[7] != HIVE or tile[0] >> 5 != 3
                            or not memory.word(origin + 8) & locations.VEHICLE_PRESENT):
                        raise ProtocolError("Original attack site is outside the unoccupied visible Hive land fixture")
                    put(origin + 8, struct.pack("<I", memory.word(origin + 8) & ~locations.VEHICLE_PRESENT))
                    put(target + 8, struct.pack("<I", flags | locations.VEHICLE_PRESENT))
                    put(target + 2, bytes([(tile[2] & 0xF0) | owner]))
                    record = memory.address(units.UNIT_TABLE + units.UNIT_STRIDE * actor["runtime_id"])
                    put(record, struct.pack("<hh", x, y))
                    actor.update(x=x, y=y)
                    if owner == HUMAN:
                        actor["damage"] = fixture["defender_damage"]
                        put(record + 16, bytes([actor["damage"]]))
                for owner, peer in ((HUMAN, HIVE), (HIVE, HUMAN)):
                    flags = before_relations[owner, peer] | fixture["added_relationship_flags"]
                    put(relation_address(memory, owner, peer), struct.pack("<I", flags))
                    after_relations[owner, peer] = flags
                if relations(memory) != after_relations:
                    raise ProtocolError("Original attack fixture changed an unrelated directed relationship field")
            finally:
                os.kill(actor_pid, signal.SIGCONT)
    finally:
        memory.close()
    actual = original.native(driver)
    if actual != expected:
        raise ProtocolError("Original attack fixture changed observed all-player state outside declared Scout inputs")
    return actual


def snapshot(driver, raw, fixture):
    state = stock.colony_state(driver, deepcopy(raw))
    if len({unit["owner"] for unit in state["units"]}) != len(state["units"]):
        raise ProtocolError("Original attack fixture requires at most one unit per surviving owner")
    memory = original.NativeMemory(driver)
    try:
        for unit in state["units"]:
            unit["id"] = f"unit:{unit['owner']}:{unit['prototype']}"
            address = memory.address(units.UNIT_TABLE + units.UNIT_STRIDE * unit["native_slot"])
            unit["native_morale"] = memory.read(address + 36, 1)[0]
        directed = [{"owner": owner, "peer": peer, "flags": memory.word(relation_address(memory, owner, peer))}
                    for owner, peer in ((HUMAN, HIVE), (HIVE, HUMAN))]
    finally:
        memory.close()
    census = locations.tiles_at_checkpoint(driver, raw["map"])["tiles"]
    tiles = {(row[1], row[2]): row for row in census}
    context = {"relations": directed, "tiles": []}
    for key in ("attacker_tile", "defender_tile"):
        x, y = fixture[key]
        row = tiles[x, y]
        context["tiles"].append({"role": key, "x": x, "y": y, "climate": row[3], "visible_mask": row[6],
                                 "territory_owner": row[7], "occupant": row[8], "items": row[9]})
    state["encounter"] = context
    return state


def notice_geometry(vision, image, phase):
    if phase == "promotion":
        title_box = (399, 260, 621, 281)
        body_box = (387, 307, 570, 332)
        title = ui.contrasted(vision.vision, image, title_box, dark=False)
        message = ui.contrasted(vision.vision, image, body_box, dark=False)
        button = ui.contrasted(vision.vision, image, (490, 421, 532, 441), dark=True)
        if title != "SECURITY CHIEF" or "ACHIEVED GREEN STATUS" not in message or button != "OK":
            raise VisionError("Original Gaian defender promotion notice is not ready")

        def text_ink(pixel):
            return pixel[2] > 100 and pixel[2] > pixel[0] * 1.1

        return {"id": phase, "title": title, "status": "GREEN",
                "title_bounds": spatial.measure_bounds(image, title_box, text_ink),
                "status_bounds": spatial.measure_bounds(image, body_box, text_ink),
                "control": {"label": button, "bounds": spatial.measure_bounds(
                    image, (180, 417, 842, 448), lambda pixel: pixel in spatial.CONTROL_FILL,
                )}}
    if phase == "milestone":
        headline = report.text_geometry(image, vision.vision, (253, 128, 750, 147), (16, 228, 0))
        if (not all(part in headline["text"] for part in ("FIRST PLANETARY BATTLE", "LADY DEIRDRE", "CHAIRMAN YANG"))
                or vision.monuments_button(image) != "BACK"):
            raise VisionError("Original First Planetary Battle milestone is not ready")
        return {"id": phase, "title": "FIRST PLANETARY BATTLE", "winner": "LADY DEIRDRE",
                "opponent": "CHAIRMAN YANG", "title_bounds": headline["bounds"],
                "control": monuments_control(image, "BACK")}
    if phase == "gallery":
        if vision.monuments_button(image) != "CLOSE":
            raise VisionError("Original battle milestone gallery is not ready")
        return {"id": phase, "control": monuments_control(image, "CLOSE")}
    vision.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
    return None


def monuments_control(image, label):
    return {"label": label, "bounds": spatial.measure_bounds(
        image, (820, 744, 1024, 768), lambda pixel: pixel == (136, 12, 12),
    )}


def stable_phase(driver, vision, frame, fixture, phase):
    previous = None
    last_error = None
    for _ in range(60):
        driver.snapshot(frame)
        try:
            with vision.Image.open(frame) as png:
                notice = notice_geometry(vision, png.convert("RGB"), phase)
            raw = original.native(driver)
            if raw["turn"] != (2 if phase == "map" else 1):
                raise VisionError("Original attack turn counter has not completed this phase")
            state = snapshot(driver, raw, fixture)
            if notice is not None:
                state["combat_notice"] = dict(notice, space=spatial.VIEWPORT_SPACE, size=[1024, 768])
            if state == previous:
                return state
            previous = state
        except VisionError as error:
            previous = None
            last_error = error
        time.sleep(.25)
    raise ProtocolError(f"Original combat phase did not settle at {frame}: {last_error}")


def validate_encounter(points, events, fixture):
    _, prepared, promoted, milestone, gallery, settled = [point["state"] for point in points]
    factions = [(row["faction"], row["turn"]) for row in events if row["kind"] == "enemy-turn"]
    lifecycle = ["enemy-turn", "battle-fight", "battle-compute", "battle-compute", "battle-fight",
                 "battle-compute", "battle-compute", "vehicle-remove"]
    if (factions != [(faction, 1) for faction in range(2, 8)] + [(0, 2)]
            or [row["kind"] for row in events[:8]] != lifecycle or len(events) != 14
            or any(row["active"] != HIVE or row["turn"] != 1 for row in events[:8])):
        raise ProtocolError("Original battle does not occur in the declared ordinary Hive AI turn")
    if ([events[index]["option"] for index in (1, 4)] != [0, 1]
            or any(events[index]["target"] != fixture["defender_tile"] for index in (1, 4))):
        raise ProtocolError("Original battle did not evaluate and execute against the same selected tile")
    for event in (events[index] for index in (2, 3, 5, 6)):
        attacker, defender = event["attacker"], event["defender"]
        if ([attacker["slot"], attacker["owner"], attacker["x"], attacker["y"]] != [1, HIVE, *fixture["attacker_tile"]]
                or [defender["slot"], defender["owner"], defender["x"], defender["y"], defender["damage"]]
                != [0, HUMAN, *fixture["defender_tile"], fixture["defender_damage"]]):
            raise ProtocolError("Original combat computation did not bind the declared Scout pair")
    removed = events[7]["unit"]
    if ((removed["slot"], removed["owner"], removed["prototype_id"], removed["damage"]) != (1, HIVE, 2, 10)
            or [events[index]["unit_count"] for index in (7, 8)] != [7, 6]):
        raise ProtocolError("Original attack outcome did not remove the Hive Scout before the next faction")
    base_ids = {base["id"] for base in prepared["bases"]}
    starting_ids = {unit["id"] for unit in prepared["units"]}
    attacker_id = "unit:player:2:scout-patrol"
    for state in (promoted, milestone, gallery, settled):
        remaining = {unit["id"] for unit in state["units"]}
        lost = set() if state is promoted else {attacker_id}
        if remaining != starting_ids - lost or {base["id"] for base in state["bases"]} != base_ids:
            raise ProtocolError("Original attack did not preserve the other players and account for the removed Scout")
        survivor, = [unit for unit in state["units"] if unit["owner"] == "player:1"]
        if (survivor["x"], survivor["y"], survivor["damage"]) != (*fixture["defender_tile"], 9):
            raise ProtocolError("Original attack survivor or its displayed promotion disagrees with combat state")
    settled["ai_attack"] = {"attacker": attacker_id, "defender": "unit:player:1:scout-patrol",
                            "round_events": events}


def capture(args, case, directory):
    fixture = case["input"]["fixture"]
    observer = original.base.FactionVision()
    vision = stock.ColonyVision()
    driver = None
    try:
        driver = AttackDriver(args.assets, args.wine, directory)
        maps = driver.work / "game/maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / "human-held.png")
        raw = original.native(driver)
        points = []
        for action in case["input"]["actions"]:
            identity, kind = action["id"], action["kind"]
            if kind == "snapshot":
                state = snapshot(driver, raw, fixture)
            elif kind == "stage-encounter":
                raw = stage_encounter(driver, raw, fixture)
                state = snapshot(driver, raw, fixture)
            else:
                attrs = action["args"]
                if kind == "end-turn":
                    opening.wait_turn_complete(driver, vision, directory / "prepared.png")
                    driver.arm_after_hold(1)
                driver.click(*attrs["click"])
                state = stable_phase(driver, vision, directory / f"{identity}.png", fixture, attrs["phase"])
            points.append({"id": identity, "after_action": identity, "state": state})
            (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        validate_encounter(points, driver.finish(), fixture)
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
        raise ProtocolError("Undeclared original Hive AI attack input")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="hive-ai-attack-", dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError("Original attack recorder changed during recording")
    write_response(dict(metadata, contract=ALGORITHM, profile=case["input"]["fixture"]["profile"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original rival attack capture failed: {error}", file=sys.stderr)
        raise
