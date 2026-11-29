#!/usr/bin/env python3
"""Observe an original Patrol interruption and the Hive's next turn."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import first_contact_original as contact
from state_trace import workshop_amphibious_assault_original as placement
from ui import energy_market_victory_original as dialogs
from ui import scout_patrol_locations_original as patrol
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/scout-patrol-encounter.json"
CONTRACT = "ui.scout_patrol_encounter.v1"
HOME = [19, 67]
DETOUR = [19, 69]
HIVE_TILE = [20, 68]


def preview_arrow(image, start, aim):
    x0, y0 = start
    x1, y1 = aim
    dx, dy = x1 - x0, y1 - y0
    points = [(x, y) for x in range(x0, x1 + 1) for y in range(y0 - 2, y1 + 3)
              if abs(2 * ((x - x0) * dy - (y - y0) * dx)) <= 3 * dx
              and image.getpixel((x, y)) == (0, 255, 0)]
    if len(points) < 150 or points[0] != tuple(start) or x1 - points[-1][0] > 7:
        raise VisionError("Original aimed Patrol segment is absent")
    xs, ys = zip(*points)
    return {"label": "Patrol preview arrow", "bounds": [min(xs), min(ys), max(xs) + 1, max(ys) + 1],
            "start_viewport_point": start, "destination_viewport_point": aim,
            "last_green_viewport_point": list(points[-1])}


def raw_state(driver):
    world = patrol.original.native(driver)
    diplomacy = patrol.market.diplomacy.native_diplomacy(driver)
    memory = patrol.original.NativeMemory(driver)
    try:
        layout = patrol.anchors.hud.production
        selection = [memory.image_word(layout.MAP_MODE, signed=True), memory.image_word(layout.MAP_SELECTION, signed=True)]
    finally:
        memory.close()
    return {"world": world, "diplomacy": diplomacy, "selection": selection}


def at_tile(actors, tile):
    return [row for row in actors if [row["x"], row["y"]] == tile]


def encounter_paint(image, vision, state, selected):
    world, diplomacy = state["world"], state["diplomacy"]
    scout, = (unit for unit in world["units"] if unit["owner"] == 1)
    if ((diplomacy["modal"], diplomacy["session"], diplomacy["peer_slot"], state["selection"]) != (1, 1, 2, [1, 0])
            or (world["turn"], scout["x"], scout["y"], scout["order_code"], scout["movement_spent"])
            != (1, *DETOUR, 0, 3) or [row["owner"] for row in at_tile(world["units"], HIVE_TILE)] != [2]):
        raise VisionError("Original Patrol interruption has not settled at the Hive call")
    observed = contact.combat.read_incoming_call(vision, image)
    if observed["selected"] != selected or not all(expected in actual for expected, actual in
            zip(contact.CHOICES, observed["entries"], strict=True)):
        raise VisionError("Original Hive call options or selection have not settled")
    rows = observed["locations"]["elements"]
    if "CHAIRMAN YANG OF THE HIVE ON CHANNEL 10" not in rows[1]["label"]:
        raise VisionError("Original Hive caller or channel is unreadable")
    rows[1]["label"] = "Chairman Yang of the Hive, channel 10"
    for row, label in zip(rows[3:6], contact.CHOICES, strict=True):
        row["label"] = label
    return {"selected_index": selected, **observed["locations"]}


def capture_paint(image, vision, state):
    world, diplomacy = state["world"], state["diplomacy"]
    gaia = [unit for unit in world["units"] if unit["owner"] == 1]
    hive = [unit["owner"] for unit in at_tile(world["units"], HOME)]
    if (world["turn"] != 1 or len(world["bases"]) != 6 or at_tile(world["bases"], HOME) or hive != [2] or len(gaia) != 1
            or not world["players"][0]["alive"] or (diplomacy["modal"], diplomacy["session"]) != (1, 0)):
        raise VisionError("Original capital seizure has not settled")
    ink = {(92, 124, 188)}
    return {
        "caption": dialogs.caption(image, vision.vision, (400, 260, 620, 280), "SECURITY CHIEF", ink),
        "message": [dialogs.caption(image, vision.vision, (385, 285, 851, 311),
                                    "HIVE SEIZES GAIA'S LANDING! 5 ENERGY CREDITS DIVERTED FROM LOCAL", ink),
                    dialogs.caption(image, vision.vision, (385, 310, 851, 334), "NETS.", ink)],
        "ok": dialogs.button(image, vision.vision, (177, 416, 851, 447)),
    }


def eliminated(world, log):
    if (world["turn"] != 1 or world["players"][0]["alive"] or len(world["bases"]) != 6 or len(world["units"]) != 6
            or any(row["owner"] == 1 for row in world["bases"] + world["units"])):
        raise VisionError("Original faction elimination has not settled")
    if "Unhandled page fault" not in log.read_text(errors="replace"):
        raise VisionError("Original Wine compatibility boundary has not appeared")
    return {"runtime_diagnostic": "wine-unhandled-page-fault-after-original-elimination"}


def wait_boundary(driver, vision, folder, phase, read):
    previous, error = None, None
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        frame = folder / f"{phase}.png"
        driver.snapshot(frame)
        state = raw_state(driver)
        try:
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
            if image.size != patrol.SIZE:
                raise ProtocolError("Original Patrol encounter viewport differs")
            result = {"id": phase, **state, "paint": read(image, state)}
            if result == previous:
                return result
            previous = result
        except VisionError as issue:
            previous, error = None, issue
        time.sleep(.25)
    raise ProtocolError(f"Original Patrol encounter checkpoint {phase} failed: {error}")


def capture(args, case, folder):
    fixture = case["input"]
    with ExitStack() as close:
        observer = patrol.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = patrol.original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        menu = patrol.menus.glyphs.IngameMenuVision()
        close.callback(menu.close)
        driver = patrol.original.transport.base.ContextDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == ".mp":
                path.unlink()
        (maps / "PLANET.MP").write_bytes(patrol.original.base.arid_map())
        patrol.original.setup(driver, observer, vision, folder, fixture["seed"])
        placement.prepare_defender(driver, placement.clean.full_world(driver), fixture)
        world = patrol.original.native(driver)
        driver.click(60, 540)
        parent = patrol.menus.settled(driver, menu, vision, folder / "menu.png", "menu")
        action, = (row for row in parent["headers"] if row["label"] == "ACTION")
        patrol.market.click(driver, action["bounds"])
        child = patrol.menus.settled(driver, menu, vision, folder / "action.png", action["index"])
        order, = (row for row in child["child"]["rows"] if row.get("label") == "PATROL")
        if patrol.original.native(driver) != world:
            raise ProtocolError("Original Patrol encounter menu changed world state")
        patrol.market.click(driver, order["bounds"])
        points = [{"id": "action-menu", "menu": child, "world": world}]

        def add(point):
            points.append(point)
            (folder / "native-and-paint-trace.json").write_text(json.dumps(points, indent=2) + "\n")
            return point

        def boundary(phase, read):
            return add(wait_boundary(driver, vision, folder, phase, read))

        ready = add(patrol.wait(driver, vision, folder / "patrol-mode.png", "patrol-mode", (1, *HOME, 0, 0, [1, 0])))
        start = patrol.pixel_for(HOME, ready["camera_fields"])
        aim = patrol.pixel_for(fixture["destination_tile"], ready["camera_fields"])
        patrol.mouse(driver, "mousemove", *start, "mousedown", 1)
        try:
            time.sleep(.4)
            patrol.mouse(driver, "mousemove", *aim)

            def preview(image, state):
                if state["world"] != world or state["selection"] != [1, 0] or state["diplomacy"]["modal"]:
                    raise VisionError("Original Patrol preview changed the actor state before release")
                return preview_arrow(image, start, aim)

            boundary("drag-preview", preview)
        finally:
            patrol.mouse(driver, "mouseup", 1)
        boundary("hive-call", lambda image, state: encounter_paint(image, vision, state, 0))
        patrol.mouse(driver, "key", "Down")
        close_channel = boundary("close-channel-selected", lambda image, state: encounter_paint(image, vision, state, 1))
        ok, = (row for row in close_channel["paint"]["elements"] if row["id"] == "ok")
        patrol.market.click(driver, ok["bounds"])
        interrupted = add(patrol.wait(driver, vision, folder / "interrupted-map.png", "interrupted-map",
                                      (1, *DETOUR, 0, 3, [0, -1])))
        patrol.market.click(driver, interrupted["paint"]["turn_complete"]["glyph_bounds"])
        lost = boundary("hive-seizes-capital", lambda image, state: capture_paint(image, vision, state))
        patrol.market.click(driver, lost["paint"]["ok"]["bounds"])
        boundary("gaian-elimination", lambda image, state: eliminated(state["world"], folder / "original-driver.log"))
        metadata = dict(driver.metadata)
    return metadata, {"coordinate_space": patrol.spatial.VIEWPORT_SPACE, "viewport_size": list(patrol.SIZE), "trace": points}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Scout Patrol encounter case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="patrol-encounter-", dir=args.artifacts))
    metadata, output = capture(args, case, folder)
    digest = sha256((patrol.original.fingerprint() + patrol.market.fingerprint() + placement.fingerprint()).encode())
    for source in (Path(__file__), CASES, Path(patrol.__file__), Path(contact.__file__)):
        digest.update(source.read_bytes())
    write_response(dict(metadata, contract=CONTRACT, adapter_sha256=digest.hexdigest()),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
