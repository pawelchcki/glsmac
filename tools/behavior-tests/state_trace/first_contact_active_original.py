#!/usr/bin/env python3
"""Observe the original first Hive call through one completed technology exchange."""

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
from state_trace import base_operations_locations_original as report, first_contact_original as first
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/first-contact-active-channel.json"
BASELINE = DIRECTORY / "observations/smacx-gog-2.0-first-contact.json"
EXCHANGE_STATUS = 0x01000000
TECH_CHOICES = (
    ("decline-exchange", "OUTOFTHEQUESTION"),
    ("accept-exchange", "THATISSATISFACTORY"),
    ("consult-datalinks", "CONSULTTHEDATALINKS"),
)
MAP_CHOICES = (
    ("keep-maps-private", "MAPSAREHIGHLYCLASSIFIED"),
    ("exchange-maps", "SEEMSPRUDENT"),
    ("consult-datalinks", "CONSULTTHEDATALINKS"),
)


def fingerprint():
    digest = hashlib.sha256(first.fingerprint().encode("ascii"))
    digest.update(report.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, BASELINE):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def normalized(text):
    return re.sub(r"[^A-Z0-9]", "", text)


def paint_rows(image, ocr, selection, choices):
    rows = []
    for index, (identity, fragment) in enumerate(choices):
        y = 305 + index * 22
        bounds = first.spatial.measure_bounds(image, (207, y - 1, 812, y + 21), first.spatial.CONTROL_FILL.__contains__)
        mask = first.hud.black_label(image, bounds, ocr)
        if mask is None:
            raise VisionError("Original exchange row has no text")
        readings = [normalized(ocr.text(mask.resize((mask.width * scale, mask.height * scale),
                                                     ocr.Image.Resampling.LANCZOS))) for scale in (3, 4, 5)]
        if sum(fragment in reading for reading in readings) < 2:
            raise VisionError(f"Original exchange choice was not readable: {readings}")
        x, top, right, bottom = bounds
        ink = first.spatial.measure_bounds(image, (x + 2, top + 2, right - 2, bottom - 2), lambda pixel: not any(pixel))
        highlighted = image.getpixel((right - 8, top + 6)) in first.hud.SELECTION_FACE
        if highlighted != (selection == index):
            raise VisionError("Original exchange painted highlight differs from selected row")
        rows.append({"id": identity, "index": index, "bounds": bounds, "glyph_bounds": ink, "highlighted": highlighted})
    return rows


def acquisition(vision, image):
    heading = report.text_geometry(image, vision.vision, (268, 93, 741, 129), (104, 140, 196))
    tech = report.text_geometry(image, vision.vision, (315, 132, 702, 177), (218, 134, 119))
    if normalized(heading["text"]) != "WEHAVEACQUIREDTECHNOLOGY" or normalized(tech["text"]) != "DOCTRINELOYALTY":
        raise VisionError("Original Doctrine: Loyalty acquisition notice is not ready")
    button = first.spatial.measure_bounds(image, (249, 645, 775, 675), first.spatial.CONTROL_FILL.__contains__)
    x, y, right, bottom = button
    label = report.text_geometry(image, vision.vision, (x + 3, y + 3, right - 3, bottom - 3), (0, 0, 0))
    if label["text"] != "OK":
        raise VisionError("Original acquisition acknowledgment is missing")
    return {"title": "WE HAVE ACQUIRED TECHNOLOGY", "technology": "DOCTRINE: LOYALTY",
            "title_bounds": heading["bounds"], "technology_bounds": tech["bounds"],
            "ok": {"label": label["text"], "bounds": button, "glyph_bounds": label["bounds"]}}


def dialog(vision, image, action):
    control = action["args"]
    phase = control["view"]
    if image.size != (1024, 768):
        raise ProtocolError("Original first contact requires the declared viewport")
    if phase == "acquisition":
        return dict(acquisition(vision, image), view=phase, space=first.spatial.VIEWPORT_SPACE, size=list(image.size))
    heading = first.live.text(image, vision.vision, (420, 111, 607, 129))
    expected = "HIVE - MAGNANIMOUS" if phase == "map-offer" else "HIVE - NONCOMMITTAL"
    if heading != expected:
        raise VisionError(f"Original opened Hive portrait heading differs: {heading}")
    count, selected = first.live.choice_state(image)
    if (count, selected) != (0 if phase == "greeting" else 3, control.get("selection")):
        raise VisionError("Original opened-channel choice selection has not settled")
    heading_bounds = first.spatial.measure_bounds(
        image, (420, 111, 607, 129), lambda pixel: pixel[2] > 80 and pixel[2] > pixel[0] + 20,
    )
    if phase == "map-offer":
        wanted = ((158, "EXCHANGE CARTOGRAPHIC INFORMATION"),)
    elif phase == "tech-barter":
        wanted = ((198, "DOCTRINE: LOYALTY"), (218, "CENTAURI ECOLOGY"))
    else:
        wanted = first.live.TOPICS[phase]
    topics = []
    for y, fragment in wanted:
        row = first.live.text(image, vision.vision, (345, y, 815, y + 20))
        if normalized(fragment) not in normalized(row):
            raise VisionError(f"Original opened-channel text topic is not visible: {fragment}: {row}")
        topics.append(fragment)
    paint = first.hud.dialog_paint(image, vision.vision, "hive-greeting")
    if phase != "greeting":
        choices = TECH_CHOICES if phase == "tech-barter" else MAP_CHOICES
        paint["choices"] = paint_rows(image, vision.vision, selected, choices)
    return {"view": phase, "heading": heading, "heading_bounds": heading_bounds, "topics": topics,
            "selected": selected, "paint": paint, "space": first.spatial.VIEWPORT_SPACE, "size": list(image.size)}


