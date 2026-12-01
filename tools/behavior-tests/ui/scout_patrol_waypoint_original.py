#!/usr/bin/env python3
"""Observe original Scout Patrol with and without a waypoint."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import scout_patrol_locations_original as patrol


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/scout-patrol-waypoint.json"
CONTRACT = "ui.scout_patrol_waypoint.v1"


def capture(args, case, folder):
    route = case["input"]
    start, finish, waypoint = (route[k] for k in ("origin_tile", "destination_tile", "waypoint_tile"))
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
        world = patrol.original.setup(driver, observer, vision, folder, route["seed"])
        driver.click(60, 540)
        parent = patrol.menus.settled(driver, menu, vision, folder / "menu.png", "menu")
        action, = (row for row in parent["headers"] if row["label"] == "ACTION")
        patrol.market.click(driver, action["bounds"])
        child = patrol.menus.settled(driver, menu, vision, folder / "action.png", action["index"])
        command, = (row for row in child["child"]["rows"] if row.get("label") == "PATROL")
        if patrol.original.native(driver) != world:
            raise ProtocolError("Original waypoint menu inspection changed world state")
        patrol.market.click(driver, command["bounds"])
        results = [{"id": "action-menu", "menu": child, "world": world}]

        def observe(phase, expected, projection=None, extra_segments=()):
            frame = folder / f"{phase}.png"
            point = patrol.wait(driver, vision, frame, phase, expected, projection)
            if extra_segments:
                with vision.Image.open(frame) as source:
                    image = source.convert("RGB")
                camera = point["camera_fields"]
                point["paint"]["additional_preview_segments"] = [
                    patrol.measure_arrow(image, patrol.pixel_for(a, camera), patrol.pixel_for(b, camera))
                    for a, b in extra_segments
                ]
            results.append(point)
            (folder / "native-and-paint-trace.json").write_text(json.dumps(results, indent=2) + "\n")
            return point

        before = (1, *start, 0, 0, [1, 0])
        ready = observe("patrol-mode", before)
        camera = ready["camera_fields"]
        patrol.mouse(driver, "mousemove", *patrol.pixel_for(start, camera), "mousedown", 1)
        try:
            time.sleep(.4)
            if waypoint is None:
                patrol.mouse(driver, "mousemove", *patrol.pixel_for(finish, camera))
                observe("drag-preview", before, (start, finish))
            else:
                patrol.mouse(driver, "mousemove", *patrol.pixel_for(waypoint, camera))
                observe("waypoint-preview", before, (start, waypoint))
                # Preserve the held left button so Space marks the previewed tile.
                patrol.mouse(driver, "key", "space")
                observe("waypoint-marked", before, (start, waypoint))
                patrol.mouse(driver, "mousemove", *patrol.pixel_for(finish, camera))
                observe("drag-preview", before, (start, finish), ((start, waypoint), (waypoint, finish)))
        finally:
            patrol.mouse(driver, "mouseup", 1)

        current = None
        for phase, turn, x, y, order in route["readbacks"]:
            if current is not None:
                patrol.market.click(driver, current["paint"]["turn_complete"]["glyph_bounds"])
            current = observe(phase, (turn, x, y, order, 3, [0, -1]))
        metadata = dict(driver.metadata)
    return metadata, {"coordinate_space": patrol.spatial.VIEWPORT_SPACE, "viewport_size": list(patrol.SIZE), "trace": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared Scout Patrol waypoint cases")
    args.artifacts.mkdir(parents=True, exist_ok=True)
    outputs, reference = [], None
    for case in request["cases"]:
        folder = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, folder)
        if reference is not None and metadata != reference:
            raise ProtocolError("Original waypoint runtime changed between cases")
        reference = metadata
        outputs.append({"id": case["id"], "status": "ok", "output": output})
    digest = sha256((patrol.original.fingerprint() + patrol.market.fingerprint() + patrol.anchors.fingerprint()).encode())
    for source in (Path(__file__), Path(patrol.__file__), CASES, Path(patrol.menus.__file__), Path(patrol.menus.glyphs.__file__)):
        digest.update(source.read_bytes())
    write_response(dict(reference, contract=CONTRACT, adapter_sha256=digest.hexdigest()), outputs)


if __name__ == "__main__":
    main()
