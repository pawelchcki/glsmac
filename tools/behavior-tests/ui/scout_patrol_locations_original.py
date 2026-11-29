#!/usr/bin/env python3
"""Record the original Patrol command, drag arrow and round trip."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from state_trace import workshop_deep_radar_original as anchors
from ui import energy_market_original as market
from ui import ingame_menu_locations_original as menus
from ui import spatial
from ui.vision import VisionError


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/scout-patrol-locations.json"
CONTRACT = "ui.scout_patrol_locations.v1"
SIZE = (1024, 768)


def mouse(driver, *args):
    subprocess.run(["xdotool", *(str(arg) for arg in args)], env=driver.env, check=True, timeout=15)


def read_state(driver):
    world = original.native(driver)
    camera, selection, _ = anchors.camera_and_selection(driver, world)
    diplomatic = market.diplomacy.native_diplomacy(driver)
    return world, camera, selection, diplomatic


def pixel_for(tile, camera):
    if camera[0] != 0 or camera[7:] != [96, 48, 48, 24]:
        raise ProtocolError("Original Patrol observer requires the default projection")
    left, top, offset_x, offset_y = camera[3:7]
    return [offset_x + (tile[0] - left) * camera[8], offset_y + (tile[1] - top) * camera[10]]


def measure_arrow(image, start, destination):
    sx, sy = start
    dx, dy = destination
    area = (min(sx, dx) - 6, min(sy, dy) - 6, max(sx, dx) + 7, max(sy, dy) + 7)
    ink = (0, 255, 0)
    delta_x, delta_y = dx - sx, dy - sy
    tolerance = 3 * max(abs(delta_x), abs(delta_y))
    # Restrict the color measurement to the direct drag segment. The Scout's
    # blinking marker uses the same green elsewhere in the search rectangle.
    hits = [(x, y) for y in range(area[1], area[3]) for x in range(area[0], area[2])
            if 2 * abs((x - sx) * delta_y - (y - sy) * delta_x) <= tolerance and image.getpixel((x, y)) == ink]
    if (len(hits) < 60 or not any(abs(x - dx) <= 4 and abs(y - dy) <= 4 for x, y in hits)
            or not any(abs(x - sx) <= 4 and abs(y - sy) <= 4 for x, y in hits)):
        raise VisionError("Original Patrol arrow does not connect the declared view positions")
    xs, ys = zip(*hits)
    return {"label": "Patrol preview arrow", "bounds": [min(xs), min(ys), max(xs) + 1, max(ys) + 1],
            "green_pixels": len(hits), "start_viewport_point": start, "destination_viewport_point": destination}


def wait(driver, vision, path, phase, expected, projection=None):
    previous, last = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(path)
        world, camera, selected, diplomatic = read_state(driver)
        actor = world["units"][0]
        actual = (world["turn"], actor["x"], actor["y"], actor["order_code"], actor["movement_spent"], selected)
        try:
            if actual != expected or diplomatic["modal"] or diplomatic["session"]:
                raise VisionError(f"Original Patrol actor or UI has not settled at {phase}: {actual}")
            with vision.Image.open(path) as source:
                image = source.convert("RGB")
            if image.size != SIZE:
                raise ProtocolError(f"Original Patrol viewport changed to {image.size}")
            paint = market.paint_map(image, vision.vision)
            if paint["mission_year"]["label"] != f"MISSION YEAR {2100 + world['turn']}":
                raise VisionError("Original Patrol HUD is still painting the previous turn")
            if paint["displayed_energy"]["value"] != diplomatic["relationships"]["player:1"]["energy"]:
                raise VisionError("Original Patrol HUD treasury is still painting the previous balance")
            if projection is not None:
                start, destination = (pixel_for(tile, camera) for tile in projection)
                paint["route_preview"] = measure_arrow(image, start, destination)
            point = {"id": phase, "world": world, "camera_fields": camera, "selected": selected,
                     "diplomacy": diplomatic, "paint": paint}
            if point == previous:
                return point
            previous = point
        except VisionError as issue:
            previous, last = None, issue
        time.sleep(.25)
    raise ProtocolError(f"Original Patrol checkpoint {phase} failed: {last}")


def capture(args, case, folder):
    route = case["input"]
    start, destination, mid = (route[name] for name in ("origin_tile", "destination_tile", "midpoint_tile"))
    if route != {"seed": 1, "origin_tile": [19, 67], "destination_tile": [17, 65], "midpoint_tile": [18, 66]}:
        raise ProtocolError("Original Patrol fixture differs from the declared route")
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        menu = menus.glyphs.IngameMenuVision()
        close.callback(menu.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, folder)
        close.callback(driver.close)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.lower() == ".mp":
                path.unlink()
        (maps / "PLANET.MP").write_bytes(original.base.arid_map())
        opening = original.setup(driver, observer, vision, folder, route["seed"])
        driver.click(60, 540)
        parent = menus.settled(driver, menu, vision, folder / "menu.png", "menu")
        action, = (row for row in parent["headers"] if row["label"] == "ACTION")
        market.click(driver, action["bounds"])
        child = menus.settled(driver, menu, vision, folder / "action.png", action["index"])
        patrol, = (row for row in child["child"]["rows"] if row.get("label") == "PATROL")
        if original.native(driver) != opening:
            raise ProtocolError("Original Action menu inspection changed world state")
        market.click(driver, patrol["bounds"])
        results = [{"id": "action-menu", "menu": child, "world": opening}]

        def observe(phase, turn, tile, order, spent, selected, projection=None):
            point = wait(driver, vision, folder / f"{phase}.png", phase,
                         (turn, *tile, order, spent, selected), projection)
            results.append(point)
            (folder / "progress.json").write_text(json.dumps([row["id"] for row in results]) + "\n")
            return point

        ready = observe("patrol-mode", 1, start, 0, 0, [1, 0])
        camera = ready["camera_fields"]
        mouse(driver, "mousemove", *pixel_for(start, camera), "mousedown", 1)
        try:
            time.sleep(.4)
            mouse(driver, "mousemove", *pixel_for(destination, camera))
            observe("drag-preview", 1, start, 0, 0, [1, 0], (start, destination))
        finally:
            mouse(driver, "mouseup", 1)
        current = observe("outbound-first-step", 1, mid, 24, 3, [0, -1])
        for phase, turn, tile, order in (
            ("far-endpoint", 2, destination, 0), ("return-first-step", 3, mid, 24), ("home-endpoint", 4, start, 0),
        ):
            market.click(driver, current["paint"]["turn_complete"]["glyph_bounds"])
            current = observe(phase, turn, tile, order, 3, [0, -1])
        metadata = dict(driver.metadata)
        (folder / "native-and-paint-trace.json").write_text(json.dumps(results, indent=2) + "\n")
    hashed = sha256((original.fingerprint() + market.fingerprint() + anchors.fingerprint()).encode())
    for source in (Path(__file__), CASES, Path(menus.__file__), Path(menus.glyphs.__file__)):
        hashed.update(source.read_bytes())
    metadata.update({"adapter_sha256": hashed.hexdigest(), "contract": CONTRACT})
    return metadata, {"coordinate_space": spatial.VIEWPORT_SPACE, "viewport_size": list(SIZE), "trace": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Scout Patrol location case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="original-scout-patrol-", dir=args.artifacts))
    metadata, result = capture(args, case, folder)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
