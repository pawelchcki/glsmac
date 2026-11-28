#!/usr/bin/env python3
"""Trace original rival founding on a declared coastal map and faction input."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_rival_expansion_stock_original as stock, ai_rival_pods_original as pods
from state_trace import ai_turn_order_original as tracing, original, world_locations_original as locations
from state_trace.schema import ALGORITHM, validate_reference_output
from ui import former_work_sources as source_inputs
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/ai-rival-founding.json"
WINDOWS_HELPER = DIRECTORY / "ai_rival_founding_win.py"
HIVE = "player:2"
POD = "unit:player:2:colony-pod"


def fingerprint():
    digest = hashlib.sha256(pods.fingerprint().encode("ascii"))
    digest.update(tracing.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, WINDOWS_HELPER, Path(source_inputs.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def coastal_ridge_map(sites):
    data = bytearray(pods.farm_resource_map(sites))
    for index in range(1600):
        y, column = divmod(index, 20)
        x = 2 * column + y % 2
        offset = pods.MAP_RECORD_START + locations.MAP_RECORD_BYTES * index
        if x < 3 or x >= 37:
            altitude, contour = 2, 50
            struct.pack_into("<I", data, offset + pods.MAP_ITEM_OFFSET, 0)
        else:
            ridge_x = 20 + (y // 8 % 4 - 2) * 2
            distance = abs(x - ridge_x)
            if distance <= 1:
                altitude, contour = 6, 140
            elif distance <= 3:
                altitude, contour = 5, 108
            elif distance <= 6:
                altitude, contour = 4, 84
            else:
                altitude, contour = 3, 66
        data[offset:offset + 2] = bytes((altitude << 5, contour))
    return bytes(data)


def stage_source_bonus(game, fixture):
    chosen, = [path for path in game.iterdir() if path.is_file() and path.name.lower() == "hive.txt"]
    source = fixture["source_bonus"]
    lines, rows = source_inputs.block_rows(chosen.read_bytes(), source["faction"])
    index = rows[1]
    raw = lines[index]
    content = raw.rstrip("\r\n")
    if ";" in content or "UNIT" in {part.strip() for part in content.split(",")}:
        raise ProtocolError("Unexpected original Hive faction source bonus record")
    lines[index] = f"{content.rstrip().rstrip(',')}, UNIT, {source['starting_unit_id']}" + raw[len(content):]
    modified = "".join(lines).encode("latin1")
    chosen.write_bytes(modified)
    return hashlib.sha256(modified).hexdigest()


class FoundingDriver(tracing.DebugDriver):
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
            raise ProtocolError("Original founding watcher did not stop cleanly")
        rows = [json.loads(line) for line in self.events.read_text().splitlines()]
        if rows[:2] != [{"kind": "started"}, {"kind": "ready"}] or rows[-1:] != [{"kind": "finished"}]:
            raise ProtocolError("Incomplete original founding hardware trace")
        return rows[2:-1]


def terrain_census(tiles):
    def distribution(field):
        return [[code, count] for code, count in sorted(Counter(field(tile) for tile in tiles).items())]

    counts = {"map_tiles": len(tiles), "altitude_counts": distribution(lambda tile: tile[3] >> 5),
              "rainfall_counts": distribution(lambda tile: (tile[3] >> 3) & 3),
              "region_counts": distribution(lambda tile: tile[5]),
              "farm_tiles": sum(bool(tile[9] & pods.FARM) for tile in tiles),
              "nutrient_resource_tiles": sum(bool(tile[9] & pods.NUTRIENT_RESOURCE) for tile in tiles),
              "mineral_resource_tiles": sum(bool(tile[9] & pods.MINERAL_RESOURCE) for tile in tiles)}
    if (counts["altitude_counts"] != [[2, 240], [3, 820], [4, 237], [5, 183], [6, 120]]
            or counts["rainfall_counts"] != [[0, 948], [1, 461], [2, 191]]):
        raise ProtocolError("Original coastal ridge terrain readback differs from the declared fixture")
    return counts


def snapshot(driver, raw, route):
    state = stock.colony_state(driver, raw)
    for unit in state["units"]:
        unit["id"] = f"unit:{unit['owner']}:{unit['prototype']}"
    if len({unit["id"] for unit in state["units"]}) != len(state["units"]):
        raise ProtocolError("Original founding fixture lost a unique owner/design vehicle binding")
    tiles = locations.tiles_at_checkpoint(driver, raw["map"])["tiles"]
    by_xy = {(tile[1], tile[2]): tile for tile in tiles}
    route_tiles = []
    for x, y in route:
        row = by_xy[x, y]
        route_tiles.append({"x": x, "y": y, "climate": row[3], "contour": row[4], "region": row[5],
                            "visible_mask": row[6], "territory_owner": row[7], "occupant": row[8], "items": row[9]})
    state["route_tiles"] = {"tiles": route_tiles}
    if state["turn"] == 1:
        state["terrain_census"] = terrain_census(tiles)
    return state


def verify_founding(before, after, events, target):
    prior_units = {unit["id"]: unit for unit in before["units"]}
    final_units = {unit["id"]: unit for unit in after["units"]}
    if set(prior_units) - set(final_units) != {POD} or set(final_units) - set(prior_units):
        raise ProtocolError("Original founding round did not account for the exact Colony Pod removal")
    prior_pod = prior_units[POD]
    prior_bases = {base["id"]: base for base in before["bases"]}
    final_bases = {base["id"]: base for base in after["bases"]}
    added = [base for identity, base in final_bases.items() if identity not in prior_bases]
    if not prior_bases.keys() <= final_bases.keys() or len(added) != 1:
        raise ProtocolError("Original founding round did not preserve the base roster plus one city")
    base = added[0]
    if (base["owner"], base["x"], base["y"]) != (HIVE, *target):
        raise ProtocolError("Original new city is outside the observed rival Pod tile")
    pre_tile, post_tile = (state["route_tiles"]["tiles"][-1] for state in (before, after))
    if (pre_tile["climate"] >> 5 < 3 or pre_tile["territory_owner"] != 2 or pre_tile["items"] & 3 != 2
            or post_tile["items"] & 3 != locations.BASE_PRESENT):
        raise ProtocolError("Original founding tile did not transition from an occupied land site to a registered base")
    for old_base in prior_bases.values():
        dx = abs(target[0] - old_base["x"])
        dy = abs(target[1] - old_base["y"])
        if max(min(dx, before["map"]["width"] - dx), dy) < 4:
            raise ProtocolError("Original founding tile overlaps the declared start-site spacing")
    ai = [event for event in events if event["kind"] == "enemy-turn"]
    factions = [(row["faction"], row["turn"]) for row in ai]
    if factions != [(faction, 3) for faction in range(2, 8)] + [(0, 4)] or any(
        row["faction"] != row["active"] for row in ai
    ):
        raise ProtocolError("Original founding round did not follow six rival turns and one native upkeep turn")
    lifecycle = [event for event in events if event["kind"] != "enemy-turn"]
    transitions = [(event["kind"], event["base_count"], event["unit_count"]) for event in lifecycle]
    if (transitions != [("colony-build", 7, 8), ("base-create", 7, 8), ("vehicle-remove", 8, 8)]
            or events[1:4] != lifecycle or (ai[1]["base_count"], ai[1]["unit_count"]) != (8, 7)):
        raise ProtocolError("Original founding lifecycle did not occur between the Hive and University turn entries")
    for event in lifecycle:
        if (event["turn"], event["active"], event["owner"], event["x"], event["y"]) != (3, 2, 2, *target):
            raise ProtocolError("Original founding lifecycle was outside the scoped rival controller or site")
        if event["kind"] != "base-create" and (event["slot"], event["prototype_id"]) != (prior_pod["native_slot"], 0):
            raise ProtocolError("Original founding lifecycle addressed an unexpected vehicle")
    after["founding"] = {"base": base["id"], "consumed_unit": POD, "round_events": events}


def capture(args, case, directory):
    fixture = case["input"]["fixture"]
    route = [tuple(tile) for tile in fixture["observed_route_tiles"]]
    observer = original.base.FactionVision()
    vision = pods.ColonyVision()
    driver = None
    try:
        driver = FoundingDriver(args.assets, args.wine, directory)
        game = driver.work / "game"
        maps = game / "maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        data = coastal_ridge_map({tuple(site) for site in fixture["mineral_resource_input_sites"]})
        (maps / "PLANET.MP").write_bytes(data)
        hive_source_hash = stage_source_bonus(game, fixture)
        raw = original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        trace = []
        starts, starting_roster, pod = None, None, None
        for action in case["input"]["actions"]:
            identifier = action["id"]
            if action["kind"] == "hold-human-and-end-turn":
                if raw["turn"] == 3:
                    original.timing.hold_units(driver)
                    driver.arm_after_hold(pod["native_slot"])
                raw = stock.advance_round(driver, vision, directory, identifier, raw["turn"] + 1)
            state = snapshot(driver, raw, route)
            if state["turn"] == 1:
                starts = {base["id"] for base in state["bases"]}
                starting_roster = {unit["id"] for unit in state["units"]}
                hive_base, = [base for base in state["bases"] if base["owner"] == HIVE]
                if len(starts) != 7 or len(starting_roster) != 8 or (hive_base["x"], hive_base["y"]) != route[0]:
                    raise ProtocolError("Original fixture lacks the expected starting bases and the Hive Pod origin")
            if state["turn"] <= 3:
                pod, = [unit for unit in state["units"] if unit["id"] == POD]
                if (pod["x"], pod["y"]) != route[state["turn"] - 1] or pod["home_native_slot"] != -1:
                    raise ProtocolError("Original input-granted Hive Pod did not follow the declared pre-founding route")
                if ({base["id"] for base in state["bases"]} != starts
                        or {unit["id"] for unit in state["units"]} != starting_roster):
                    raise ProtocolError("Original founding approach changed the all-player roster prematurely")
            else:
                verify_founding(trace[-1]["state"], state, driver.finish(), route[-1])
            trace.append({"id": identifier, "after_action": identifier, "state": state})
            (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        output = {"checkpoints": trace}
        validate_reference_output(output, case["input"])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(data).hexdigest(), hive_input_sha256=hive_source_hash,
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
        raise ProtocolError("Undeclared original rival-founding trace input")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="original-founding-", dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError("Original rival-founding recorder changed during execution")
    write_response(dict(metadata, contract=ALGORITHM, profile=case["input"]["fixture"]["profile"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original rival-founding trace failed: {error}", file=sys.stderr)
        raise