def active_phase(driver, vision, frame, action, fixture):
    previous, failure = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        native = first.live.native_diplomacy(driver)
        try:
            if (native["modal"], native["session"], native["peer_slot"]) != (1, 1, 2):
                raise VisionError("Original Hive dialogue is not open")
            with vision.Image.open(frame) as screenshot:
                painted = dialog(vision, screenshot.convert("RGB"), action)
            if action["args"]["view"] != "acquisition":
                registered = first.hud.read_trees(driver)
                visible = [row for row in registered["popup_widgets"] if row["subtree_visible"]]
                if (not visible or visible[0]["id"] != "diplomacy-popup"
                        or registered["native_list"] != (None if painted["selected"] is None
                                                         else {"count": 3, "selected": painted["selected"]})):
                    raise VisionError("Original active-channel painted selection and native list disagree")
                painted["registry"] = {"popup": visible, "focused": registered["focused_widget"],
                                       "native_choices": registered["native_list"]}
            raw = first.original.native(driver)
            if raw["turn"] != 1:
                raise ProtocolError("Original active channel advanced the year")
            world = first.stock.colony_state(driver, raw)
            contact = first.native_locations(driver, world, fixture)
            world.update(diplomacy=native, contact_locations=contact, contact_ui=painted)
            if world == previous:
                return world
            previous = world
        except VisionError as error:
            failure, previous = error, None
        time.sleep(.25)
    raise ProtocolError(f"Original active channel did not settle at {frame}: {failure}")


def verify_exchange(points, events, baseline):
    states = [point["state"] for point in points]
    if states[:3] != [point["state"] for point in baseline["checkpoints"][:3]]:
        raise ProtocolError("Original active and close-channel routes differ before their actual choice")
    before = states[2]
    for index, state in enumerate(states[3:], start=3):
        if any(state[field] != before[field] for field in ("turn", "map", "players", "bases", "units", "contact_locations")):
            raise ProtocolError("Original technology exchange changed the unrelated world")
        research = deepcopy(before["research"])
        relations = deepcopy(before["diplomacy"]["relationships"])
        if index >= 6:
            for owner, peer in ((1, 2), (2, 1)):
                name = f"player:{owner}"
                research[name]["owned_tech_ids"] = [6, 43]
                relations[name]["status"][peer] = EXCHANGE_STATUS
                relations[name]["agenda"][peer] = 384
        if index == 7:
            relations["player:2"]["friction"][1] = 0
        if state["research"] != research or state["diplomacy"]["relationships"] != relations:
            raise ProtocolError("Original exchange ownership or unrelated relationship fields differ")
    if ([event["kind"] for event in events[:2]] != ["encounter", "communicate"]
            or any(event["kind"] != "contact-status-write" for event in events[2:])
            or events[-1]["pair_status"] != [EXCHANGE_STATUS, EXCHANGE_STATUS]
            or any(event["turn"] != 1 or event["active"] != 1 for event in events)):
        raise ProtocolError("Original native first-contact exchange events did not settle")
    states[-1]["first_contact_trace"] = {"events": events}


def capture(args, case, directory):
    fixture = case["input"]["fixture"]
    original_cases = read_json(first.CASES)
    records = validate_observations(read_json(BASELINE), original_cases)
    original_case, = original_cases["cases"]
    original_fixture = original_case["input"]["fixture"]
    if dict(fixture, profile=original_fixture["profile"]) != original_fixture:
        raise ProtocolError("Original active-channel fixture must match the original encounter")
    observer = first.original.base.FactionVision()
    vision = first.original.transport.base.ContextVision()
    driver = None
    try:
        driver = first.ContactDriver(args.assets, args.wine, directory)
        maps = driver.work / "game/maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = first.original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        initial = first.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        points = []
        for index, action in enumerate(case["input"]["actions"]):
            identity, kind, control = action["id"], action["kind"], action["args"]
            if kind == "stage-foreign-placement":
                first.stage_hidden_scout(driver, initial, fixture)
            if kind == "move-human-scout":
                driver.arm_after_hold(0)
            if "key" in control:
                first.original.base.raw_key(driver, control["key"])
            reader = first.observe if index < 3 else active_phase
            state = reader(driver, vision, directory / f"{identity}.png", action, fixture)
            points.append({"id": identity, "after_action": identity, "state": state})
            (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")
        verify_exchange(points, driver.finish(), records[original_case["id"]])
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
        raise ProtocolError("Undeclared original first-contact exchange input")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="active-first-contact-", dir=args.artifacts))
    metadata, output = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError("Original active-channel recorder changed during capture")
    write_response(dict(metadata, contract=ALGORITHM, profile=case["input"]["fixture"]["profile"], adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original active channel failed: {error}", file=sys.stderr)
        raise
