#!/usr/bin/env python3
"""Record painted locations for all nine original gameplay menu categories."""

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import ingame_menu_vision as glyphs, spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/ingame-menu-locations.json"
SIZE = (1024, 768)
HEADER_BACKGROUND = {(11, 18, 24), (235, 92, 0), (232, 136, 8)}
HEADER_INK = {"normal": (176, 212, 235), "active": (0, 0, 0)}
CHILD_BACKGROUND = {(103, 91, 181), (28, 80, 99)}


def header_locations(image, headers):
    output = []
    for index, observed in enumerate(headers):
        top = 349 + 18 * index
        search = (4, top, 134, top + 18)
        active = observed["active"]
        color = HEADER_INK["active" if active else "normal"]
        output.append({
            **observed, "index": index,
            "bounds": spatial.measure_bounds(image, search, lambda pixel: pixel in HEADER_BACKGROUND),
            "glyph_bounds": spatial.measure_bounds(image, search, lambda pixel: pixel == color),
        })
    return output


def child_locations(image, child):
    left = 140
    pixels = image.load()
    spans = []
    for y in range(image.height):
        right = left
        while right < 950 and pixels[right, y] == glyphs.IngameMenuVision.PURPLE:
            right += 1
        if right - left >= 80:
            spans.append((y, right))
    if not spans:
        raise VisionError("The original child menu has no continuous painted row")
    right = Counter(end for _, end in spans).most_common(1)[0][0]
    top = min(y for y, end in spans if end == right)
    bottom = top
    while bottom < image.height and pixels[left, bottom] in CHILD_BACKGROUND:
        bottom += 1
    if bottom - top != 20 * len(child["rows"]):
        raise VisionError("The observed labels and original child paint disagree on the visible row count")
    rows = []
    for index, row in enumerate(child["rows"]):
        y1 = top + 20 * index
        region = (left, y1, right, y1 + 20)
        bounds = spatial.measure_bounds(image, region, lambda pixel: pixel in CHILD_BACKGROUND)
        item = {**row, "index": index, "bounds": bounds, "glyph_bounds": None, "right_glyph_bounds": None}
        if "label" in row:
            ink = next(color for color, tone in glyphs.IngameMenuVision.FONTS.items() if tone == row["tone"])
            extents = spatial.measure_bounds(image, region, lambda pixel: pixel == ink)
            columns = [x for x in range(extents[0], extents[2])
                       if any(pixels[x, y] == ink for y in range(extents[1], extents[3]))]
            gaps = [(x2 - x1 - 1, x2) for x1, x2 in zip(columns, columns[1:])]
            size, split = max(gaps, default=(0, 0))
            item["glyph_bounds"] = extents
            if size >= 12 and extents[2] > right - 30 and split > (left + right) // 2:
                item["right_glyph_bounds"] = spatial.measure_bounds(
                    image, (split, extents[1], right, extents[3]), lambda pixel: pixel == ink,
                )
        rows.append(item)
    return {"parent_index": child["header_index"], "bounds": [left, top, right, bottom], "rows": rows}


def observe(image, vision):
    image = image.convert("RGB")
    observation = vision.read(image)
    if observation is None:
        return {"headers": [], "menu_bounds": None, "child": None}
    headers = header_locations(image, observation["headers"])
    bounds = spatial.measure_bounds(image, (4, 345, 134, 512), lambda pixel: pixel in HEADER_BACKGROUND)
    child = observation["child"]
    return {"headers": headers, "menu_bounds": bounds,
            "child": child_locations(image, child) if child else None}


def settled(driver, vision, context, path, state):
    previous = None
    last_error = "no menu observation"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            with vision.vision.Image.open(path) as screenshot:
                panel = observe(screenshot, vision)
                if state == "closed":
                    if panel["headers"]:
                        raise VisionError("The original gameplay menu has not closed")
                    context.require_text(screenshot, (785, 572, 1013, 598), "TURN COMPLETE")
                elif state == "menu":
                    if len(panel["headers"]) != 9 or panel["child"] is not None:
                        raise VisionError("The original top-level gameplay menu has not settled")
                elif panel["child"] is None or panel["child"]["parent_index"] != state:
                    raise VisionError("The original gameplay menu is awaiting the requested category")
            if panel == previous:
                return panel
            previous = panel
            last_error = "Original menu paint is still settling"
        except VisionError as failure:
            previous = None
            last_error = str(failure)
        time.sleep(.2)
    raise VisionError(f"Original gameplay menu location {path.name} timed out: {last_error}")


def capture(driver, setup_ocr, context, menu_ocr, case, directory):
    maps = driver.work / "game/maps"
    for old_map in maps.iterdir():
        if old_map.is_file() and old_map.suffix.lower() == ".mp":
            old_map.unlink()
    map_data = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)
    world = original.setup(driver, setup_ocr, context, directory, case["input"]["seed"])
    trace = []
    for step in case["input"]["steps"]:
        identity, state, point = step["id"], step["menu"], step.get("click")
        if point:
            driver.click(*point)
        observed = settled(driver, menu_ocr, context, directory / f"{identity}.png", state)
        if original.native(driver) != world:
            raise ProtocolError("Original gameplay menu actions changed the observed all-player world")
        trace.append({"id": identity, **observed})
    return {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "world": world, "trace": trace}, hashlib.sha256(map_data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original gameplay menu location case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original menu location captures: {directory}", file=sys.stderr, flush=True)
    sources = (Path(__file__), CASES, Path(spatial.__file__), Path(glyphs.__file__))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in sources)
                                 + original.fingerprint().encode()).hexdigest()
    setup_ocr = original.base.FactionVision()
    context = original.transport.base.ContextVision()
    menu_ocr = glyphs.IngameMenuVision()
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        try:
            output, map_hash = capture(driver, setup_ocr, context, menu_ocr, case, directory)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint, map_sha256=map_hash,
                        ocr_version=menu_ocr.vision.version, ocr_model_sha256=menu_ocr.vision.model_sha256)
    finally:
        menu_ocr.close()
        context.vision.close()
        setup_ocr.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
