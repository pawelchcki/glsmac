#!/usr/bin/env python3
"""Record the original Laboratory Summary and its painted viewport locations."""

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
from ui import spatial
from ui import research_progress_original as research
from ui.vision import VisionError, consensus


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/laboratory-locations.json"
SIZE = (1024, 768)
FRAME = (49, 78, 44)
BLUE = (104, 140, 196)
GREEN = (88, 140, 44)
PALE = (173, 196, 192)
ACTIVE = {(120, 164, 212), (104, 140, 196)}
BLACK = (0, 0, 0)


def text_from_palette(image, ocr, search, colors, scales):
    bounds = spatial.measure_bounds(image, search, lambda pixel: pixel in colors)
    crop = image.crop(tuple(bounds))
    mask = ocr.Image.new("L", crop.size)
    mask.putdata([0 if pixel in colors else 255 for pixel in crop.getdata()])
    mask = ocr.ImageOps.expand(mask, 5, 255)
    observed = consensus([ocr.text(mask.resize((mask.width * scale, mask.height * scale),
                                                ocr.Image.Resampling.LANCZOS)) for scale in scales])
    return observed, bounds


def read_panel(image, vision):
    image = image.convert("RGB")
    if image.size != SIZE:
        raise ProtocolError("Original laboratory location trace requires its declared viewport")
    ocr = vision.vision
    elements = {}

    def paint(identity, role, search, colors):
        bounds = spatial.measure_bounds(image, search, lambda pixel: pixel in colors)
        elements[identity] = {"role": role, "bounds": bounds}

    def label(identity, search, colors, contains, scales=(2, 3, 4)):
        text, bounds = text_from_palette(image, ocr, search, colors, scales)
        if contains not in text:
            raise VisionError(f"Unexpected painted laboratory label at {identity}: {text}")
        elements[identity] = {"role": "text", "bounds": bounds, "text": text}

    def button(identity, search, labels, selection_anchor=None):
        paint(identity, "button", search, spatial.CONTROL_FILL)
        for index, (box, text) in enumerate(labels):
            label(f"{identity}-label-{index}", box, {BLACK}, text)
        if selection_anchor is not None:
            elements[identity]["selected"] = image.getpixel(selection_anchor) in ACTIVE

    label("caption", (430, 10, 605, 28), {BLUE}, "LABORATORY SUMMARY")
    label("breakthrough-schedule", (196, 28, 669, 47), {BLUE, GREEN}, "2110")
    paint("header-frame", "frame", (191, 5, 834, 51), {FRAME})
    paint("progress-track", "bar", (191, 50, 832, 75), {(136, 12, 12), (32, 8, 6)})
    paint("progress-marker", "bar-marker", (191, 50, 832, 75), {(224, 44, 20)})

    paint("research-card", "frame", (411, 207, 610, 371), {FRAME})
    label("selected-technology", (444, 214, 576, 233), {BLUE}, "BIOGENETICS")
    label("research-category", (462, 233, 568, 254), {PALE}, "DISCOVER")
    paint("research-icon", "image", (490, 259, 539, 306), {PALE})
    label("research-description-0", (418, 307, 594, 327), {BLUE}, "RECYCLING")
    label("research-description-1", (418, 326, 596, 345), {BLUE}, "GENOME")
    label("research-description-2", (418, 344, 487, 364), {BLUE}, "PROJECT")
    paint("future-technology-connectors", "lines", (610, 246, 636, 330), {FRAME})
    button("secrets", (635, 238, 834, 284), (
        ((639, 245, 827, 260), "SECRETS OF THE HUMAN"), ((700, 261, 770, 277), "BRAIN"),
    ))
    button("gene-splicing", (635, 294, 834, 341), (((672, 305, 797, 327), "GENE SPLICING"),))
    button("datalinks", (262, 508, 512, 534), (((340, 510, 439, 530), "DATALINKS"),))
    button("close", (512, 508, 762, 534), (((601, 510, 670, 530), "CLOSE"),))
    button("technology-tab", (8, 572, 124, 598), (((14, 577, 119, 595), "TECHNOLOGY"),), (18, 576))
    button("bases-tab", (124, 572, 238, 598), (((151, 577, 216, 595), "BASES"),), (134, 576))
    technology = elements["technology-tab"]["selected"]
    if technology == elements["bases-tab"]["selected"]:
        raise VisionError("Original laboratory report has no unique selected status tab")
    tab = "technology" if technology else "bases"
    if technology:
        label("list-row-label", (11, 604, 164, 623), {GREEN}, "CENTAURI ECOLOGY", (4, 6, 7))
        paint("list-row-value", "glyph-pixels", (201, 603, 237, 621), {GREEN})
    else:
        label("list-row-label", (11, 604, 164, 623), {GREEN}, "LANDING")
        paint("list-row-value", "glyph-pixels", (167, 603, 238, 623), {GREEN})

    for identity, search in (("list-pane", (4, 568, 242, 762)),
                             ("laboratory-summary-pane", (265, 578, 760, 680)),
                             ("tech-progress-pane", (780, 569, 1019, 762))):
        paint(identity, "frame", search, {FRAME})
    label("laboratory-summary", (405, 581, 704, 603), {BLUE}, "LABORATORY SUMMARY, M.Y. 2101", (5, 6, 7))
    paint("lab-values", "glyph-pixels", (393, 601, 722, 622), {GREEN})
    vision.require_text(image, (819, 573, 969, 596), "PROGRESS")
    paint("tech-progress", "glyph-pixels", (819, 573, 969, 596), {BLUE})
    paint("explore-progress-marker", "bar-marker", (788, 599, 1012, 614), {(73, 108, 61), (116, 156, 56)})
    for name, top, label_color, band_colors in (
        ("explore", 599, GREEN, {(35, 59, 34), (11, 29, 17), (73, 108, 61), (116, 156, 56)}),
        ("discover", 640, PALE, {(42, 49, 48), (13, 18, 15)}),
        ("build", 681, (232, 212, 140), {(52, 29, 9), (82, 66, 12)}),
        ("conquer", 722, (218, 134, 119), {(136, 12, 12), (32, 8, 6)}),
    ):
        paint(f"{name}-bar", "bar", (788, top, 1012, top + 15), band_colors)
        label(f"{name}-label", (788, top + 17, 894, min(top + 37, 762)), {label_color}, name.upper())
    return {"selected_tab": tab, "laboratory_values": vision.report(image), "elements": elements}


