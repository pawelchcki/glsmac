#!/usr/bin/env python3
"""Measure the original Scout effect at different SFX slider settings."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import original
from ui import audio_visual_locations_original as preferences
from ui import individual_audio_original as base


UI = Path(__file__).resolve().parent
CASES = UI / "cases/sfx-gain.json"
DOCUMENT = UI / "sfx-gain.md"
MOVEMENT_RECORD = UI / "observations/smacx-gog-2.0-individual-audio.json"
ALGORITHM = "ui.sfx_gain.v1"


def fingerprint():
    digest = sha256(base.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, MOVEMENT_RECORD):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def drag_slider(driver, slider, destination_x):
    x1, y1, x2, y2 = slider["painted_thumb_bounds"]
    x, y = (x1 + x2) // 2, (y1 + y2) // 2
    args = ["xdotool", "mousemove", "--sync", str(x), str(y), "sleep", ".25", "mousedown", "1", "sleep", ".3",
            "mousemove", "--sync", str(destination_x), str(y), "sleep", ".35", "mouseup", "1", "sleep", ".4",
            "mousemove", "10", "10"]
    subprocess.run(args, env=driver.env, check=True, timeout=12)


def check_map(driver, world, expected_digest):
    location_data = base.native_locations(driver, world)
    digest = sha256(canonical(location_data["tiles"]).encode()).hexdigest()
    if digest != expected_digest:
        raise ProtocolError("Original SFX gain branches have differing native map locations")


def capture(case, args, directory, environment, movement):
    config = case["input"]
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        for key in ("PULSE_SERVER", "PIPEWIRE_RUNTIME_DIR"):
            driver.env[key] = environment[key]
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        before = original.setup(driver, observer, vision, directory, config["reference_rng_seed"])
        if before != movement["world"]["before-move"]:
            raise ProtocolError("Original SFX gain fixture starts from the wrong Scout or world")
        check_map(driver, before, movement["native_map"]["before_sha256"])
        panel = None
        points = []

        def observe(identity, world, switches, expected_value, pcm=None):
            nonlocal panel
            panel = base.observe_panel(driver, vision, directory, identity, world, switches, True)
            if panel and panel["sliders"]["SFX"]["value"] != expected_value:
                raise ProtocolError(f"Original SFX slider did not settle at {expected_value} during {identity}")
            points.append({"id": identity, "panel": panel, "scene": "before-move" if world is before else "after-move",
                           "virtual_output": pcm})

        original.base.raw_key(driver, "ctrl+i")
        observe("audio-open", before, base.ALL_CHANNELS, 95)
        for key in ("MUSIC", "VOICE"):
            preferences.click_center(driver, panel["buttons"][key]["painted_bounds"])
            switches = base.ALL_CHANNELS - base.MUSIC_ONLY if key == "MUSIC" else base.SFX_ONLY
            observe(f"{key.lower()}-off", before, switches, 95)
        preferences.click_center(driver, panel["buttons"]["OK"]["painted_bounds"])
        observe("apply-isolated-sfx", before, None, 95)
        original.base.raw_key(driver, "ctrl+i")
        observe("gain-open", before, base.SFX_ONLY, 95)
        initial_sliders = panel["sliders"]
        if config["drag_x"] is not None:
            drag_slider(driver, initial_sliders["SFX"], config["drag_x"])
        target = config["sfx_value"]
        observe("volume-before-close", before, base.SFX_ONLY, target)
        action = config["close_with"]
        preferences.click_center(driver, panel["buttons"][action]["painted_bounds"])
        observe("volume-panel-closed", before, None, target)
        expected_audio = "silence" if target == 0 else "short-signal"
        action = lambda: original.base.raw_key(driver, "KP_Next")
        audio = base.listen(directory, "scout-move", environment, expected_audio, action)
        after = original.stable(driver, vision, directory / "scout-settled.png", 25, before["turn"])
        if after != movement["world"]["after-move"]:
            raise ProtocolError("Original SFX gain changed the Scout move or another player's state")
        check_map(driver, after, movement["native_map"]["after_sha256"])
        observe("scout-move", after, None, target, audio)
        original.base.raw_key(driver, "ctrl+i")
        observe("volume-reopened", after, base.SFX_ONLY, target)
        if any(row != panel["sliders"][key] for key, row in initial_sliders.items() if key != "SFX"):
            raise ProtocolError("Editing original SFX gain also changed another slider")
        if [point["id"] for point in points] != config["checkpoints"]:
            raise ProtocolError("Undeclared original SFX gain checkpoint plan")
        stats = read_json(directory / "scout-move-audio.json")["pcm"]
        metadata = dict(driver.metadata, map_sha256=sha256(terrain).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        output = {"space": base.spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": points,
                  "world": {"before-move": before, "after-move": after}}
    return metadata, output, stats["peak"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original SFX gain cases")
    initial = fingerprint()
    movement = validate_observations(read_json(MOVEMENT_RECORD), read_json(base.CASES))["original-scout-movement-sfx-on"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference = None
    reference_peak = None
    results = []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        with base.monitor.private_sink(directory) as environment:
            metadata, output, peak = capture(case, args, directory, environment, movement)
        if reference is not None and metadata != reference:
            raise ProtocolError("Original SFX gain runtime changed across cases")
        reference = metadata
        if reference_peak is None:
            reference_peak = peak
        if reference_peak <= 0:
            raise ProtocolError("Original default SFX gain did not produce a comparable effect")
        band = (10 * peak // reference_peak) * 10
        if band != case["input"]["expected_relative_peak_band_start"]:
            raise ProtocolError(f"Unexpected measured original SFX peak band at {case['id']}: {band}")
        output["relative_peak_percent_band_start"] = band
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("Original SFX gain recorder changed during execution")
    write_response(dict(reference, contract=ALGORITHM, adapter_sha256=initial,
                        movement_reference_sha256=sha256(MOVEMENT_RECORD.read_bytes()).hexdigest()), results)


if __name__ == "__main__":
    main()
