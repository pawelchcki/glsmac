#!/usr/bin/env python3
"""Measure original Datalinks category changes and sparse and scrolling lists."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import datalinks_crossrefs_original as crossrefs
from ui import datalinks_locations_original as paint
from ui import datalinks_widget_tree_original as trees
from ui.vision import VisionError


UI = Path(__file__).resolve().parent
CASES = UI / "cases/datalinks-category-sweep.json"
DOCUMENT = UI / "datalinks-category-sweep.md"
REFERENCE = UI / "observations/smacx-gog-2.0-datalinks-widget-tree.json"
ALGORITHM = "ui.datalinks_category_sweep.v1"


def fingerprint():
    digest = sha256(trees.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, REFERENCE):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def list_state(driver):
    memory = original.NativeMemory(driver)
    try:
        root = memory.address(crossrefs.DATALINKS)
        category, article, *history, length, updating = struct.unpack("<24i", memory.read(root + crossrefs.CATEGORY, 96))
        top, capacity, count = struct.unpack("<3i", memory.read(root + crossrefs.LIST_TOP, 12))
        if updating or not 0 <= length <= len(history):
            raise VisionError("Original Datalinks history or transition is unsettled")
        if not (0 <= top < count and 0 < capacity <= 100 and count <= 2048):
            raise VisionError("Original Datalinks list coordinates or counts are unsettled")
        return {"category": category, "article": article, "history": history[:length],
                "list": {"top": top, "visible_row_slots": capacity, "count": count}}
    finally:
        memory.close()


def footer(image, ocr):
    controls = {}
    for name, search in (("back", (262, 499, 512, 525)), ("exit", (513, 499, 762, 525))):
        bounds = paint.paint(image, search, paint.BUTTON)
        left, top, right, bottom = bounds
        label, glyphs = paint.lab.text_from_palette(image, ocr, (left + 4, top + 1, right - 4, bottom - 1),
                                                     paint.DARK_INK, (2, 3, 4))
        if label != name.upper():
            raise VisionError(f"Original Datalinks {name} control is absent")
        controls[name] = {"bounds": bounds, "label": label, "glyph_bounds": glyphs}
    return controls


def locations(image, ocr, scrolling):
    if image.size != paint.SIZE:
        raise ProtocolError("Original Datalinks category sweep requires the unscaled viewport")
    category, category_bounds = paint.lab.text_from_palette(image, ocr, (145, 39, 346, 58), paint.BLUE_TITLE, (2, 3, 4))
    article, article_bounds = paint.lab.text_from_palette(image, ocr, (351, 39, 881, 62), paint.BLUE_TITLE, (2, 3, 4))
    tabs = paint.controls(image, ocr)
    if [button["label"] for button in tabs if button["selected"]] != [category]:
        raise VisionError("Original Datalinks category highlight and heading do not agree")
    library = {
        "bounds": paint.paint(image, (139, 33, 347, 494), paint.OUTLINE),
        "title": category, "title_bounds": category_bounds,
        "unselected_glyph_lines": paint.color_bands(image, (145, 63, 319, 489), paint.BLUE_TITLE, gap=1),
        "selected_rows": paint.color_bands(image, (145, 63, 319, 489), paint.BUTTON, minimum_width=100),
    }
    scroll_rects = {}
    for name, search in (
        ("scroll_up", (320, 63, 339, 83)), ("scroll_down", (320, 468, 339, 488)), ("scroll_thumb", (320, 83, 339, 466))
    ):
        try:
            scroll_rects[name] = paint.paint(image, search, paint.SCROLL_PAINT)
        except VisionError:
            if scrolling:
                raise
    if bool(scroll_rects) != scrolling or (scrolling and len(scroll_rects) != 3):
        raise ProtocolError("Original library scroller paint differs from its native visibility")
    library.update(scroll_rects)

    body = {
        "title": article, "title_bounds": article_bounds,
        "bounds": paint.paint(image, (348, 33, 887, 494), paint.OUTLINE),
        "text_lines": paint.color_bands(image, (353, 67, 880, 484), {(116, 156, 56), (184, 192, 96)}, gap=1),
        "quote_lines": paint.color_bands(image, (264, 578, 759, 744), {(116, 156, 56), (184, 192, 96)}, gap=1),
        "graph": paint.read_screen(image, ocr)["article"]["graph"] if category == "TECH ADVANCES" else None,
    }
    return {"category_controls": tabs, "library": library, "article": body, "footer": footer(image, ocr)}


def settle(driver, vision, frame, world, category, reset):
    previous = None
    failure = None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            panels = trees.read_registries(driver)
            native = list_state(driver)
            if reset and native["list"]["top"] != 0:
                raise VisionError("Original Datalinks category list has not reset to its first row")
            content = panels["content"]["widgets"]
            scrolling = any(row["id"] == "library-scroll" and row["subtree_visible"] for row in content)
            with vision.Image.open(frame) as screenshot:
                display = locations(screenshot.convert("RGB"), vision.vision, scrolling)
            if display["library"]["title"] != category:
                raise VisionError("Original Datalinks category has not settled on the requested control")
            trees.compare_geometry(panels, display)
            if original.native(driver) != world:
                raise ProtocolError("Original Datalinks navigation changed an observed player or actor")
            observed = {"dialog": native, "registry": panels, "paint": display}
            if observed == previous:
                return observed
            previous = observed
        except VisionError as error:
            previous = None
            failure = error
        time.sleep(.25)
    raise ProtocolError(f"Original Datalinks category did not settle at {frame.stem}: {failure}")


def capture(case, args, directory, previous, entry):
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        config = case["input"]
        world = original.setup(driver, observer, vision, directory, config["seed"])
        if world != previous["world"]:
            raise ProtocolError("Original Datalinks opening differs from the pinned world observation")
        for x, y in entry["clicks"]:
            driver.click(x, y)
        opening = settle(driver, vision, directory / "navigation-open.png", world, entry["category"], False)
        visible = {button["label"]: button for button in opening["paint"]["category_controls"]}
        if list(visible) != config["categories"]:
            raise ProtocolError("The original Datalinks category controls differ from the declared sweep")
        trace = [{"id": "navigation-open", **opening}]
        for category, button in visible.items():
            x1, y1, x2, y2 = button["bounds"]
            driver.click((x1 + x2) // 2, (y1 + y2) // 2)
            phase = f"category-{button['column']}-{button['row']}"
            point = settle(driver, vision, directory / f"{phase}.png", world, category, True)
            trace.append({"id": phase, **point})
            (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        x1, y1, x2, y2 = trace[-1]["paint"]["footer"]["exit"]["bounds"]
        driver.click((x1 + x2) // 2, (y1 + y2) // 2)
        paint.settled(driver, vision, directory / "navigation-closed.png", None, None)
        closed = trees.read_registries(driver)
        trees.compare_geometry(closed, None)
        if original.native(driver) != world:
            raise ProtocolError("Original Datalinks exit changed an observed player or actor")
        trace.append({"id": "navigation-closed", "registry": closed, "dialog": {"visible": False}, "paint": None})
        metadata = dict(driver.metadata, map_sha256=sha256(terrain).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    return metadata, {"space": paint.spatial.VIEWPORT_SPACE, "size": list(paint.SIZE), "world": world, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Datalinks sweep case")
    initial = fingerprint()
    previous, = validate_observations(read_json(REFERENCE), read_json(trees.CASES)).values()
    case, = request["cases"]
    original_case, = read_json(paint.CASES)["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="datalinks-category-sweep-", dir=args.artifacts))
    metadata, result = capture(case, args, directory, previous, original_case["input"]["steps"][1])
    if fingerprint() != initial:
        raise ProtocolError("Original Datalinks sweep recorder changed during capture")
    write_response(dict(metadata, contract=ALGORITHM, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": result}])


if __name__ == "__main__":
    main()