def settled(driver, vision, path, tab):
    previous = None
    last_error = "no laboratory capture"
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            with vision.Image.open(path) as screenshot:
                if tab is None:
                    vision.require_text(screenshot, (785, 572, 1013, 598), "TURN COMPLETE")
                    panel = {"selected_tab": None, "laboratory_values": None, "elements": {}}
                else:
                    panel = read_panel(screenshot, vision)
                    if panel["selected_tab"] != tab:
                        raise VisionError("Original laboratory tab transition is pending")
            if panel == previous:
                return panel
            previous = panel
            last_error = "Laboratory coordinates are still settling"
        except VisionError as failure:
            previous = None
            last_error = str(failure)
        time.sleep(.25)
    raise VisionError(f"Original laboratory observation {path.name} timed out: {last_error}")


def capture(driver, observer, vision, case, directory):
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    map_data = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)
    world = original.setup(driver, observer, vision, directory, case["input"]["seed"])
    human, = [faction for faction in world["players"] if faction["is_human"]]
    if world["map"] != {"width": 40, "height": 80} or human["id"] != 1 or world["turn"] != 1:
        raise ProtocolError("Original laboratory map did not initialize into the declared fixture")
    trace = []
    for step in case["input"]["checkpoints"]:
        identity, expected_tab = step["id"], step["tab"]
        for point in step["clicks"]:
            driver.click(*point)
        panel = settled(driver, vision, directory / f"{identity}.png", expected_tab)
        if original.native(driver) != world:
            raise ProtocolError("Original laboratory navigation changed the observed all-player world")
        if expected_tab and panel["laboratory_values"]["accumulated"] != human["research_accumulated"]:
            raise ProtocolError("Original rendered lab count differs from the native human accumulation")
        trace.append({"id": identity, **panel})
    return {"space": spatial.VIEWPORT_SPACE, "size": list(SIZE), "world": world, "trace": trace}, hashlib.sha256(map_data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original laboratory location case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="capture-", dir=args.artifacts))
    print(f"Private original laboratory captures: {directory}", file=sys.stderr, flush=True)
    sources = (Path(__file__), CASES, Path(spatial.__file__))
    fingerprint = hashlib.sha256(b"".join(path.read_bytes() for path in sources)
                                 + original.fingerprint().encode() + research.fingerprint().encode()).hexdigest()
    observer = original.base.FactionVision()
    vision = research.ProgressVision()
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
