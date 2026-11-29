#!/usr/bin/env python3
"""Observe original Scout combat sound during cancelled and confirmed attacks."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import original
from ui import audio_visual_locations_original as preferences
from ui import individual_audio_original as audio
from ui import live_combat_original as combat
from ui import technology_voice_original as sampler
from ui.vision import VisionError, consensus


UI = Path(__file__).resolve().parent
CASES = UI / "cases/scout-combat-audio.json"
DOCUMENT = UI / "scout-combat-audio.md"
BATTLE_RECORD = UI / "observations/smacx-gog-2.0-live-scout-combat.json"
ALGORITHM = "ui.scout_combat_audio.v1"


def fingerprint():
    digest = sha256(audio.fingerprint().encode() + sampler.fingerprint().encode())
    for path in (Path(__file__), CASES, DOCUMENT, BATTLE_RECORD, combat.CASES, Path(combat.__file__),
                 Path(combat.locations.__file__), Path(combat.setup.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def read_promotion(vision, image):
    image = image.convert("RGB")
    header, body = (399, 260, 621, 281), (387, 307, 570, 332)
    caption = combat.setup.contrasted(vision.vision, image, header, dark=False)
    message = combat.setup.contrasted(vision.vision, image, body, dark=False)
    if caption != "SECURITY CHIEF" or "ACHIEVED GREEN STATUS" not in message:
        raise VisionError("The original audio encounter promotion notice has not appeared")
    elements = [combat.locations.element(identity, identity, label, combat.spatial.measure_bounds(
        image, box, lambda px: px[2] > 100 and px[2] > px[0] * 1.1), "glyph-pixels")
        for identity, label, box in (("caption", caption, header), ("promotion", message, body))]
    label = combat.setup.contrasted(vision.vision, image, (490, 421, 532, 441), dark=True)
    if label != "OK":
        raise VisionError("The original audio encounter promotion OK is not visible")
    bounds = combat.locations.measure_filled_control(image, 180, 842, 431, (417, 448))
    elements.append(combat.locations.element("ok", "button", label, bounds, "painted-control"))
    return {"message": message, "locations": combat.viewport(image, elements)}


def read_milestone(vision, image):
    image = image.convert("RGB")
    box = (253, 128, 750, 147)
    green = (16, 228, 0)
    ocr = vision.vision
    mask = combat.production.creation.stock.label_mask(image, box, green, ocr)
    if mask is None:
        raise VisionError("Original first-battle milestone has no painted caption")
    caption = consensus([ocr.text(mask.resize((mask.width * scale, mask.height * scale),
                                             ocr.Image.Resampling.LANCZOS)).partition(":")[2].strip()
                         for scale in (2, 3, 4)])
    label = combat.production.read_text(image, (888, 751, 958, 767), (0, 0, 0), ocr)
    if "FIRST PLANETARY BATTLE" not in caption or label != "BACK":
        raise VisionError("Original first-battle milestone is absent")
    title = combat.glyph_element(image, "caption", caption, box, {green})
    title["role"] = "caption"
    return {"caption": caption, "locations": combat.viewport(image, [title, combat.report_button(image, label)])}


def capture(case, args, directory, environment, previous, fixture):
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
        initial = original.setup(driver, observer, vision, directory, case["input"]["seed"])
        sfx = case["input"]["sfx_enabled"]
        switches = audio.ALL_CHANNELS
        panel = None
        trace = []
        actions = [("audio-open", "ctrl+i"), ("music-off", "MUSIC"), ("voice-off", "VOICE")]
        if not sfx:
            actions.append(("sfx-off", "SFX"))
        actions.append(("apply-audio", "OK"))
        for identity, action in actions:
            if action == "ctrl+i":
                original.base.raw_key(driver, action)
            else:
                preferences.click_center(driver, panel["buttons"][action]["painted_bounds"])
            if action in audio.ALL_CHANNELS:
                switches = switches - {action}
            panel = audio.observe_panel(driver, vision, directory, identity, initial,
                                        switches if action != "OK" else None, True)
            trace.append({"id": identity, "panel": panel, "virtual_output": None})
        idle = sampler.playback(directory, "quiet-map", environment, False)
        trace.append({"id": "quiet-map", "world": combat.native_world(driver), "virtual_output": idle})
        original.base.raw_key(driver, "ctrl+o")
        reference = directory / "odds-preference.png"
        box = (440, 210, 715, 231)
        vision.wait(driver, lambda image: vision.require_text(image, box, "CONFIRM ODDS BEFORE ATTACKING"),
                    reference, combat.TIMEOUT)
        with vision.Image.open(reference) as frame:
            if not vision.preference(frame.convert("RGB"), 220):
                driver.click(427, 220)

        def confirm_setting(image):
            if not vision.preference(image.convert("RGB"), 220):
                raise VisionError("Original odds confirmation preference is still off")
            return True

        vision.wait(driver, confirm_setting, reference, combat.TIMEOUT)
        driver.click(302, 496)
        combat.stage_encounter(driver, initial, fixture)
        original.seed_control(driver, fixture["seed_before_encounter"])

        def checkpoint(identity, kind=None, reader=None, expected_selection=None, pcm=None):
            point = {"id": identity}
            if reader:
                def present(image):
                    result = reader(vision, image)
                    if expected_selection is not None and result["selected"] != expected_selection:
                        raise VisionError(f"Original selection has not reached {expected_selection}")
                    return result
                point[kind] = vision.wait(driver, present, directory / f"{identity}.png", combat.TIMEOUT)
            point["world"] = combat.native_world(driver)
            if point != previous[identity]:
                raise ProtocolError(f"Original combat world or paint differs at {identity}")
            trace.append(dict(point, virtual_output=pcm))
            (directory / "progress.json").write_text(json.dumps(trace, indent=2) + "\n")

        def enter_sample(name, expected):
            return sampler.playback(directory, name, environment, sfx and expected, lambda: driver.key("Enter"))

        checkpoint("staged")
        original.base.raw_key(driver, "KP_Next")
        checkpoint("enemy-spotted", "notice", combat.read_spotted)
        original.base.raw_key(driver, "KP_Next")
        checkpoint("first-odds", "dialog", combat.read_odds, 0)
        cancelled = enter_sample("cancel-attack-and-receive-call", True)
        checkpoint("cancelled-incoming-call", "dialog", combat.read_incoming_call, pcm=cancelled)
        driver.key("ArrowDown")
        checkpoint("close-call-selected", "dialog", combat.read_incoming_call, 1)
        closed = enter_sample("close-incoming-call", False)
        original.stable(driver, vision, directory / "call-closed.png", combat.TIMEOUT, initial["turn"])
        checkpoint("call-closed", pcm=closed)
        original.base.raw_key(driver, "KP_Next")
        checkpoint("second-odds", "dialog", combat.read_odds, 0)
        driver.key("ArrowDown")
        checkpoint("proceed-selected", "dialog", combat.read_odds, 1)
        confirmed = enter_sample("confirm-combat", True)
        checkpoint("promotion", "notice", read_promotion, pcm=confirmed)
        driver.key("Enter")
        checkpoint("first-battle-milestone", "notice", read_milestone)
        if [point["id"] for point in trace] != case["input"]["checkpoints"]:
            raise ProtocolError("Undeclared original battle audio checkpoint plan")
        metadata = dict(driver.metadata, map_sha256=sha256(terrain).hexdigest(), ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256)
    return metadata, {"space": combat.spatial.VIEWPORT_SPACE, "size": [1024, 768], "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Scout combat audio cases")
    initial = fingerprint()
    source_cases = read_json(combat.CASES)
    source_record = read_json(BATTLE_RECORD)
    source_output, = validate_observations(source_record, source_cases).values()
    previous = {point["id"]: point for point in source_output["trace"]}
    fixture = source_cases["cases"][0]["input"]["fixture"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference = None
    observations = []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        with audio.monitor.private_sink(directory) as environment:
            metadata, output = capture(case, args, directory, environment, previous, fixture)
        if reference is not None and metadata != reference:
            raise ProtocolError("The original combat audio runtime changed across scenarios")
        reference = metadata
        observations.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != initial:
        raise ProtocolError("The original Scout combat audio recorder changed during capture")
    write_response(dict(reference, contract=ALGORITHM, adapter_sha256=initial,
                        scout_battle_reference_sha256=sha256(BATTLE_RECORD.read_bytes()).hexdigest()),
                   observations)


if __name__ == "__main__":
    main()
