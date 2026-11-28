#!/usr/bin/env python3
"""Record original first-city panels, controls, and citizen chooser locations."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original, rendered_world_original as anchors
from ui import citizen_job_original as jobs
from ui import map_hud_locations_original as hud
from ui import spatial
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/first-city-locations.json"
SIZE = (1024, 768)
OUTLINE = (49, 78, 44)
INSET = (35, 59, 34)
TITLE = (16, 228, 0)
ORANGE_FACE = {(85, 43, 21), (108, 52, 23)}
GOVERNOR_FACE = {(232, 64, 20), (212, 24, 24)}
GOVERNOR_ARROW = {(176, 20, 20), (136, 12, 12)}
INK = (92, 124, 188)
SELECTED_TAB = {(120, 164, 212), (104, 140, 196)}
BUTTON = spatial.CONTROL_FILL


def paint(elements, image, identity, search, colors, source):
    try:
        bounds = spatial.measure_bounds(image, search, lambda pixel: pixel in colors)
    except VisionError as error:
        raise VisionError(f"Original city element {identity} has no matching paint") from error
    elements[identity] = {"bounds": bounds, "measurement": source}


def city_elements(image, ocr, native_name):
    title = hud.text(image, (396, 585, 633, 618), TITLE, ocr).replace("’", chr(39))
    if title != native_name.upper():
        raise VisionError(f"Original city title differs from the native base: {title}")
    elements = {}
    paint(elements, image, "city-name", (396, 585, 633, 618), {TITLE}, "glyphs")
    for identity, search, colors in (
        ("city-title-frame", (265, 581, 760, 622), {OUTLINE}),
        ("inhabitants-frame", (265, 623, 759, 680), {OUTLINE}),
        ("unit-stack-frame", (242, 698, 766, 764), {OUTLINE}),
        ("production-pane", (4, 567, 136, 762), {OUTLINE}),
        ("queue-pane", (139, 570, 242, 713), {OUTLINE, INSET}),
        ("nutrients-pane", (175, 96, 314, 254), {OUTLINE}),
        ("commerce-pane", (175, 253, 314, 451), {OUTLINE}),
        ("mission-pane", (175, 450, 314, 509), {OUTLINE}),
        ("facilities-pane", (709, 96, 850, 324), {OUTLINE}),
        ("resource-pane", (315, 323, 849, 414), {OUTLINE}),
        ("allocation-pane", (315, 416, 849, 509), {OUTLINE}),
        ("forces-supported-pane", (782, 569, 1018, 764), {OUTLINE}),
    ):
        paint(elements, image, identity, search, colors, "painted-frame")

    for identity, search, colors in (
        ("governor-explore", (177, 70, 293, 94), ORANGE_FACE),
        ("governor-discover", (292, 70, 407, 94), ORANGE_FACE),
        ("governor-previous", (406, 70, 429, 94), GOVERNOR_ARROW),
        ("governor", (428, 70, 596, 94), GOVERNOR_FACE),
        ("governor-next", (595, 70, 619, 94), GOVERNOR_ARROW),
        ("governor-build", (618, 70, 734, 94), ORANGE_FACE),
        ("governor-conquer", (733, 70, 849, 94), ORANGE_FACE),
        ("resource-tab", (316, 296, 447, 322), BUTTON),
        ("support-tab", (446, 296, 577, 322), BUTTON),
        ("psych-tab", (577, 296, 708, 322), BUTTON),
        ("rename", (277, 511, 519, 537), BUTTON),
        ("ok", (528, 511, 772, 537), BUTTON),
        ("previous-base", (266, 582, 293, 621), BUTTON),
        ("next-base", (733, 582, 759, 621), BUTTON),
        ("queue", (140, 571, 240, 599), BUTTON),
        ("change-production", (138, 712, 239, 735), BUTTON),
        ("hurry-production", (138, 734, 239, 760), BUTTON),
    ):
        paint(elements, image, identity, search, colors, "painted-control")
    elements["resource-tab"]["selected"] = image.getpixel((321, 306)) in SELECTED_TAB
    elements["support-tab"]["selected"] = image.getpixel((453, 306)) in SELECTED_TAB
    elements["psych-tab"]["selected"] = image.getpixel((584, 306)) in SELECTED_TAB

    for identity, search, colors in (
        ("nutrient-grid", (182, 122, 307, 220), {(88, 140, 44), (116, 156, 56)}),
        ("base-tiles", (319, 100, 710, 298), {(79, 41, 41), (113, 61, 49), (122, 65, 51), (104, 56, 47)}),
        ("production-illustration", (19, 579, 128, 643), {(184, 192, 96), (232, 212, 140)}),
        ("production-grid", (15, 658, 129, 725), {(231, 235, 231), (176, 212, 235), (120, 164, 212), INK}),
        ("citizen-portrait", (268, 627, 308, 678), {(80, 104, 104), (235, 235, 216), (116, 144, 144)}),
        ("governor-portrait", (707, 626, 757, 679), {(136, 12, 12), (218, 134, 119)}),
        ("garrison-flag", (249, 707, 270, 737), {(0, 235, 0), (0, 255, 0)}),
    ):
        paint(elements, image, identity, search, colors, "painted-content")
    for index, top in enumerate(range(600, 699, 14)):
        paint(elements, image, f"queue-row-{index + 1}", (147, top, 234, top + 14), {(36, 91, 110)}, "glyphs")
    for index, name in enumerate(("nutrients", "minerals", "energy")):
        top = 330 + index * 21
        paint(elements, image, f"resource-{name}-bar", (511, top, 711, top + 16),
              {(53, 61, 115), (116, 156, 56), (232, 212, 140)}, "painted-bar")
    for index, name in enumerate(("economy", "labs", "psych")):
        top = 439 + index * 21
        paint(elements, image, f"allocation-{name}-cells", (317, top, 846, top + 23), {INSET}, "painted-frame")
    return {"screen": "city", "base_title": title, "chooser": None, "elements": elements}


def chooser_elements(image, reader):
    observation = reader.job(image)
    if "JOB FOR THIS CITIZEN" not in hud.text(image, (389, 306, 648, 330), INK, reader.vision):
        raise VisionError("Original citizen chooser caption is not visible")
    elements = {}
    for identity, search in (
        ("chooser-frame", (204, 302, 821, 464)),
        ("chooser-title-panel", (203, 304, 820, 333)),
        ("chooser-message-panel", (203, 332, 820, 382)),
    ):
        paint(elements, image, identity, search, {INSET}, "painted-frame")
    for identity, search in (
        ("chooser-title", (389, 306, 648, 330)),
        ("limit-text-0", (211, 337, 801, 358)),
        ("limit-text-1", (211, 358, 345, 377)),
    ):
        paint(elements, image, identity, search, {INK}, "glyphs")
    for identity, search, label_crop in (
        ("worker", (210, 385, 811, 408), (214, 389, 277, 405)),
        ("doctor", (210, 408, 811, 431), (214, 410, 277, 426)),
        ("job-ok", (210, 437, 512, 461), (344, 441, 374, 457)),
        ("job-cancel", (513, 437, 811, 461), (617, 441, 706, 457)),
    ):
        paint(elements, image, identity, search, BUTTON, "painted-control")
        paint(elements, image, f"{identity}-label", label_crop, {(0, 0, 0)}, "glyphs")
    paint(elements, image, "doctor-effect", (742, 411, 809, 427), {(0, 0, 0)}, "glyphs")
    return {"screen": "citizen", "base_title": None, "chooser": observation, "elements": elements}


def settled(driver, frame, stage, city_name, context, reader):
    previous = None
    last_error = "waiting for original city"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            with context.Image.open(frame) as png:
                image = png.convert("RGB")
            if image.size != SIZE:
                raise ProtocolError("Original city trace requires the declared viewport")
            if stage == "map":
                context.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
                result = {"screen": "map", "base_title": None, "chooser": None, "elements": {}}
            elif stage == "city":
                result = city_elements(image, context.vision, city_name)
                # A visible chooser blackens much of the resource and allocation pane.
                if image.getpixel((198, 295)) == (235, 235, 228):
                    raise VisionError("Original citizen chooser still overlays the city")
            else:
                result = chooser_elements(image, reader)
                if result["chooser"]["selected"] != stage.upper():
                    raise VisionError("Original citizen choice has not focused the requested row")
            if result == previous:
                return result
            previous = result
            last_error = "Original city paint is still settling"
        except VisionError as error:
            previous = None
            last_error = str(error)
        time.sleep(.25)
    raise VisionError(f"Original city location {frame.name} timed out: {last_error}")


def capture(driver, observer, context, reader, case, directory):
    maps = driver.work / "game/maps"
    for old_map in maps.iterdir():
        if old_map.is_file() and old_map.suffix.lower() == ".mp":
            old_map.unlink()
    map_data = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)
    world = original.setup(driver, observer, context, directory, case["input"]["seed"])
    own_base, = [base for base in world["bases"] if base["owner"] == 1]
    memory = original.NativeMemory(driver)
    try:
        name_address = anchors.BASES_ADDRESS + own_base["runtime_id"] * anchors.BASE_RECORD_BYTES + anchors.BASE_NAME_OFFSET
        city_name = memory.text(memory.address(name_address))
    finally:
        memory.close()
    trace = []
    for point in case["input"]["steps"]:
        identity, stage, action = point["id"], point["view"], point.get("input")
        if isinstance(action, list):
            driver.click(*action)
        elif action:
            original.base.raw_key(driver, action)
        normalized = settled(driver, directory / f"{identity}.png", stage, city_name, context, reader)
        if original.native(driver) != world:
            raise ProtocolError("Original city and chooser navigation changed the observed all-player world")
        trace.append({"id": identity, **normalized})
    return {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "world": world, "trace": trace}, hashlib.sha256(map_data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original first-city location case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original city location captures: {directory}", file=sys.stderr, flush=True)
    sources = (Path(__file__), CASES, Path(spatial.__file__), Path(hud.__file__), Path(jobs.__file__))
    fingerprint = hashlib.sha256(b"".join(source.read_bytes() for source in sources)
                                 + anchors.fingerprint().encode() + hud.fingerprint().encode()).hexdigest()
    observer = original.base.FactionVision()
    context = original.transport.base.ContextVision()
    reader = jobs.JobVision()
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        try:
            output, map_hash = capture(driver, observer, context, reader, case, directory)
            metadata = driver.metadata
        finally:
            driver.close()
        metadata.update(contract=case["algorithm"], adapter_sha256=fingerprint, map_sha256=map_hash,
                        ocr_version=context.vision.version, ocr_model_sha256=context.vision.model_sha256)
    finally:
        reader.vision.close()
        context.vision.close()
        observer.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
