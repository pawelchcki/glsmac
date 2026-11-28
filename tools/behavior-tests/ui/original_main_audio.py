#!/usr/bin/env python3
"""Observe the original Main audio setting and its virtual mixer output."""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original as startup
from ui import audio_visual_locations_original as preferences
from ui import original_audio_monitor as monitor
from ui import spatial


CASES = Path(__file__).with_name("cases") / "original-main-audio.json"
VOLUMES = ("MAIN", "SFX", "VOICE", "MUSIC")
STEPS = (
    ("map-original", None, False, True),
    ("open-preferences", "open", True, True),
    ("main-off", "MAIN", True, False),
    ("apply-off", "OK", False, False),
    ("reopen-off", "open", True, False),
    ("main-on", "MAIN", True, True),
    ("apply-on", "OK", False, True),
)


def signal(directory, identity, environment, enabled):
    streams = monitor.list_devices("sink-inputs", environment)
    (directory / f"{identity}-streams.json").write_text(json.dumps(streams, indent=2) + "\n")
    if len(streams) != int(enabled):
        raise ProtocolError(f"unexpected isolated playback stream count at {identity}")
    if streams:
        properties = streams[0].get("properties", {})
        names = [properties.get(key, "").lower() for key in ("application.name", "application.process.binary", "node.name")]
        if not any("terranx.exe" in value for value in names):
            raise ProtocolError("isolated monitor could not bind the playback stream to the original game")
    stats = monitor.record(directory / f"{identity}.pcm", environment)
    (directory / f"{identity}-pcm-stats.json").write_text(json.dumps(stats, indent=2) + "\n")
    if enabled and (stats["peak"] < 128 or stats["signal_samples"] < monitor.RATE // 4):
        raise ProtocolError(f"original virtual audio signal did not turn on at {identity}")
    if not enabled and stats["peak"] != 0:
        raise ProtocolError(f"original virtual audio output did not go silent at {identity}")
    return {"source": "isolated-virtual-sink-monitor", "sample_rate": monitor.RATE,
            "channels": monitor.CHANNELS, "format": monitor.FORMAT, "playback_streams": len(streams),
            "pcm": "signal" if enabled else "silence"}


def capture(driver, observer, vision, directory, environment):
    terrain = startup.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    world = startup.setup(driver, observer, vision, directory, 1)
    trace = []
    panel = None
    for identity, action, opened, enabled in STEPS:
        if action == "open":
            startup.base.raw_key(driver, "ctrl+i")
        elif action is not None:
            preferences.click_center(driver, panel["buttons"][action]["painted_bounds"])
        checkpoint = preferences.observe(driver, directory / f"{identity}.png", vision, "open" if opened else "cancel", world)
        panel = checkpoint["panel"]
        controls = None
        if panel is not None:
            controls = {name: panel["buttons"][name] for name in (*VOLUMES, "OK")}
            expected = "ON" if enabled else "OFF"
            for name in VOLUMES:
                button = controls[name]
                if button["selected"] != enabled or button["label"] != f"{name} {expected}":
                    raise ProtocolError(f"original Main and {name} toggle states did not agree at {identity}")
        observed = signal(directory, identity, environment, enabled)
        if startup.native(driver) != world:
            raise ProtocolError("original Audio/Visual input changed observed world state during capture")
        trace.append({"id": identity, "panel_controls": controls, "virtual_output": observed})
    return terrain, {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": trace, "world": world}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Main audio case")
    case, = request["cases"]
    if case["input"]["actions"] != [identity for identity, *_ in STEPS[1:]]:
        raise ProtocolError("original Main audio route differs from declared actions")
    digest = hashlib.sha256(preferences.fingerprint().encode("ascii") + startup.fingerprint().encode("ascii"))
    for file in (Path(__file__), Path(monitor.__file__), CASES):
        digest.update(file.read_bytes())
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="original-audio-", dir=args.artifacts))
    observer = startup.base.FactionVision()
    vision = startup.transport.base.ContextVision()
    driver = None
    with monitor.private_sink(directory) as environment:
        try:
            driver = startup.transport.base.ContextDriver(args.assets, args.wine, directory)
            driver.env["PULSE_SERVER"] = environment["PULSE_SERVER"]
            driver.env["PIPEWIRE_RUNTIME_DIR"] = environment["PIPEWIRE_RUNTIME_DIR"]
            terrain, output = capture(driver, observer, vision, directory, environment)
            metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=digest.hexdigest(),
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
