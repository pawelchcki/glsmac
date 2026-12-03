#!/usr/bin/env python3
"""Trace the original game after applying or canceling Pause at End of Turn."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import crossfire_game_map_preferences_original as prefs
from ui import crossfire_minimap_viewport_original as map_ui
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "crossfire-pause-at-turn-end.json"
CONTRACT = "ui.crossfire_pause_at_turn_end.v1"


def fingerprint():
    digest = sha256(prefs.fingerprint().encode() + map_ui.fingerprint().encode())
    for source in (Path(__file__), CASES):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def read_turn(driver, image, vision, paused, turn):
    state = map_ui.registry.hud.map_state(driver)
    committed, opened = prefs.read_state(driver)
    if state["world"]["turn"] > turn:
        raise ProtocolError(f"original advanced past the declared turn boundary at {turn}")
    if state["world"]["turn"] != turn or opened or state["modal_state"]:
        raise VisionError(f"waiting for original map at turn {turn}: {state['world']['turn']}")
    if committed["pause_at_end"] != paused:
        raise ProtocolError("original turn changed the committed Pause at End option")
    controls = prefs.setup.read_map(image, vision)
    year = prefs.setup.text(image, vision, (561, 558, 674, 577), {(60, 148, 124)}, f"MISSION YEAR {2100 + turn}")
    world = state.pop("world")
    return {"world": world, "selection": state, "energy_reserves": map_ui.energy.read_savings(driver),
            "controls": controls, "year": year, "committed": committed}


def capture(args, case, folder, version):
    spec = case["input"]
    if spec["viewport"] != list(prefs.SIZE):
        raise ProtocolError("original pause trace requires a physical 800×600 display")
    expected_world, _ = prefs.setup.baselines()
    paused = spec["preferences_action"] == "ok"
    with ExitStack() as cleanup:
        environment = cleanup.enter_context(prefs.sink.private_sink(folder))
        driver = prefs.small.start_small(args, folder)
        cleanup.callback(driver.close)
        driver.env.update(PULSE_SERVER=environment["PULSE_SERVER"], PULSE_SINK=prefs.sink.SINK)
        vision = prefs.MenuVision()
        cleanup.callback(vision.close)
        display = prefs.small.device(driver)
        maps = driver.work / "game/maps"
        for path in maps.glob("*"):
            if path.is_file() and path.suffix.casefold() == ".mp":
                path.unlink()
        terrain = prefs.original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(terrain)
        prefs.small.launch_original(driver, spec["video_mode"])
        prefs.setup.start_world(driver, vision, folder, spec["seed"])
        trace = []

        def observe(identity, read):
            point = prefs.setup.settle(driver, vision, folder / f"{identity}.png", read)
            trace.append({"id": identity, **point})
            return point

        opening = map_ui.registry.hud.map_state(driver)
        reserves = map_ui.energy.read_savings(driver)
        if opening["world"] != expected_world or opening["active_mode"] != 1:
            raise ProtocolError("original Pause at End case lacks its guarded opening world")
        for identity, action, step in (
            ("map", None, {}),
            ("preferences", "open", {"page": "game", "checked": False}),
            ("pause-checked", "toggle-pause", {"page": "game", "checked": True}),
            ("preferences-closed", spec["preferences_action"], {}),
        ):
            if action:
                prefs.perform(driver, action, trace[-1])
            point = observe(identity, lambda image: prefs.observe(driver, image, vision, step))
            if point["committed"]["pause_at_end"] != (paused and identity == "preferences-closed"):
                raise ProtocolError("original Pause at End option changed before commit or after cancel")
            if prefs.original.native(driver) != expected_world or map_ui.energy.read_savings(driver) != reserves:
                raise ProtocolError("original Pause at End preference action changed the world")

        prefs.original.base.raw_key(driver, spec["hold_key"])
        # Allow automatic turn advancement before sampling the paused boundary.
        if paused:
            time.sleep(2)
        turn = 1 if paused else 2
        held = observe("after-hold", lambda image: read_turn(driver, image, vision, paused, turn))
        if paused:
            if held["selection"]["active_unit_runtime_id"] != -1:
                raise ProtocolError("original paused map did not clear the held Scout selection")
            prefs.setup.click(driver, held["controls"]["turn_complete"]["bounds"])
            observe("after-turn-complete", lambda image: read_turn(driver, image, vision, paused, 2))
        if prefs.small.device(driver) != display:
            raise ProtocolError("original display changed during the paused turn")
        metadata = dict(driver.metadata, contract=CONTRACT, adapter_sha256=version,
                        map_sha256=sha256(terrain).hexdigest(), ocr_version=vision.version,
                        ocr_model_sha256=vision.model_sha256)
    return metadata, {"space": prefs.spatial.VIEWPORT_SPACE, "size": list(prefs.SIZE), "desktop": display,
                      "opening": opening, "opening_energy_reserves": reserves, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected the declared original Pause at End cases")
    args.artifacts.mkdir(parents=True, exist_ok=True)
    source = fingerprint()
    metadata, results = None, []
    for case in request["cases"]:
        folder = Path(tempfile.mkdtemp(prefix=case["id"] + "-", dir=args.artifacts))
        print(f"Private pause capture: {folder}", file=sys.stderr, flush=True)
        actual, output = capture(args, case, folder, source)
        if metadata is not None and actual != metadata:
            raise ProtocolError("original Pause at End runtime changed across cases")
        metadata = actual
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != source:
        raise ProtocolError("original Pause at End recorder changed during capture")
    write_response(metadata, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ProtocolError, VisionError) as error:
        sys.exit(f"Original compact Pause at End capture failed: {error}")
