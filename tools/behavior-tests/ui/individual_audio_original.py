#!/usr/bin/env python3
"""Trace original Scout movement effects and Music with independent audio settings."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from state_trace import original as startup
from state_trace import world_locations_original as locations
from ui import audio_visual_locations_original as preferences, original_audio_monitor as monitor, spatial


CASES = Path(__file__).with_name("cases") / "individual-audio.json"
DOCUMENT = Path(__file__).with_name("individual-audio.md")
ALGORITHM = "ui.individual_audio.v1"
CHANNELS = ("VOICE", "SFX", "MUSIC")
ALL_CHANNELS = frozenset(CHANNELS)
MUSIC_ONLY = frozenset(("MUSIC",))
SFX_ONLY = frozenset(("SFX",))
ALL_OFF = frozenset()


def fingerprint():
    digest = hashlib.sha256(preferences.fingerprint().encode() + startup.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, Path(monitor.__file__), Path(locations.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def observe_panel(driver, vision, directory, name, world, channels, main_selected):
    shown = channels is not None
    point = preferences.observe(driver, directory / f"{name}.png", vision, "open" if shown else "cancel", world)
    panel = point["panel"]
    if shown:
        enabled = channels | ({"MAIN"} if main_selected else set())
        for key in ("MAIN", *CHANNELS):
            button = panel["buttons"][key]
            if button["selected"] != (key in enabled):
                raise ProtocolError(f"Unexpected original audio toggle {key} at {name}: {button['label']}")
    return panel


def listen(directory, name, environment, expected, action=None):
    path = directory / f"{name}.pcm"
    if action is None:
        stats = monitor.record(path, environment, seconds=2.7)
    else:
        with ThreadPoolExecutor(max_workers=1) as pool:
            recording = pool.submit(monitor.record, path, environment, 2.7)
            time.sleep(.65)
            action()
            stats = recording.result()
    streams = monitor.list_devices("sink-inputs", environment)
    (directory / f"{name}-audio.json").write_text(json.dumps({"pcm": stats, "streams": streams}, indent=2) + "\n")
    if len(streams) != 1 or not any(
        "terranx.exe" in str(value).lower() for value in streams[0].get("properties", {}).values()
    ):
        raise ProtocolError(f"Unexpected original playback source at {name}")
    if stats["peak"] == 0:
        observed = "silence"
    elif stats["peak"] >= 128 and 1024 <= stats["signal_samples"] < stats["total_samples"] // 5:
        observed = "short-signal"
    elif stats["peak"] >= 128 and stats["signal_samples"] >= stats["total_samples"] // 2:
        observed = "sustained-signal"
    else:
        raise ProtocolError(f"Unclassified original signal at {name}: {stats}")
    if observed != expected:
        raise ProtocolError(f"Expected {expected} during {name}, measured {observed}: {stats}")
    return {"source": "isolated-virtual-sink-monitor", "sample_rate": monitor.RATE, "channels": monitor.CHANNELS,
            "format": monitor.FORMAT, "playback_streams": len(streams), "pcm": observed}


def native_locations(driver, world):
    return locations.tiles_at_checkpoint(driver, world["map"])


def route(sfx):
    isolated = SFX_ONLY if sfx else ALL_OFF
    steps = [
        ("open-preferences", "ctrl+i", ALL_CHANNELS, None),
        ("music-off", "MUSIC", ALL_CHANNELS - MUSIC_ONLY, None),
        ("voice-off", "VOICE", SFX_ONLY, None),
    ]
    if not sfx:
        steps.append(("sfx-off", "SFX", ALL_OFF, None))
    steps.extend([
        ("apply-sfx-setting", "OK", None, None),
        ("stationary", None, None, "silence"),
        ("scout-move", "KP_Next", None, "short-signal" if sfx else "silence"),
        ("reopen-preferences", "ctrl+i", isolated, None),
    ])
    if sfx:
        steps.append(("sfx-off", "SFX", ALL_OFF, None))
    steps.extend([
        ("all-individual-off", None, ALL_OFF, "silence"),
        ("music-only-before-ok", "MUSIC", MUSIC_ONLY, "sustained-signal"),
        ("music-only-after-ok", "OK", None, "sustained-signal"),
    ])
    return steps


def capture(case, args, directory, environment):
    config = case["input"]
    steps = route(config["sfx_during_move"])
    if [name for name, *_ in steps] != config["checkpoints"]:
        raise ProtocolError("Original individual audio route differs from the declared checkpoints")
    with ExitStack() as close:
        observer = startup.base.FactionVision()
        close.callback(observer.vision.close)
        vision = startup.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = startup.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        for key in ("PULSE_SERVER", "PIPEWIRE_RUNTIME_DIR"):
            driver.env[key] = environment[key]
        maps = driver.work / "game/maps"
        for path in maps.iterdir():
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = startup.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        first = startup.setup(driver, observer, vision, directory, config["reference_rng_seed"])
        actor = first["units"][0]
        if (actor["owner"], actor["prototype_id"], [actor["x"], actor["y"]], actor["movement_spent"]) != (
            1, 2, config["scout_origin"], 0
        ):
            raise ProtocolError(f"The original audio fixture is missing the ready Gaian Scout: {actor}")
        moved = deepcopy(first)
        moved["units"][0].update(x=config["scout_destination"][0], y=config["scout_destination"][1], movement_spent=3)
        terrain_before = native_locations(driver, first)
        world = first
        terrain_after = None
        panel = None
        trace = []
        for name, action, channels, expected_pcm in steps:
            pcm = None
            if action == "ctrl+i":
                startup.base.raw_key(driver, action)
            elif action == "KP_Next":
                pcm = listen(directory, name, environment, expected_pcm, lambda: startup.base.raw_key(driver, action))
                world = startup.stable(driver, vision, directory / "scout-settled.png", 25, first["turn"])
                if world != moved:
                    raise ProtocolError(f"Original audio move changed unplanned actor state: {world['units']}")
                terrain_after = native_locations(driver, world)
            elif action is not None:
                preferences.click_center(driver, panel["buttons"][action]["painted_bounds"])
            main_selected = config["sfx_during_move"] or name not in ("reopen-preferences", "all-individual-off")
            panel = observe_panel(driver, vision, directory, name, world, channels, main_selected)
            if expected_pcm is not None and pcm is None:
                pcm = listen(directory, name, environment, expected_pcm)
            trace.append({"id": name, "panel": panel, "virtual_output": pcm,
                          "world_state": "before-move" if world is first else "after-move"})
            (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

        if native_locations(driver, world) != terrain_after or startup.native(driver) != moved:
            raise ProtocolError("Original audio Preferences changed world state after the Scout move")
        tiles_before, tiles_after = terrain_before["tiles"], terrain_after["tiles"]
        changed = [(before, after) for before, after in zip(tiles_before, tiles_after, strict=True) if before != after]
        if not changed or any(before[:3] != after[:3] for before, after in changed):
            raise ProtocolError("Original audio move did not produce a native change on the fixed tile grid")
        output = {
            "space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": trace,
            "world": {"before-move": first, "after-move": moved},
            "native_map": {"native_tile_count": terrain_before["native_tile_count"],
                           "tile_columns": terrain_before["tile_columns"],
                           "before_sha256": hashlib.sha256(canonical(tiles_before).encode()).hexdigest(),
                           "after_sha256": hashlib.sha256(canonical(tiles_after).encode()).hexdigest(),
                           "changed_tiles_before": [before for before, _ in changed],
                           "changed_tiles_after": [after for _, after in changed]},
        }
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original individual audio cases")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference = None
    outputs = []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        with monitor.private_sink(directory) as environment:
            metadata, output = capture(case, args, directory, environment)
        if reference is not None and metadata != reference:
            raise ProtocolError("Original audio source runtime changed across cases")
        reference = metadata
        outputs.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("Original individual audio recorder changed during capture")
    write_response(dict(reference, contract=ALGORITHM, adapter_sha256=initial), outputs)


if __name__ == "__main__":
    main()
