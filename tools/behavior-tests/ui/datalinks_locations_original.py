#!/usr/bin/env python3
"""Observe original Datalinks categories, article geometry, and history."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import laboratory_locations_original as lab
from ui import spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/datalinks-locations.json"
SIZE = (1024, 768)
OUTLINE = {(49, 78, 44), (35, 59, 34)}
BLUE_TITLE = {(120, 164, 212)}
DARK_INK = {(0, 0, 0)}
SCROLL_PAINT = {(53, 61, 115), (17, 50, 79)}
SELECTED = {(120, 164, 212), (104, 140, 196)}
BUTTON = spatial.CONTROL_FILL


def paint(image, region, colors):
    return spatial.measure_bounds(image, region, lambda pixel: pixel in colors)


def color_bands(image, region, colors, minimum_width=1, gap=0):
    """Separate painted groups by blank horizontal rows in a declared region."""
    x1, y1, x2, y2 = region
    pixels = image.load()
    bands = []
    for y in range(y1, y2):
        if sum(pixels[x, y] in colors for x in range(x1, x2)) < minimum_width:
            continue
        if bands and y - bands[-1][-1] <= gap + 1:
            bands[-1].append(y)
        else:
            bands.append([y])
    return [paint(image, (x1, band[0], x2, band[-1] + 1), colors) for band in bands]


def controls(image, ocr):
    tabs = []
    for column, (left, right) in enumerate(((5, 243), (781, 1019))):
        for row in range(8):
            top = 569 + 24 * row
            bounds = paint(image, (left, top, right, top + 24), BUTTON)
            x1, y1, x2, y2 = bounds
            label, ink = lab.text_from_palette(image, ocr, (x1 + 4, y1 + 1, x2 - 4, y2 - 1),
                                               DARK_INK, (2, 3, 4))
            tabs.append({"column": column, "row": row, "label": label,
                         "bounds": bounds, "glyph_bounds": ink,
                         "selected": image.getpixel((x1 + 2, y1 + 2)) in SELECTED})
    if sum(tab["selected"] for tab in tabs) != 1:
        raise VisionError("Original Datalinks category buttons lack a unique highlight")
    return tabs


def read_screen(image, ocr):
    image = image.convert("RGB")
    if image.size != SIZE:
        raise ProtocolError("Original Datalinks requires the declared viewport")
    category, category_ink = lab.text_from_palette(image, ocr, (161, 39, 319, 58), BLUE_TITLE, (2, 3, 4))
    article, article_ink = lab.text_from_palette(image, ocr, (351, 39, 881, 62), BLUE_TITLE, (2, 3, 4))
    buttons = controls(image, ocr)
    selected, = [tab["label"] for tab in buttons if tab["selected"]]
    if selected != category:
        raise VisionError("Original Datalinks selected category and list heading disagree")
    library = {"bounds": paint(image, (139, 33, 347, 494), OUTLINE),
               "title": category, "title_bounds": category_ink,
               "unselected_glyph_lines": color_bands(image, (145, 63, 319, 489), BLUE_TITLE, gap=1),
               "selected_rows": color_bands(image, (145, 63, 319, 489), BUTTON, minimum_width=100)}
    for row in library["selected_rows"]:
        x1, y1, x2, y2 = row
        if not 0 < y2 - y1 <= 33:
            raise VisionError("Original Datalinks selected row has ambiguous paint")
    library["selected_glyphs"] = [
        paint(image, (x1 + 1, y1 + 1, x2 - 1, y2 - 1), DARK_INK)
        for x1, y1, x2, y2 in library["selected_rows"]
    ]
    library["scroll_up"] = paint(image, (320, 63, 339, 83), SCROLL_PAINT)
    library["scroll_down"] = paint(image, (320, 468, 339, 488), SCROLL_PAINT)
    library["scroll_thumb"] = paint(image, (320, 83, 339, 466), SCROLL_PAINT)

    body = {"title": article, "title_bounds": article_ink,
            "bounds": paint(image, (348, 33, 887, 494), OUTLINE)}
    if category == "TECH ADVANCES":
        body["graph"] = {
            "card": paint(image, (528, 81, 704, 395), OUTLINE),
            "left_connector": paint(image, (513, 158, 528, 261), {(49, 78, 44)}),
            "right_connector": paint(image, (704, 197, 721, 222), {(49, 78, 44)}),
            "left_controls": color_bands(image, (352, 67, 519, 484), BUTTON, minimum_width=45),
            "right_controls": color_bands(image, (716, 67, 881, 484), BUTTON, minimum_width=45),
            "card_paint_lines": color_bands(image, (529, 83, 703, 395),
                                            {(104, 140, 196), (116, 156, 56), (88, 140, 44),
                                             (184, 192, 96), (218, 134, 119), (232, 212, 140)}, gap=1),
        }
        for side in ("left", "right"):
            body["graph"][f"{side}_glyphs"] = [
                color_bands(image, (x1 + 2, y1 + 2, x2 - 2, y2 - 2), DARK_INK, gap=1)
                for x1, y1, x2, y2 in body["graph"][f"{side}_controls"]
            ]
        body["text_lines"] = []
    else:
        body["graph"] = None
        body["text_lines"] = color_bands(image, (353, 67, 880, 484),
                                         {(116, 156, 56), (184, 192, 96)}, gap=1)
    body["quote_lines"] = color_bands(image, (264, 578, 759, 744),
                                      {(116, 156, 56), (184, 192, 96)}, gap=1)
    footer = {}
    for identity, bounds in (("back", (262, 499, 512, 525)), ("exit", (513, 499, 762, 525))):
        face = paint(image, bounds, BUTTON)
        x1, y1, x2, y2 = face
        label, ink = lab.text_from_palette(image, ocr, (x1 + 4, y1 + 1, x2 - 4, y2 - 1),
                                          DARK_INK, (2, 3, 4))
        if label != identity.upper():
            raise VisionError(f"Original Datalinks {identity} control label differs: {label}")
        footer[identity] = {"bounds": face, "glyph_bounds": ink, "label": label}
    return {"library": library, "article": body, "category_controls": buttons, "footer": footer}


def settled(driver, vision, frame, category, title):
    pending = object()
    previous = pending
    last_error = "waiting for original Datalinks"
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            with vision.Image.open(frame) as image:
                if category is None:
                    vision.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
                    result = None
                else:
                    result = read_screen(image, vision.vision)
                    if (result["library"]["title"], result["article"]["title"]) != (category, title):
                        raise VisionError("Original Datalinks title or category is still settling")
            if result == previous:
                return result
            previous = result
            last_error = "Original Datalinks geometry is still settling"
        except VisionError as error:
            previous = pending
            last_error = str(error)
        time.sleep(.3)
    raise VisionError(f"Original Datalinks observation {frame.name} timed out: {last_error}")


def capture(driver, observer, vision, case, directory):
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    map_data = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)
    world = original.setup(driver, observer, vision, directory, case["input"]["seed"])
    trace = []
    for point in case["input"]["steps"]:
        identity, category, article = point["id"], point.get("category"), point.get("article")
        for xy in point.get("clicks", []):
            driver.click(*xy)
        panel = settled(driver, vision, directory / f"{identity}.png", category, article)
        if original.native(driver) != world:
            raise ProtocolError("Original Datalinks navigation changed the observed all-player world")
        trace.append({"id": identity, "panel": panel})
    output = {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "world": world, "trace": trace}
    return output, hashlib.sha256(map_data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Datalinks location case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original Datalinks locations: {directory}", file=sys.stderr, flush=True)
    sources = (Path(__file__), CASES, Path(spatial.__file__), Path(lab.__file__))
    fingerprint = hashlib.sha256(b"".join(source.read_bytes() for source in sources)
                                 + original.fingerprint().encode()).hexdigest()
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        try:
            output, map_hash = capture(driver, observer, vision, case, directory)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint, map_sha256=map_hash,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    finally:
        vision.vision.close()
        observer.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
