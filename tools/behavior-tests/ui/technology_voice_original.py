#!/usr/bin/env python3
"""Observe original Applied Physics audio with the Voice channel enabled and disabled."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import audio_visual_locations_original as preferences
from ui import original_audio_monitor as monitor
from ui import workshop_research_auto_design_original as research


UI = Path(__file__).resolve().parent
CASES = UI / "cases/technology-voice.json"
DOCUMENT = UI / "technology-voice.md"
RESEARCH_RECORD = UI / "observations/smacx-gog-2.0-design-workshop-research-auto-design.json"
ALGORITHM = "ui.technology_voice.v1"
OBSERVED_AUDIO = {
    "ready-for-breakthrough": False,
    "physics-breakthrough": True,
    "next-goals": True,
    "choose-mobility": False,
    "monument-gallery": False,
}


def fingerprint():
    digest = sha256(preferences.fingerprint().encode() + original.fingerprint().encode())
    dependencies = (monitor, research, research.geometry, research.obsolete, research.preferences,
                    research.production, research.spatial, research.stock)
    for path in (Path(__file__), CASES, DOCUMENT, research.CASES, RESEARCH_RECORD,
                 *(Path(module.__file__) for module in dependencies)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def playback(directory, identity, environment, enabled, perform=None):
    file = directory / f"{identity}.pcm"
    if perform is None:
        stats = monitor.record(file, environment, seconds=4.0)
    else:
        with ThreadPoolExecutor(max_workers=1) as pool:
            sample = pool.submit(monitor.record, file, environment, 7.0)
            time.sleep(.65)
            perform()
            stats = sample.result()
    streams = monitor.list_devices("sink-inputs", environment)
    (directory / f"{identity}-audio.json").write_text(json.dumps({"stats": stats, "streams": streams}, indent=2) + "\n")
    if len(streams) != 1 or not any(
        streams[0].get("properties", {}).get(field, "").casefold() == "terranx.exe"
        for field in ("application.name", "node.name")
    ):
        raise ProtocolError(f"Unexpected isolated original stream at {identity}")
    if enabled:
        if stats["peak"] < 128 or stats["signal_samples"] < monitor.RATE // 4:
            raise ProtocolError(f"Original Voice output did not reach the monitor at {identity}: {stats}")
    elif stats["peak"] != 0:
        raise ProtocolError(f"Original audio monitor did not stay silent at {identity}: {stats}")
    return {"source": "isolated-virtual-sink-monitor", "format": monitor.FORMAT, "sample_rate": monitor.RATE,
            "channels": monitor.CHANNELS, "original_playback_streams": len(streams),
            "pcm": "signal" if enabled else "silence"}


def audio_steps(driver, vision, directory, world, voice):
    switches = [("audio-open", "ctrl+i"), ("music-off", "MUSIC"), ("sfx-off", "SFX")]
    if not voice:
        switches.append(("voice-off", "VOICE"))
    switches.append(("apply-audio", "OK"))
    enabled = {"MAIN", "MUSIC", "VOICE", "SFX"}
    points = []
    panel = None
    for name, action in switches:
        if action == "ctrl+i":
            original.base.raw_key(driver, action)
        else:
            preferences.click_center(driver, panel["buttons"][action]["painted_bounds"])
        if action in ("MUSIC", "VOICE", "SFX"):
            enabled.remove(action)
        visible = action != "OK"
        panel = preferences.observe(driver, directory / f"{name}.png", vision, "open" if visible else "cancel",
                                    world)["panel"]
        if visible:
            observed = {name for name in ("MAIN", "MUSIC", "VOICE", "SFX") if panel["buttons"][name]["selected"]}
            if observed != enabled:
                raise ProtocolError(f"The original audio switches differ at {name}: {observed}")
        points.append({"id": name, "panel": panel, "original_world": world, "virtual_output": None})
    return points


def capture(case, args, directory, environment, baseline, fixture):
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = original.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        for key in ("PULSE_SERVER", "PIPEWIRE_RUNTIME_DIR"):
            driver.env[key] = environment[key]
        source = research.install_fixture(driver, fixture)
        research.setup(driver, observer, vision, directory, fixture["seed"])
        world = original.stable(driver, vision, directory / "original-ready.png", 25, 1)
        voice = case["input"]["voice_enabled"]
        points = audio_steps(driver, vision, directory, world, voice)

        def step(identity, control, screen, turn, variant=None):
            def perform():
                if isinstance(control, str):
                    original.base.raw_key(driver, control)
                else:
                    driver.click(*control)

            if identity in OBSERVED_AUDIO:
                pcm = playback(directory, identity, environment, voice and OBSERVED_AUDIO[identity],
                               perform if control else None)
            else:
                perform()
                pcm = None
            observed = research.observe(driver, vision, directory / f"{identity}.png", screen, turn, variant)
            baseline_id = "end-turn-to-4" if identity == "ready-for-breakthrough" else identity
            if observed["world"] != baseline[baseline_id]["world"] or observed["locations"] != baseline[baseline_id]["locations"]:
                raise ProtocolError(f"Original research world or painted geometry differs at {identity}")
            points.append({"id": identity, "locations": observed["locations"], "original_world": observed["world"],
                           "virtual_output": pcm})
            (directory / "progress.json").write_text(json.dumps(points, indent=2) + "\n")

        step("stock-auto-settings", "ctrl+p", "preferences", 1)
        step("pause-for-turns", (428, 292), "preferences", 1)
        step("disable-tutorials", (428, 172), "preferences", 1)
        step("accept-settings", (300, 496), "map", 1)
        step("research-goals", "shift+r", "goals", 1, 0)
        step("choose-physics", (627, 507), "map", 1)
        original.base.raw_key(driver, "h")
        for turn in (2, 3, 4):
            step(f"end-turn-to-{turn}", (890, 584), "map", turn)
        step("ready-for-breakthrough", None, "map", 4)
        step("physics-breakthrough", (890, 584), "breakthrough", 5, 0)
        step("next-goals", (512, 659), "goals", 5, 1)
        step("choose-mobility", (156, 315), "monument", 5, "BACK")
        step("monument-gallery", (926, 755), "monument", 5, "CLOSE")
        if [point["id"] for point in points] != case["input"]["checkpoints"]:
            raise ProtocolError("Undeclared original technology Voice checkpoint plan")
        metadata = dict(driver.metadata, **source, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    return metadata, {"space": research.spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": points}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original technology Voice cases")
    initial = fingerprint()
    source_suite = read_json(research.CASES)
    source_evidence = read_json(RESEARCH_RECORD)
    output, = validate_observations(source_evidence, source_suite).values()
    baseline = {point["action"]: point for point in output["trace"]}
    fixture, = (case["input"] for case in source_suite["cases"])
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference = None
    replies = []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        with monitor.private_sink(directory) as environment:
            metadata, result = capture(case, args, directory, environment, baseline, fixture)
        if reference is not None and metadata != reference:
            raise ProtocolError("Original technology Voice runtime differs across cases")
        reference = metadata
        replies.append({"id": case["id"], "status": "ok", "output": result})
    if fingerprint() != initial:
        raise ProtocolError("Original technology Voice recorder changed during capture")
    write_response(dict(reference, contract=ALGORITHM, adapter_sha256=initial,
                        research_reference_sha256=sha256(RESEARCH_RECORD.read_bytes()).hexdigest()), replies)


if __name__ == "__main__":
    main()
