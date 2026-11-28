#!/usr/bin/env python3
"""Read original all-player map knowledge after accepting or declining Yang's offer."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import first_contact_active_original as active
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/first-contact-map-exchange.json"
BASELINE = DIRECTORY / "observations/smacx-gog-2.0-first-contact-active-channel.json"
WINDOWS_HELPER = DIRECTORY / "first_contact_maps_win.py"
FIRST = active.first
ORIGINAL = FIRST.original
LOCATIONS = FIRST.locations
TRADED_MAPS = 0x0096CBAC
BASE_VISIBILITY = 10
BASE_POPULATION_INTEL = 11
AFTER_OFFER_STATUS = 0x01010004
TREATY_CHOICES = (("accept-treaty", "VALUABLEFRIEND"), ("refuse-treaty", "SOCIALEXPERIMENTS"))


def fingerprint():
    digest = hashlib.sha256(active.fingerprint().encode("ascii"))
    for source in (Path(__file__), WINDOWS_HELPER, CASES, BASELINE):
        digest.update(source.read_bytes())
    return digest.hexdigest()


class MapExchangeDriver(FIRST.ContactDriver):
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


def capture_map(driver, world):
    geography = LOCATIONS.tiles_at_checkpoint(driver, world["map"])
    tiles = geography["tiles"]
    masks = [tile[6] for tile in tiles]
    static_source = [tile[:6] + tile[7:] for tile in tiles]
    memory = ORIGINAL.NativeMemory(driver)
    try:
        flags = [memory.image_word(TRADED_MAPS + owner * FIRST.live.FACTION_STRIDE) for owner in range(1, 8)]
        base_visibility = []
        for base in world["bases"]:
            address = memory.address(FIRST.units.BASE_TABLE + base["native_slot"] * FIRST.units.BASE_STRIDE)
            mask = memory.read(address + BASE_VISIBILITY, 1)[0]
            intel = list(memory.read(address + BASE_POPULATION_INTEL, 8))
            base_visibility.append({"base": base["id"], "owner": base["owner"], "mask": mask,
                                    "reported_population_bytes": intel})
    finally:
        memory.close()
    return {"half_width": geography["native_half_width"], "tile_count": geography["native_tile_count"],
            "tile_stride_bytes": geography["tile_record_bytes"], "tile_visibility_masks": masks,
            "visible_tile_count_by_player": [sum(bool(mask & (1 << owner)) for mask in masks) for owner in range(1, 8)],
            "traded_maps_masks_by_player": flags, "base_visibility": base_visibility,
            "other_tile_fields_sha256": hashlib.sha256(canonical(static_source).encode()).hexdigest()}


def treaty_paint(vision, image):
    pane = (420, 111, 607, 129)
    heading = FIRST.live.text(image, vision.vision, pane)
    if (image.size != (1024, 768) or heading != "HIVE - MAGNANIMOUS"
            or FIRST.live.choice_state(image) != (2, 0)):
        raise VisionError("Original post-map-offer dialogue has not shown its treaty proposal")
    topics = []
    for y, expected in FIRST.live.TOPICS["treaty-offer"]:
        row = FIRST.live.text(image, vision.vision, (345, y, 815, y + 20))
        if active.normalized(expected) not in active.normalized(row):
            raise VisionError("Original post-map-offer treaty text is not ready")
        topics.append(expected)
    paint = FIRST.hud.dialog_paint(image, vision.vision, "hive-greeting")
    paint["choices"] = active.paint_rows(image, vision.vision, 0, TREATY_CHOICES)
    bounds = FIRST.spatial.measure_bounds(image, pane, lambda pixel: pixel[2] > 80 and pixel[2] > pixel[0] + 20)
    return {"view": "treaty-offer", "heading": heading, "heading_bounds": bounds, "topics": topics,
            "selected": 0, "paint": paint, "space": FIRST.spatial.VIEWPORT_SPACE, "size": list(image.size)}


def add_census(driver, world):
    return dict(world, map_knowledge=capture_map(driver, world))


def post_reply(driver, vision, frame, fixture):
    previous, failure = None, None
    deadline = time.monotonic() + 36
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = FIRST.live.native_diplomacy(driver)
        try:
            if (native["modal"], native["session"], native["peer_slot"]) != (1, 1, 2):
                raise VisionError("Original Hive treaty offer is not active")
            with vision.Image.open(frame) as screenshot:
                painted = treaty_paint(vision, screenshot.convert("RGB"))
            registered = FIRST.hud.read_trees(driver)
            if registered["native_list"] != {"count": 2, "selected": 0}:
                raise VisionError("Original treaty offer painted and native selections disagree")
            painted["registry"] = {"popup": [row for row in registered["popup_widgets"] if row["subtree_visible"]],
                                   "focused": registered["focused_widget"], "native_choices": registered["native_list"]}
            raw = ORIGINAL.native(driver)
            if raw["turn"] != 1:
                raise ProtocolError("Original map exchange advanced the year")
            world = FIRST.stock.colony_state(driver, raw)
            contact = FIRST.native_locations(driver, world, fixture)
            world.update(diplomacy=native, contact_locations=contact, contact_ui=painted)
            state = add_census(driver, world)
            if state == previous:
                return state
            previous = state
        except VisionError as error:
            failure, previous = error, None
        time.sleep(.25)
    raise ProtocolError(f"Original post-reply map exchange state did not settle at {frame}: {failure}")


def verify_reply(points, events, reply):
    first, last = points[0]["state"], points[-1]["state"]
    known, after = first["map_knowledge"], last["map_knowledge"]
    contact_before, contact_after = first["contact_locations"], last["contact_locations"]
    if len(points) == 3 and points[1]["state"]["map_knowledge"] != known:
        raise ProtocolError("Original affirmative focus changed map knowledge before confirmation")
    if any(last[field] != first[field] for field in ("turn", "map", "players", "bases", "units", "research")):
        raise ProtocolError("Original map exchange changed an unrelated faction, base, unit, or research record")
    if any(contact_before[field] != contact_after[field] for field in ("native_encounter_xy", "commlink_window")):
        raise ProtocolError("Original map exchange changed the encounter or Commlink window context")
    expected_relations = deepcopy(first["diplomacy"]["relationships"])
    expected_relations["player:1"]["status"][2] = AFTER_OFFER_STATUS
    expected_relations["player:2"]["status"][1] = AFTER_OFFER_STATUS
    if last["diplomacy"]["relationships"] != expected_relations:
        raise ProtocolError("Original map reply changed an unrelated diplomacy field")
    if known["other_tile_fields_sha256"] != after["other_tile_fields_sha256"]:
        raise ProtocolError("Original map exchange changed observed terrain fields beyond visibility")
    old_masks, new_masks = known["tile_visibility_masks"], after["tile_visibility_masks"]
    changed = [(index, old, new) for index, (old, new) in enumerate(zip(old_masks, new_masks, strict=True)) if old != new]
    if reply == "accept":
        if (len(changed) != 42 or after["visible_tile_count_by_player"] != [43, 43, 21, 21, 21, 21, 21]
                or any((old, new) not in ((2, 6), (4, 6)) for _, old, new in changed)
                or any(event["turn"] != 1 or event["active"] != 1 for event in events)):
            raise ProtocolError("Original acceptance did not transfer the bounded reciprocal map knowledge")
        if (len(events) != 6 or any(event["kind"] != "tile-visibility-write" for event in events)
                or events[0]["tile_masks"] != [6, 4] or events[-1]["tile_masks"] != [6, 6]
                or after["traded_maps_masks_by_player"] != [6, 2, 0, 0, 0, 0, 0]):
            raise ProtocolError("Original map exchange route lacks its native visibility writes or trade masks")
    elif changed or events or after != known:
        raise ProtocolError("Original decline changed map knowledge or executed a trade")
    last["map_exchange"] = {"reply": reply, "events": events, "changed_tiles": []}
    for index, old, new in changed:
        y, column = divmod(index, known["half_width"])
        last["map_exchange"]["changed_tiles"].append({"x": 2 * column + y % 2, "y": y,
                                                      "offset_bytes": index * known["tile_stride_bytes"],
                                                      "before": old, "after": new})


def capture(args, case, directory, prior_case, prior_observation):
    branch = case["input"]["fixture"]
    if branch["reference_case"] != prior_case["id"]:
        raise ProtocolError("Original map exchange cannot locate its declared preceding case")
    fixture = prior_case["input"]["fixture"]
    observer = ORIGINAL.base.FactionVision()
    vision = ORIGINAL.transport.base.ContextVision()
    driver = None
    try:
        driver = MapExchangeDriver(args.assets, args.wine, directory)
        maps = driver.work / "game/maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = ORIGINAL.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        initial = ORIGINAL.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        stages = prior_case["input"]["actions"]
        expected = prior_observation["checkpoints"]
        for index, (action, observed) in enumerate(zip(stages, expected, strict=True)):
            control = action["args"]
            if action["kind"] == "stage-foreign-placement":
                FIRST.stage_hidden_scout(driver, initial, fixture)
            if "key" in control:
                ORIGINAL.base.raw_key(driver, control["key"])
            read = FIRST.observe if index < 3 else active.active_phase
            state = read(driver, vision, directory / f"prefix-{action['id']}.png", action, fixture)
            baseline = {key: value for key, value in observed["state"].items() if key != "first_contact_trace"}
            if state != baseline:
                raise ProtocolError(f"Original map exchange setup differs from the earlier case at {action['id']}")
        initial_offer = add_census(driver, state)
        if initial_offer["map_knowledge"]["visible_tile_count_by_player"] != [22, 22, 21, 21, 21, 21, 21]:
            raise ProtocolError("Original map offer has unexpected per-faction visibility at baseline")
        points = [{"id": "map-offer", "after_action": "map-offer", "state": initial_offer}]
        driver.arm_after_hold(0)
        for action in case["input"]["actions"][1:]:
            identity, control = action["id"], action["args"]
            frame = directory / f"{identity}.png"
            ORIGINAL.base.raw_key(driver, control["key"])
            if action["kind"] == "select-map-exchange":
                selected = dict(action, args=dict(control, view="map-offer"))
                state = add_census(driver, active.active_phase(driver, vision, frame, selected, fixture))
            else:
                state = post_reply(driver, vision, frame, fixture)
            points.append({"id": identity, "after_action": identity, "state": state})
            (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        verify_reply(points, driver.finish(), branch["reply"])
        (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        output = {"checkpoints": points}
        validate_reference_output(output, case["input"])
        return dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                    ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256), output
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
        raise ProtocolError("Undeclared original first-contact map exchange inputs")
    prior_suite = read_json(active.CASES)
    prior_case, = prior_suite["cases"]
    prior_observation = validate_observations(read_json(BASELINE), prior_suite)[prior_case["id"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="first-contact-map-exchange-", dir=args.artifacts))
    rows, metadata = [], None
    for case in request["cases"]:
        path = directory / case["id"]
        path.mkdir()
        current, output = capture(args, case, path, prior_case, prior_observation)
        if metadata is not None and metadata != current:
            raise ProtocolError("Original map exchange reference metadata changed between routes")
        metadata = current
        rows.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("Original map exchange recorder changed during capture")
    write_response(dict(metadata, contract=ALGORITHM, profile="first-contact-map-exchange-v1", adapter_sha256=initial), rows)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original map exchange failed: {error}", file=sys.stderr)
        raise
