#!/usr/bin/env python3
"""Observe the original Drain Energy Reserves mission from the same Probe Team encounter."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import probe_infiltration_original as probe
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/probe-drain-energy.json"
BASELINE = DIRECTORY / "observations/smacx-gog-2.0-probe-infiltration.json"
WINDOWS_HELPER = DIRECTORY / "probe_drain_energy_win.py"
ORIGINAL = probe.ORIGINAL
FIRST = probe.first
BASE_STATE_OFFSET = 48


def fingerprint():
    digest = hashlib.sha256(probe.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, BASELINE, WINDOWS_HELPER):
        digest.update(source.read_bytes())
    return digest.hexdigest()


class EnergyProbeDriver(probe.ProbeDriver):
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


def base_flags(driver, state):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        rows = []
        for base in state["bases"]:
            address = FIRST.units.BASE_TABLE + FIRST.units.BASE_STRIDE * base["native_slot"] + BASE_STATE_OFFSET
            rows.append({"id": base["id"], "owner": base["owner"], "state_flags": memory.image_word(address)})
        return {"bases": rows}
    finally:
        memory.close()


def selected_paint(vision, image):
    if [index for index in range(6) if image.getpixel((818, 357 + 22 * index))[1] > 125] != [3]:
        raise VisionError("Original Drain Energy Reserves row is not focused")
    body = probe.COMBAT.setup.contrasted(vision.vision, image, (380, 214, 825, 240), dark=False)
    if "LINKED TO THE HIVE NETWORK" not in body:
        raise VisionError("Original Probe Team menu no longer shows the Hive network")
    row = probe.COMBAT.setup.contrasted(vision.vision, image, (184, 414, 480, 432), dark=True)
    if row != probe.MISSIONS[3]:
        raise VisionError("Original focused Probe Team mission label differs")
    bounds = probe.COMBAT.locations.measure_filled_control(image, 180, 840, 423, (410, 436))
    return {"selected": 3, "mission": {"label": row, "bounds": bounds},
            "controls": [probe.dark_control(vision, image, region, name) for region, name in (
                ((180, 485, 509, 510), "OK"), ((511, 485, 841, 510), "CANCEL"),
            )]}


def transfer_paint(vision, image):
    header, count, target = (403, 257, 619, 279), (384, 285, 850, 309), (382, 313, 730, 335)
    phrases = [probe.COMBAT.setup.contrasted(vision.vision, image, box, dark=False) for box in (header, count, target)]
    amount = re.search(r"DRAINED\s+(\d+)\s+ENERGY", phrases[1])
    if phrases[0] != "OPERATIONS DIRECTOR" or amount is None or "HIVE ENERGY GRID" not in phrases[2]:
        raise VisionError("Original positive Hive drain report is not visible")
    measure = lambda role, label, box: probe.COMBAT.glyph_element(image, role, label, box, probe.COMBAT.DIALOG_INK)
    return {"caption": measure("caption", phrases[0], header), "energy_drained": int(amount[1]),
            "transfer_bounds": measure("transfer", "DRAINED ENERGY", count)["bounds"],
            "target": measure("target", "HIVE ENERGY GRID", target),
            "controls": [probe.dark_control(vision, image, (180, 418, 842, 445), "OK")]}


def observe(driver, vision, frame, control, fixture):
    phase = control["view"]
    if phase in ("map", "loss"):
        state = probe.observe(driver, vision, frame, {"args": control}, fixture)
        return dict(state, base_state_flags=base_flags(driver, state))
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
                raise ProtocolError("Original Probe Team drain advanced the year")
            world, context = probe.probe_state(driver, raw, fixture)
            if context["map_mode"] != 1 or context["selected_native_slot"] != control["selection"]:
                raise VisionError("Original Probe Team selection did not settle")
            with vision.Image.open(frame) as screenshot:
                image = screenshot.convert("RGB")
            if image.size != (1024, 768):
                raise ProtocolError("Original Probe Team drain requires a 1024x768 viewport")
            paint = selected_paint(vision, image) if phase == "selected" else transfer_paint(vision, image)
            world.update(diplomacy=native, probe_context=context, base_state_flags=base_flags(driver, world),
                         probe_ui=dict(paint, view=phase, space=probe.SPATIAL.VIEWPORT_SPACE, size=list(image.size)))
            if world == previous:
                return world
            previous = world
        except VisionError as error:
            failure, previous = error, None
        time.sleep(.25)
    raise ProtocolError(f"Original Probe Team drain phase did not settle at {frame}: {failure}")


def verify_drain(points, events):
    states = [point["state"] for point in points]
    first, result, final = states[0], states[2], states[-1]
    amount = result["probe_ui"]["energy_drained"]
    if amount != 5 or result["probe_context"]["probe"]["probe_action"] != 3:
        raise ProtocolError("Original Probe Team drain did not report the seeded five-credit result")
    for index, state in enumerate(states):
        if any(state[field] != first[field] for field in ("turn", "map", "players", "bases", "research")):
            raise ProtocolError("Original Probe Team drain changed an unrelated roster, base, or research field")
        expected_units = deepcopy(first["units"])
        if index >= 3:
            del expected_units[1]
            for slot, unit in enumerate(expected_units):
                unit["native_slot"] = slot
        if state["units"] != expected_units:
            raise ProtocolError("Original Probe Team drain did not account for all original vehicles")
        expected = deepcopy(first["diplomacy"]["relationships"])
        if index >= 2:
            expected["player:1"]["energy"] += amount
            expected["player:2"]["energy"] -= amount
        if state["diplomacy"]["relationships"] != expected:
            raise ProtocolError("Original Probe Team drain changed state outside the observed energy transfer")
        side_flags = state["base_state_flags"]["bases"]
        baseline = first["base_state_flags"]["bases"]
        if side_flags[:1] + side_flags[2:] != baseline[:1] + baseline[2:]:
            raise ProtocolError("Original Probe Team drain changed an unrelated base flag")
    if ([event["kind"] for event in events] != ["probe", "energy-write", "energy-write", "vehicle-remove"]
            or [event["energy"] for event in events] != [[11, 10], [11, 5], [16, 5], [16, 5]]
            or any(event["turn"] != 1 or event["active"] != 1 for event in events)):
        raise ProtocolError("Original Probe Team did not emit the ordered native energy transfer and removal")
    entry, debit, credit, removal = events
    if ((entry["target_base"], entry["target_vehicle"], entry["toggle"]) != (1, -1, 1)
            or (debit["owner"], credit["owner"]) != (2, 1)
            or any(event["unit"]["mission_id"] != 3 for event in (debit, credit, removal))
            or (removal["unit"]["slot"], removal["unit"]["owner"], removal["unit"]["prototype_id"]) != (1, 1, 6)):
        raise ProtocolError("Original energy transfer event did not bind the staged Probe Team and Hive base")
    final["probe_mission"] = {"mission": "drain-energy-reserves", "target_base": "base:player:2:1:3:0",
                              "energy_drained": amount, "lost_unit": probe.UNIT_ID, "events": events}


def capture(args, case, directory, prior_case, prior):
    if case["input"]["fixture"]["reference_case"] != prior_case["id"]:
        raise ProtocolError("Original Probe Team drain lacks its declared preceding encounter")
    fixture = prior_case["input"]["fixture"]
    observer = ORIGINAL.base.FactionVision()
    vision = ORIGINAL.transport.base.ContextVision()
    driver = None
    try:
        driver = EnergyProbeDriver(args.assets, args.wine, directory)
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
                raise ProtocolError(f"Original Probe Team drain prefix differs from frozen encounter at {identity}")
        points = [{"id": "mission-menu", "after_action": "mission-menu",
                   "state": dict(state, base_state_flags=base_flags(driver, state))}]
        for action in case["input"]["actions"][1:]:
            identity, control = action["id"], action["args"]
            if "click" in control:
                driver.click(*control["click"])
            else:
                ORIGINAL.base.raw_key(driver, control["key"])
            state = observe(driver, vision, directory / f"{identity}.png", control, fixture)
            points.append({"id": identity, "after_action": identity, "state": state})
            (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        verify_drain(points, driver.finish())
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
        raise ProtocolError("Undeclared original Probe Team energy drain input")
    case, = request["cases"]
    prior_suite = read_json(probe.CASES)
    prior_case, = prior_suite["cases"]
    prior = validate_observations(read_json(BASELINE), prior_suite)[prior_case["id"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="probe-drain-energy-", dir=args.artifacts))
    metadata, output = capture(args, case, directory, prior_case, prior)
    if fingerprint() != initial:
        raise ProtocolError("Original Probe Team drain recorder changed during capture")
    write_response(dict(metadata, contract=ALGORITHM, profile=case["input"]["fixture"]["profile"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Probe Team drain failed: {error}", file=sys.stderr)
        raise
