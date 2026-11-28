#!/usr/bin/env python3
"""Observe original targeted sabotage at the guarded Hive headquarters."""

import argparse
from copy import deepcopy
import hashlib
import json
import re
from pathlib import Path
import struct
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
CASES = DIRECTORY / "cases/probe-sabotage.json"
BASELINE = DIRECTORY / "observations/smacx-gog-2.0-probe-infiltration.json"
WINDOWS_HELPER = DIRECTORY / "probe_sabotage_win.py"
ORIGINAL = probe.ORIGINAL
FIRST = probe.first
BASE_FLAGS = 48
MINERALS = 64
FACILITIES = 140
MINERAL_MIRROR = 156
PHOTO_FRAME = {(35, 59, 34), (49, 78, 44)}
BLACK = {(0, 0, 0)}


def fingerprint():
    digest = hashlib.sha256(probe.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, BASELINE, WINDOWS_HELPER):
        digest.update(source.read_bytes())
    return digest.hexdigest()


class SabotageProbeDriver(probe.ProbeDriver):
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


def base_production(driver, world):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        result = []
        for base in world["bases"]:
            address = FIRST.units.BASE_TABLE + FIRST.units.BASE_STRIDE * base["native_slot"]
            record = memory.read(memory.address(address), MINERAL_MIRROR + 4)
            result.append({
                "id": base["id"], "owner": base["owner"],
                "state_flags": struct.unpack_from("<I", record, BASE_FLAGS)[0],
                "minerals": struct.unpack_from("<i", record, MINERALS)[0],
                "mineral_mirror": struct.unpack_from("<i", record, MINERAL_MIRROR)[0],
                "facility_ids": [bit for bit in range(96) if record[FACILITIES + bit // 8] & (1 << (bit % 8))],
            })
        return {"bases": result}
    finally:
        memory.close()


def paint_bounds(image, region, colors):
    return probe.SPATIAL.measure_bounds(image, region, colors.__contains__)


def contrast(vision, image, box, *, dark):
    return probe.COMBAT.setup.contrasted(vision.vision, image, box, dark=dark)


def text_element(image, identity, label, region):
    return probe.COMBAT.glyph_element(image, identity, label, region, probe.COMBAT.DIALOG_INK)


def menu_choice(vision, image, y, label, selected, end=795):
    region = (184, y - 9, end, y + 9)
    if label not in contrast(vision, image, region, dark=True):
        raise VisionError(f"Original Probe Team choice label {label!r} differs")
    bounds = probe.COMBAT.locations.measure_filled_control(image, 180, 840, y, (y - 13, y + 13))
    if (image.getpixel((818, y))[1] > 125) != selected:
        raise VisionError("Original Probe Team choice focus differs")
    ink = paint_bounds(image, (184, y - 8, 795, y + 10), BLACK)
    return {"label": label, "bounds": bounds, "glyph_bounds": ink, "selected": selected}


def require_text(vision, image, fragments, regions):
    result = []
    for index, (label, region) in enumerate(zip(fragments, regions, strict=True)):
        if label not in contrast(vision, image, region, dark=False):
            raise VisionError(f"Original Sabotage dialog did not show {label!r}")
        result.append(text_element(image, f"message-{index + 1}", label, region))
    return result


def odds(vision, image, box):
    values = [int(value) for value in re.findall(r"(-?\d+)%", contrast(vision, image, box, dark=True))]
    if len(values) != 2:
        raise VisionError("Original Sabotage row did not show two percentages")
    return values


def paint_dialog(vision, image, control):
    phase = control["view"]
    selected = control.get("row")
    main = phase == "mission-selected"
    caption_box = (403, 188, 625, 212) if main else (403, 257, 619, 279)
    if contrast(vision, image, caption_box, dark=False) != "OPERATIONS DIRECTOR":
        raise VisionError("Original Operations Director has not appeared")
    result = {"caption": text_element(image, "caption", "OPERATIONS DIRECTOR", caption_box)}
    if phase == "target":
        message_regions = ((176, 287, 848, 311), (176, 311, 848, 333))
    elif main:
        message_regions = ((380, 214, 842, 241), (384, 239, 847, 258))
    else:
        message_regions = ((384, 287, 847, 311), (384, 311, 847, 333))
    messages = {
        "mission-selected": ("LINKED TO THE HIVE NETWORK", "INSTRUCTIONS"),
        "scope": ("TARGETTED VIRUS", "SUFFICIENT"),
        "target": ("ENTERED THE COMPOUND", "TARGET"),
        "security": ("HIVE HEADQUARTERS", "SECURITY INTERLOCKS"),
        "compromised": ("PROBE TEAM HAS BEEN COMPROMISED", "ELIMINATED"),
    }
    result["messages"] = require_text(vision, image, messages[phase], message_regions)
    caption_frame = (174, 184, 849, 212) if main else (174, 256, 849, 285)
    message_frame = {
        "mission-selected": (382, 214, 849, 265),
        "target": (176, 285, 848, 335),
    }.get(phase, (382, 285, 849, 338))
    result["caption_frame"] = paint_bounds(image, caption_frame, PHOTO_FRAME)
    result["message_frame"] = paint_bounds(image, message_frame, PHOTO_FRAME)
    if phase != "target":
        portrait_region = (176, 214, 379, 337) if main else (176, 286, 379, 410)
        result["illustration_paint"] = probe.SPATIAL.measure_bounds(
            image, portrait_region, lambda pixel: pixel[0] >= 65 and pixel[0] > pixel[2] + 8,
        )
    menus = {
        "mission-selected": ([357 + 22 * index for index in range(6)], probe.MISSIONS),
        "scope": ([429, 451], ("JUST STIR THINGS UP IN THERE", "HAVE A SPECIFIC TARGET IN MIND")),
        "target": ([350, 372, 394], ("PERIMETER DEFENSE", "SCOUT PATROL (PRODUCTION)", "ATTEMPT TO ABORT MISSION")),
        "security": ([429, 451], ("ABORT MISSION", "PROCEED TO VIRAL ACTIVATION")),
        "compromised": ([], ()),
    }
    rows, labels = menus[phase]
    result["choices"] = [
        menu_choice(vision, image, y, label, index == selected, 498 if phase == "security" and index == 1 else 795)
        for index, (y, label) in enumerate(zip(rows, labels, strict=True))
    ]
    if phase == "scope":
        for y, left, row in zip(rows, (365, 397), result["choices"], strict=True):
            row["percentages"] = odds(vision, image, (left, y - 6, 544, y + 10))
    if phase == "security":
        warning = result["choices"][1]
        numbers = odds(vision, image, (506, 444, 584, 460))
        minus = paint_bounds(image, (540, 447, 548, 458), BLACK)
        if minus != [543, 453, 548, 455] or numbers != [0, 50]:
            raise VisionError("Original HQ warning did not show the observed negative second percentage")
        warning.update(percentages=[numbers[0], -numbers[1]], minus_glyph=minus)
    controls = {
        "mission-selected": (((180, 485, 509, 510), "OK"), ((511, 485, 841, 510), "CANCEL")),
        "scope": (((180, 468, 841, 497), "OK"),),
        "target": (((180, 410, 841, 437), "OK"),),
        "security": (((180, 468, 841, 497), "OK"),),
        "compromised": (((180, 416, 842, 446), "OK"),),
    }
    result["controls"] = [probe.dark_control(vision, image, box, name) for box, name in controls[phase]]
    return result


def observe(driver, vision, frame, control, fixture):
    phase = control["view"]
    if phase == "map":
        state = probe.observe(driver, vision, frame, {"args": control}, fixture)
        return dict(state, sabotage_bases=base_production(driver, state))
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
                raise ProtocolError("Original Probe Team sabotage advanced the year")
            world, context = probe.probe_state(driver, raw, fixture)
            if context["map_mode"] != 1 or context["selected_native_slot"] != control["selection"]:
                raise VisionError("Original Probe Team selection did not settle")
            with vision.Image.open(frame) as screenshot:
                image = screenshot.convert("RGB")
            if image.size != (1024, 768):
                raise ProtocolError("Original Probe Team sabotage requires a 1024x768 viewport")
            world.update(diplomacy=native, probe_context=context, sabotage_bases=base_production(driver, world),
                         probe_ui=dict(paint_dialog(vision, image, control), view=phase,
                                       space=probe.SPATIAL.VIEWPORT_SPACE, size=list(image.size)))
            if world == previous:
                return world
            previous = world
        except VisionError as error:
            failure, previous = error, None
        time.sleep(.25)
    raise ProtocolError(f"Original Probe Team sabotage phase did not settle at {frame}: {failure}")


def verify_sabotage(points, events):
    states = [point["state"] for point in points]
    first, final = states[0], states[-1]
    for index, state in enumerate(states):
        if any(state[field] != first[field] for field in ("turn", "map", "players", "bases", "research", "sabotage_bases")):
            raise ProtocolError("Original HQ sabotage changed a guarded map, base or research field")
        if state["diplomacy"]["relationships"] != first["diplomacy"]["relationships"]:
            raise ProtocolError("Original HQ sabotage changed an observed treasury or relationship field")
        expected_units = deepcopy(first["units"])
        if index == len(states) - 1:
            del expected_units[1]
            for slot, unit in enumerate(expected_units):
                unit["native_slot"] = slot
        if state["units"] != expected_units:
            raise ProtocolError("Original HQ sabotage did not account for all vehicles")
    active = [state["probe_context"]["probe"]["probe_action"] for state in states[:-1]]
    if active != [0, 0, 2, 2, 10, 10, 10, 10, 10]:
        raise ProtocolError(f"Original HQ sabotage values differed through the modal chain: {active}")
    if ([event["kind"] for event in events] != ["probe", "vehicle-remove"]
            or any((event["turn"], event["active"], event["unit_count"]) != (1, 1, 8) for event in events)):
        raise ProtocolError(f"Original HQ sabotage emitted an unexpected write or removal: {events}")
    entry, removal = events
    team = {"slot": 1, "owner": 1, "x": 1, "y": 5, "prototype_id": 6, "mission_id": 10, "sabotage_target_id": 0}
    if ((entry["target_base"], entry["target_vehicle"], entry["toggle"]) != (1, -1, 1)
            or entry["unit"] != dict(team, mission_id=0) or removal["unit"] != team
            or entry["stocks"] != removal["stocks"]):
        raise ProtocolError("Original HQ sabotage event did not bind the same Probe Team and intact Hive city")
    final["probe_mission"] = {"mission": "targeted-production-sabotage", "target_base": "base:player:2:1:3:0",
                              "target_project": "scout-patrol", "outcome": "team-compromised",
                              "lost_unit": probe.UNIT_ID, "events": events}


def capture(args, case, directory, prior_case, prior):
    if case["input"]["fixture"]["reference_case"] != prior_case["id"]:
        raise ProtocolError("Original Probe Team sabotage mission lacks its declared preceding encounter")
    fixture = prior_case["input"]["fixture"]
    observer = ORIGINAL.base.FactionVision()
    vision = ORIGINAL.transport.base.ContextVision()
    driver = None
    try:
        driver = SabotageProbeDriver(args.assets, args.wine, directory)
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
                raise ProtocolError(f"Original Probe Team sabotage prefix differs from frozen encounter at {identity}")
        points = [{"id": "mission-menu", "after_action": "mission-menu",
                   "state": dict(state, sabotage_bases=base_production(driver, state))}]
        for action in case["input"]["actions"][1:]:
            identity, control = action["id"], action["args"]
            if "click" in control:
                driver.click(*control["click"])
            else:
                ORIGINAL.base.raw_key(driver, control["key"])
            state = observe(driver, vision, directory / f"{identity}.png", control, fixture)
            points.append({"id": identity, "after_action": identity, "state": state})
            (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        verify_sabotage(points, driver.finish())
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
        raise ProtocolError("Undeclared original Probe Team sabotage mission input")
    case, = request["cases"]
    prior_suite = read_json(probe.CASES)
    prior_case, = prior_suite["cases"]
    prior = validate_observations(read_json(BASELINE), prior_suite)[prior_case["id"]]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="probe-sabotage-", dir=args.artifacts))
    metadata, output = capture(args, case, directory, prior_case, prior)
    if fingerprint() != initial:
        raise ProtocolError("Original Probe Team sabotage recorder changed during capture")
    write_response(dict(metadata, contract=ALGORITHM, profile=case["input"]["fixture"]["profile"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Probe Team sabotage mission failed: {error}", file=sys.stderr)
        raise
