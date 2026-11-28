#!/usr/bin/env python3
"""Observe the original Procure Research Data mission from the same Probe Team encounter."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import first_contact_active_original as active, probe_drain_energy_original as energy
from state_trace import probe_infiltration_original as probe
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/probe-research-data.json"
BASELINE = DIRECTORY / "observations/smacx-gog-2.0-probe-infiltration.json"
WINDOWS_HELPER = DIRECTORY / "probe_research_data_win.py"
ORIGINAL = probe.ORIGINAL
FIRST = probe.first
TECHNOLOGY = 43
OWNERSHIP = 0x009A6670 + TECHNOLOGY
STOLEN_RESEARCH = 0x0096CBE0


def fingerprint():
    digest = hashlib.sha256(energy.fingerprint().encode("ascii"))
    digest.update(active.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, BASELINE, WINDOWS_HELPER):
        digest.update(source.read_bytes())
    return digest.hexdigest()


class ResearchProbeDriver(probe.ProbeDriver):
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


def research_context(driver):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        counts = {}
        for owner in range(1, 8):
            address = STOLEN_RESEARCH + owner * FIRST.live.FACTION_STRIDE
            counts[f"player:{owner}"] = list(struct.unpack("<8i", memory.read(memory.address(address), 32)))
        return {"ownership_mask": memory.read(memory.address(OWNERSHIP), 1)[0], "stolen_data_counts": counts}
    finally:
        memory.close()


def extra_state(driver, world):
    return dict(world, base_state_flags=energy.base_flags(driver, world), research_data=research_context(driver))


def selected_paint(vision, image):
    if [index for index in range(6) if image.getpixel((818, 357 + 22 * index))[1] > 125] != [1]:
        raise VisionError("Original Procure Research Data row is not focused")
    body = probe.COMBAT.setup.contrasted(vision.vision, image, (380, 214, 825, 240), dark=False)
    if "LINKED TO THE HIVE NETWORK" not in body:
        raise VisionError("Original Probe Team menu no longer shows the Hive network")
    row = probe.COMBAT.setup.contrasted(vision.vision, image, (184, 370, 480, 388), dark=True)
    if row != probe.MISSIONS[1]:
        raise VisionError("Original focused Probe Team mission label differs")
    bounds = probe.COMBAT.locations.measure_filled_control(image, 180, 840, 379, (366, 392))
    return {"selected": 1, "mission": {"label": row, "bounds": bounds},
            "controls": [probe.dark_control(vision, image, region, name) for region, name in (
                ((180, 485, 509, 510), "OK"), ((511, 485, 841, 510), "CANCEL"),
            )]}


def extraction_paint(vision, image):
    header, files, technology = (403, 257, 619, 279), (384, 285, 850, 309), (382, 313, 730, 335)
    phrases = [probe.COMBAT.setup.contrasted(vision.vision, image, box, dark=False)
               for box in (header, files, technology)]
    if (phrases[0] != "OPERATIONS DIRECTOR" or "EXTRACTED THE HIVE FILES" not in phrases[1]
            or "DOCTRINELOYALTY" not in active.normalized(phrases[2])):
        raise VisionError(f"Original Hive research extraction report is not visible: {phrases}")
    return {"caption": probe.COMBAT.glyph_element(image, "caption", phrases[0], header, probe.COMBAT.DIALOG_INK),
            "extraction": probe.COMBAT.glyph_element(image, "extraction", "HIVE FILES", files, probe.COMBAT.DIALOG_INK),
            "technology": probe.COMBAT.glyph_element(
                image, "technology", "DOCTRINE: LOYALTY", technology, probe.COMBAT.DIALOG_INK),
            "controls": [probe.dark_control(vision, image, (180, 418, 842, 445), "OK")]}


def observe(driver, vision, frame, control, fixture):
    phase = control["view"]
    if phase in ("map", "loss"):
        state = probe.observe(driver, vision, frame, {"args": control}, fixture)
        return extra_state(driver, state)
    previous, failure = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = FIRST.live.native_diplomacy(driver)
        try:
            if (native["modal"], native["session"]) != (1, 0):
                raise VisionError("Original Probe Team popup has not settled")
            raw = ORIGINAL.native(driver)
            if raw["turn"] != 1:
                raise ProtocolError("Original Probe Team research mission advanced the year")
            world, context = probe.probe_state(driver, raw, fixture)
            if context["map_mode"] != 1 or context["selected_native_slot"] != control["selection"]:
                raise VisionError("Original Probe Team selection did not settle")
            with vision.Image.open(frame) as screenshot:
                image = screenshot.convert("RGB")
            if image.size != (1024, 768):
                raise ProtocolError("Original Probe Team research mission requires a 1024x768 viewport")
            measure = {"selected": selected_paint, "extraction": extraction_paint, "acquisition": active.acquisition}[phase]
            world.update(diplomacy=native, probe_context=context,
                         probe_ui=dict(measure(vision, image), view=phase, space=probe.SPATIAL.VIEWPORT_SPACE,
                                       size=list(image.size)))
            world = extra_state(driver, world)
            if world == previous:
                return world
            previous = world
        except VisionError as error:
            failure, previous = error, None
        time.sleep(.25)
    raise ProtocolError(f"Original Probe Team research phase did not settle at {frame}: {failure}")


def verify_research(points, events):
    states = [point["state"] for point in points]
    first, extraction, acquisition, final = states[0], states[2], states[3], states[-1]
    for state in (extraction, acquisition):
        if state["probe_context"]["probe"]["probe_action"] != 1:
            raise ProtocolError("Original Probe Team did not run the research mission")
    for index, state in enumerate(states):
        if any(state[field] != first[field] for field in ("turn", "map", "players", "bases")):
            raise ProtocolError("Original research mission changed an unrelated roster or base field")
        expected_units = deepcopy(first["units"])
        if index >= 4:
            del expected_units[1]
            for slot, unit in enumerate(expected_units):
                unit["native_slot"] = slot
        if state["units"] != expected_units:
            raise ProtocolError("Original research mission did not account for all vehicles")
        ownership = deepcopy(first["research"])
        if index >= 3:
            ownership["player:1"]["owned_tech_ids"].append(TECHNOLOGY)
        if state["research"] != ownership or state["research_data"]["ownership_mask"] != (6 if index >= 3 else 4):
            raise ProtocolError("Original research mission did not account for ownership of Doctrine: Loyalty")
        if state["diplomacy"]["relationships"] != first["diplomacy"]["relationships"]:
            raise ProtocolError("Original research mission changed an unrelated energy or relationship field")
        side_flags = state["base_state_flags"]["bases"]
        baseline = first["base_state_flags"]["bases"]
        if side_flags[:1] + side_flags[2:] != baseline[:1] + baseline[2:]:
            raise ProtocolError("Original research mission changed an unrelated base flag")
    required = ["probe", "technology-achieved", "technology-ownership-write", "vehicle-remove"]
    if ([event["kind"] for event in events] != required
            or [event["ownership_mask"] for event in events] != [4, 4, 6, 6]
            or any((event["turn"], event["active"], event["unit_count"]) != (1, 1, 8) for event in events)):
        raise ProtocolError(f"Original research mission did not emit ordered acquisition and removal: {events}")
    entry, achieved, owned, removal = events
    team = {"slot": 1, "owner": 1, "x": 1, "y": 5, "prototype_id": 6, "mission_id": 1}
    if ((entry["target_base"], entry["target_vehicle"], entry["toggle"]) != (1, -1, 1)
            or (achieved["faction"], achieved["technology"]) != (1, TECHNOLOGY)
            or owned["unit"] != team or removal["unit"] != team):
        raise ProtocolError("Original research event did not bind the staged Probe Team and Hive base")
    final["probe_mission"] = {"mission": "procure-research-data", "target_base": "base:player:2:1:3:0",
                              "technology": {"id": TECHNOLOGY, "name": "Doctrine: Loyalty"},
                              "lost_unit": probe.UNIT_ID, "events": events}


def capture(args, case, directory, prior_case, prior):
    if case["input"]["fixture"]["reference_case"] != prior_case["id"]:
        raise ProtocolError("Original Probe Team research mission lacks its declared preceding encounter")
    fixture = prior_case["input"]["fixture"]
    observer = ORIGINAL.base.FactionVision()
    vision = ORIGINAL.transport.base.ContextVision()
    driver = None
    try:
        driver = ResearchProbeDriver(args.assets, args.wine, directory)
        game = driver.work / "game"
        maps = game / "maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        data = ORIGINAL.base.arid_map()
        (maps / "PLANET.MP").write_bytes(data)
        faction_hash = probe.source_bonus(game, fixture)
        ORIGINAL.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        for index, action in enumerate(prior_case["input"]["actions"][:5]):
            identity, kind, control = action["id"], action["kind"], action["args"]
            if kind == "stage-probe-position":
                probe.stage_probe(driver, fixture)
            if kind == "approach-rival-base":
                driver.arm_after_hold(1)
            if "key" in control:
                ORIGINAL.base.raw_key(driver, control["key"])
            state = probe.observe(driver, vision, directory / f"prefix-{identity}.png", action, fixture)
            if state != prior["checkpoints"][index]["state"]:
                raise ProtocolError(f"Original Probe Team research mission prefix differs from frozen encounter at {identity}")
        points = [{"id": "mission-menu", "after_action": "mission-menu",
                   "state": extra_state(driver, state)}]
        for action in case["input"]["actions"][1:]:
            identity, control = action["id"], action["args"]
            if "click" in control:
                driver.click(*control["click"])
            else:
                ORIGINAL.base.raw_key(driver, control["key"])
            state = observe(driver, vision, directory / f"{identity}.png", control, fixture)
            points.append({"id": identity, "after_action": identity, "state": state})
            (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        verify_research(points, driver.finish())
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
        raise ProtocolError("Undeclared original Probe Team research mission input")
    case, = request["cases"]
    prior_suite = read_json(probe.CASES)
    prior_case, = prior_suite["cases"]
    prior = validate_observations(read_json(BASELINE), prior_suite)[prior_case["id"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="probe-research-data-", dir=args.artifacts))
    metadata, output = capture(args, case, directory, prior_case, prior)
    if fingerprint() != initial:
        raise ProtocolError("Original Probe Team research recorder changed during capture")
    write_response(dict(metadata, contract=ALGORITHM, profile=case["input"]["fixture"]["profile"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Probe Team research mission failed: {error}", file=sys.stderr)
        raise
