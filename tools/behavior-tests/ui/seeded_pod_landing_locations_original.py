#!/usr/bin/env python3
"""Measure original pod animation pixels against the installed frame asset."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

from PIL import Image

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original as startup
from ui import pod_landing_vision as frame_reader
from ui import spatial
from ui import opening_sequence_original as opening
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "seeded-pod-landing-locations.json"
TRANSPARENT = (255, 0, 255)
SAMPLES = (1, 7, 15, 21, 27)
VIEWPORT = (1024, 768)


def measured_frame(screenshot, sprite, anchors, index):
    origin = frame_reader.locate(screenshot, anchors)
    if origin is None:
        raise ProtocolError("installed frame could not be independently located")
    x, y = origin
    pixels = screenshot.load()
    mask = sprite.load()
    opaque = 0
    match = []
    for sy in range(sprite.height):
        for sx in range(sprite.width):
            color = mask[sx, sy]
            if color == TRANSPARENT:
                continue
            opaque += 1
            px, py = x + sx, y + sy
            if 0 <= px < screenshot.width and 0 <= py < screenshot.height and pixels[px, py] == color:
                match.append((px, py))
    if not opaque or 4 * len(match) < 3 * opaque:
        raise ProtocolError("fewer than three quarters of opaque original source pixels were verified")
    paint = [min(px for px, _ in match), min(py for _, py in match),
             max(px for px, _ in match) + 1, max(py for _, py in match) + 1]
    return {"id": f"frame-{index}", "asset_index": index, "asset_origin": list(origin),
            "asset_rectangle": [x, y, x + sprite.width, y + sprite.height],
            "verified_painted_bounds": paint, "opaque_source_pixels": opaque, "verified_pixels": len(match)}


def collect(directory, asset, vision):
    _, sample_positions = frame_reader.inspect_sequence(directory, asset.parent, SAMPLES, with_positions=True)
    anchors = frame_reader.templates(asset, SAMPLES)
    captures = sorted(directory.glob("video-*.png"))
    output = []
    with Image.open(asset) as source:
        for index, capture in zip(SAMPLES, sample_positions, strict=True):
            source.seek(index)
            sprite = source.convert("RGB")
            with Image.open(captures[capture]) as image:
                if image.size != VIEWPORT:
                    raise ProtocolError("original landing capture has the wrong viewport")
                output.append(measured_frame(image.convert("RGB"), sprite, anchors[index], index))
    first_prompt = None
    for index, path in enumerate(captures):
        if index % 2:
            continue
        with Image.open(path) as image:
            rendered = image.convert("RGB")
            count = sum(pixel == (103, 91, 181) for pixel in rendered.crop((264, 335, 751, 353)).getdata())
            if count < 2500:
                continue
            try:
                vision.require_text(rendered, (260, 254, 765, 285), "FIRST BASE")
            except VisionError:
                continue
            first_prompt = index
            break
    if first_prompt is None or first_prompt <= max(sample_positions):
        raise ProtocolError("the original first-base prompt did not follow the sampled landing")
    (directory / "capture-ordinals.json").write_text(json.dumps({"frames": sample_positions,
                                                                 "first_base_name": first_prompt}) + "\n")
    return output


def capture(driver, vision, observer, directory, asset):
    terrain = startup.base.arid_map()
    maps = driver.work / "game/maps"
    for filename in maps.iterdir():
        if filename.is_file() and filename.suffix.lower() == ".mp":
            filename.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    recorded_video = directory / "landing.mkv"
    recorder = None
    opening_turn = None
    normal_wait = vision.wait

    with (directory / "video.log").open("w") as log:
        def wait_and_record(current, read, path, timeout):
            nonlocal recorder, opening_turn
            result = normal_wait(current, read, path, timeout)
            if path.name == "opening.png":
                if recorder is not None:
                    raise ProtocolError("the landing recorder encountered a second original opening prompt")
                opening_turn = opening.native_turn(driver)
                recorder = subprocess.Popen([
                    "ffmpeg", "-nostdin", "-y", "-f", "x11grab", "-video_size", "1024x768", "-framerate", "30",
                    "-i", driver.env["DISPLAY"], "-t", "5", "-an", "-c:v", "ffv1", "-threads", "2",
                    str(recorded_video),
                ], env=driver.env, stdout=log, stderr=log)
                time.sleep(.55)
            return result

        vision.wait = wait_and_record
        try:
            world = startup.setup(driver, observer, vision, directory, 1)
            if recorder is None or recorder.wait(timeout=12) != 0 or opening_turn != 0:
                raise ProtocolError("original landing was not recorded from the settled turn-zero prompt")
        finally:
            vision.wait = normal_wait
            if recorder is not None and recorder.poll() is None:
                recorder.terminate()
                recorder.wait(timeout=8)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(recorded_video), "-vsync", "0",
                    str(directory / "video-%03d.png")], check=True, timeout=35)
    positions = collect(directory, asset, vision)
    base, = [entry for entry in world["bases"] if entry["owner"] == 1]
    if (world["turn"], base["x"], base["y"]) != (1, 19, 67):
        raise ProtocolError("original seeded first city differs from the declared natural opening")
    trace = [{"id": "planetfall", "native_turn": opening_turn}, *positions,
             {"id": "first-base-name", "follows_all_samples": True},
             {"id": "first-city", "native_turn": world["turn"], "native_tile": [base["x"], base["y"]]}]
    return terrain, {"size": list(VIEWPORT), "space": spatial.VIEWPORT_SPACE, "trace": trace, "world": world}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared seeded pod location case")
    case, = request["cases"]
    asset = args.assets / "drop_pod.flc"
    digest = hashlib.sha256(startup.fingerprint().encode("ascii"))
    for file in (Path(__file__), Path(frame_reader.__file__), Path(opening.__file__), CASES):
        digest.update(file.read_bytes())
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="pod-location-", dir=args.artifacts))
    observer = startup.base.FactionVision()
    vision = startup.transport.base.ContextVision()
    driver = None
    try:
        driver = startup.transport.base.ContextDriver(args.assets, args.wine, directory)
        terrain, output = capture(driver, vision, observer, directory, asset)
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=digest.hexdigest(),
                        pod_sha256=hashlib.sha256(asset.read_bytes()).hexdigest(),
                        map_sha256=hashlib.sha256(terrain).hexdigest(), ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
