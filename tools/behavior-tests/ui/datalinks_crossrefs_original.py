#!/usr/bin/env python3
"""Observe original Datalinks technology links, list scrolling, and Back history."""

import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import diplomacy_live_original as diplomacy
from ui import datalinks_locations_original as prior
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/datalinks-crossrefs.json"
BASE_CASES = prior.CASES
BASE_EVIDENCE = DIRECTORY / "observations/smacx-gog-2.0-datalinks-locations.json"
DATALINKS = 0x00703EA0
WINDOW_STATE = 0x9C
WINDOW_VISIBLE = 1
CATEGORY = 0x29DC
LIST_TOP = 0xF640
ARROW_HIGHLIGHT = {(84, 78, 153), (81, 136, 140), (78, 131, 135)}
DIAGRAM_HIGHLIGHT = {(0, 235, 0)}
DIAGRAM_CONTENT = {(104, 140, 196), (116, 156, 56), (88, 140, 44), (184, 192, 96),
                   (218, 134, 119), (232, 212, 140), (173, 196, 192)}
ORIGINAL = prior.original


def fingerprint():
    digest = hashlib.sha256(ORIGINAL.fingerprint().encode("ascii"))
    for source in (Path(__file__), CASES, BASE_CASES, BASE_EVIDENCE, Path(prior.__file__),
                   Path(prior.lab.__file__), Path(prior.spatial.__file__), Path(diplomacy.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def native_panel(driver):
    memory = ORIGINAL.NativeMemory(driver)
    try:
        visible = bool(memory.image_word(DATALINKS + WINDOW_STATE) & WINDOW_VISIBLE)
        if not visible:
            return {"visible": False}
        address = memory.address(DATALINKS + CATEGORY)
        category, article, *history, length, updating = struct.unpack("<24i", memory.read(address, 96))
        if not 0 <= length <= len(history):
            raise ProtocolError("Original Datalinks history length is outside its native buffer")
        address = memory.address(DATALINKS + LIST_TOP)
        top, visible_rows, count = struct.unpack("<3i", memory.read(address, 12))
        if not 0 <= top < count or not 0 < visible_rows <= count:
            raise VisionError("Original Datalinks native rows have not settled")
        return {"visible": True, "category": category, "article": article, "history": history[:length],
                "list_updating": updating, "list": {"top": top, "visible_rows": visible_rows, "count": count}}
    finally:
        memory.close()


def colored_outline(image, region, idle, highlight):
    colors = set(image.crop(region).getdata())
    return {"bounds": prior.paint(image, region, idle | highlight), "highlighted": bool(colors & highlight)}


def diagram_geometry(image, ocr, graph):
    card = colored_outline(image, (528, 81, 704, 395), prior.OUTLINE, DIAGRAM_HIGHLIGHT)
    x1, y1, x2, y2 = card["bounds"]
    card["content_bands"] = prior.color_bands(image, (x1 + 2, y1 + 2, x2 - 2, y2 - 2), DIAGRAM_CONTENT, gap=1)
    result = {"card": card}
    connectors = ((513, 67, 528, 484), (704, 67, 721, 484))
    for side, region in zip(("left", "right"), connectors, strict=True):
        buttons = []
        for bounds, glyphs in zip(graph[f"{side}_controls"], graph[f"{side}_glyphs"], strict=True):
            x1, y1, x2, y2 = bounds
            outline = colored_outline(image, (x1 - 3, y1 - 3, x2 + 3, y2 + 3),
                                      {(49, 78, 44)}, DIAGRAM_HIGHLIGHT)
            labels = [prior.lab.text_from_palette(image, ocr, line, prior.DARK_INK, (2, 3, 4))[0]
                      for line in glyphs]
            clipped = any(label.endswith("...") for label in labels)
            if clipped:
                labels = [label.rpartition(" ")[0] if label.endswith("...") else label for label in labels]
            buttons.append({"bounds": bounds, "frame": outline, "glyph_lines": glyphs,
                            "label_lines": labels, "clipped": clipped})
        result[side] = {"buttons": buttons, "connector": colored_outline(image, region, {(49, 78, 44)},
                                                                        DIAGRAM_HIGHLIGHT)}
    return result


def scroll_arrows(image):
    return {name: colored_outline(image, (320, top, 339, top + 20), prior.SCROLL_PAINT, ARROW_HIGHLIGHT)
            for name, top in (("up", 63), ("down", 468))}


def settled(driver, vision, frame, step):
    previous, error = None, None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            native = native_panel(driver)
            expected = "category" in step
            if native["visible"] != expected or native.get("list_updating"):
                raise VisionError("Original Datalinks native open or update state has not settled")
            with vision.Image.open(frame) as screenshot:
                if expected:
                    rgb = screenshot.convert("RGB")
                    panel = prior.read_screen(rgb, vision.vision)
                    arrows = scroll_arrows(rgb)
                    if (panel["library"]["title"], panel["article"]["title"]) != (step["category"], step["article"]):
                        raise VisionError("Original Datalinks category and article have not settled")
                    graph = panel["article"]["graph"]
                    if graph:
                        panel["cross_references"] = diagram_geometry(rgb, vision.vision, graph)
                else:
                    vision.require_text(screenshot, (785, 572, 1013, 598), "TURN COMPLETE")
                    panel = None
                    arrows = None
            observation = {"id": step["id"], "native": native, "panel": panel, "scroll_arrow_paint": arrows}
            if observation == previous:
                return observation
            previous = observation
        except VisionError as failure:
            previous, error = None, failure
        time.sleep(.25)
    raise ProtocolError(f"Original Datalinks did not settle at {frame}: {error}")


def capture(driver, observer, vision, case, directory, baseline):
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    map_data = ORIGINAL.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)
    world = ORIGINAL.setup(driver, observer, vision, directory, case["input"]["seed"])
    relationships = diplomacy.native_diplomacy(driver)["relationships"]
    trace = []
    for step in case["input"]["steps"]:
        for xy in step.get("clicks", []):
            driver.click(*xy)
        if park := step.get("park_pointer"):
            subprocess.run(["xdotool", "mousemove", *map(str, park)], env=driver.env, check=True, timeout=5)
        point = settled(driver, vision, directory / f"{step['id']}.png", step)
        with (directory / "native-progress.log").open("a") as log:
            print(step["id"], point["native"], file=log)
        if ORIGINAL.native(driver) != world or diplomacy.native_diplomacy(driver)["relationships"] != relationships:
            raise ProtocolError("Original Datalinks navigation changed the observed all-player world")
        trace.append(point)
    if world != baseline["world"] or trace[1]["panel"] != baseline["trace"][1]["panel"]:
        raise ProtocolError("Original Datalinks starting fixture disagrees with the frozen history observation")
    output = {"space": prior.spatial.VIEWPORT_SPACE, "size": list(prior.SIZE), "world": world,
              "relationships": relationships, "trace": trace}
    return output, hashlib.sha256(map_data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Datalinks cross-references case")
    case, = request["cases"]
    baseline, = validate_observations(read_json(BASE_EVIDENCE), read_json(BASE_CASES)).values()
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="datalinks-crossrefs-", dir=args.artifacts))
    print(f"Private original Datalinks cross-references: {directory}", file=sys.stderr, flush=True)
    observer = ORIGINAL.base.FactionVision()
    vision = ORIGINAL.transport.base.ContextVision()
    try:
        driver = ORIGINAL.transport.base.ContextDriver(args.assets, args.wine, directory)
        try:
            output, map_hash = capture(driver, observer, vision, case, directory, baseline)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=initial, map_sha256=map_hash,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    finally:
        vision.vision.close()
        observer.vision.close()
    if fingerprint() != initial:
        raise ProtocolError("Original Datalinks recorder changed during capture")
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
