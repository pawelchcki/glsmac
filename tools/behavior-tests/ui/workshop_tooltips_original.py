#!/usr/bin/env python3
"""Measure tooltip and hover behavior on the original root Design Workshop."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import audio_visual_locations_original as config_audio
from ui import original_audio_monitor as monitor
from ui import spatial
from ui import workshop_geometry_original as geometry
from ui import workshop_research_auto_design_original as workshop
from ui.save_load_locations_original import bounds, element
from ui.vision import VisionError, consensus


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-tooltips.json"
START = workshop.START
WHITE = (255, 255, 255)
WHITE_MASK = [0] * 255 + [255]
WHITE_RUN = re.compile(b"\xff{22,}")
FOCUS_COLORS = config_audio.SELECTED_FACE
NOTE_LINE_HEIGHT = 14
ACTION_NAMES = ("apply", "retire", "done", "rename", "obsolete", "upgrade", "cancel")
PASSIVE = ("chassis", "weapon-slot", "armor", "reactor", "ability-1", "ability-2")


def move(driver, point):
    subprocess.run(["xdotool", "mousemove", *map(str, point)], env=driver.env, check=True, timeout=8)


def input_position(driver):
    values = subprocess.check_output(["xdotool", "getmouselocation", "--shell"], text=True,
                                     env=driver.env, timeout=8)
    fields = dict(row.split("=", 1) for row in values.splitlines())
    return [int(fields[axis]) for axis in ("X", "Y")]


def tooltip_frames(image, baseline):
    width, height = image.size
    mask = image.convert("L").point(WHITE_MASK).tobytes()
    for y in range(20, height - NOTE_LINE_HEIGHT + 1):
        row = mask[y * width:(y + 1) * width]
        for run in WHITE_RUN.finditer(row):
            left, right = run.span()
            if right - left > 700:
                continue
            for lines in (1, 2, 3):
                bottom = y + NOTE_LINE_HEIGHT * lines - 1
                if bottom >= height or mask[bottom * width + left:bottom * width + right] != run.group():
                    continue
                if any(image.getpixel((x, line)) != WHITE for x in (left, right - 1)
                       for line in range(y + 1, bottom)):
                    continue
                frame = (left, y, right, bottom + 1)
                if image.crop(frame).tobytes() != baseline.crop(frame).tobytes():
                    yield frame


def tooltip_line(image, ocr, region):
    mask = workshop.stock.label_mask(image, region, WHITE, ocr)
    if mask is None:
        raise VisionError("Original tooltip frame contains an empty measured line")
    values = [ocr.text(mask.resize((mask.width * scale, mask.height * scale), ocr.Image.Resampling.LANCZOS))
              for scale in (5, 6, 7)]
    # The downsampled GOG label's adjacent P/G strokes are consistently read as O.
    values = [value.replace("UPORADE ", "UPGRADE ").replace("THIS UNIT; DISBAND", "THIS UNIT: DISBAND")
              for value in values]
    return consensus(values)


def overlaps(first, second):
    return max(first[0], second[0]) < min(first[2], second[2]) and max(first[1], second[1]) < min(first[3], second[3])


def tooltip_elements(image, ocr, frame, controls, target):
    left, top, right, bottom = frame
    children = []
    for ordinal, y in enumerate(range(top, bottom, NOTE_LINE_HEIGHT), 1):
        region = (left + 1, y + 1, right - 1, y + NOTE_LINE_HEIGHT - 1)
        children.append(element(f"tooltip-line-{ordinal}", "text", tooltip_line(image, ocr, region),
                                bounds(image, region, {WHITE}), "glyph-pixels", "tooltip"))
    return [element("tooltip", "tooltip", " ".join(row["label"] for row in children), list(frame),
                    "continuous-painted-border", target=target,
                    overlaps=[identity for identity, control in controls.items() if overlaps(frame, control["bounds"])]),
            *children]


def center(box):
    left, top, right, bottom = box
    return [(left + right) // 2, (top + bottom) // 2]


def controls_from_baseline(locations):
    measured = {row["id"]: row for row in locations}
    identifiers = (
        *ACTION_NAMES, *PASSIVE, *(f"preset-{row}-{col}" for row in range(7) for col in range(2)),
        *(f"roster-{col}" for col in range(10)), "roster-scroll-left", "roster-scroll-right", "draft-name",
    )
    return {name: measured[name] for name in identifiers}


def hover_geometry(image, baseline, target):
    region = target["bounds"]
    actual = image.crop(region)
    original = baseline.crop(region)
    if target["role"] != "button" or actual.tobytes() == original.tobytes():
        return None
    colors = {color for _, color in actual.getcolors() or ()}
    if not colors.intersection(FOCUS_COLORS):
        return None
    return element("hover-highlight", "selection-highlight", target["label"],
                   bounds(image, region, FOCUS_COLORS), "painted-focus-pixels", target=target["id"], selected=True)


def observed_hover(driver, vision, directory, snapshots, baseline, controls, name, target, point):
    box_history = []
    images = []
    time.sleep(snapshots["initial_wait_ms"] / 1000)
    for index in range(snapshots["count"]):
        path = directory / f"{name}-{index}.png"
        driver.snapshot(path)
        with vision.Image.open(path) as source:
            image = source.convert("RGB")
        if image.size != baseline.size:
            raise ProtocolError("Original Workshop tooltip viewport changed")
        box_history.append(list(tooltip_frames(image, baseline)))
        images.append(image)
        if index + 1 < snapshots["count"]:
            time.sleep(snapshots["between_samples_ms"] / 1000)
    if input_position(driver) != point:
        raise ProtocolError(f"Original pointer did not land on the declared target {name}")
    latest = images[-1]
    caption_box = (390, 584, 630, 615)
    if latest.crop(caption_box).tobytes() != baseline.crop(caption_box).tobytes():
        raise ProtocolError(f"Original Workshop caption changed during tooltip observation {name}")
    frames = box_history[-1]
    if len(frames) > 1 or frames != box_history[-2]:
        raise VisionError(f"Original tooltip frame did not settle at {name}: {box_history}")
    if not frames and any(box_history):
        raise VisionError(f"Original absent tooltip had a transient frame at {name}")
    if frames and latest.crop(frames[0]).tobytes() != images[-2].crop(frames[0]).tobytes():
        raise VisionError(f"Original tooltip glyphs did not settle at {name}")
    elements = tooltip_elements(latest, vision.vision, frames[0], controls, target) if frames else []
    if target:
        highlight = hover_geometry(latest, baseline, controls[target])
        if highlight:
            elements.append(highlight)
    absent = None if frames else {"samples": snapshots["count"], "stable_marker": "Design Workshop caption"}
    return {"id": name, "target": target, "pointer": point, "absence": absent,
            "locations": {"space": spatial.VIEWPORT_SPACE, "size": list(latest.size), "elements": elements}}


def audio_panel(driver, vision, directory, fixture, world):
    START.base.raw_key(driver, "ctrl+i")
    stock = config_audio.observe(driver, directory / "audio-stock.png", vision, "open", world)["panel"]
    for name in ("MUSIC", "VOICE"):
        if not stock["buttons"][name]["selected"]:
            raise ProtocolError("Original audio defaults differ")
        config_audio.click_center(driver, stock["buttons"][name]["painted_bounds"])
    actual = config_audio.observe(driver, directory / "audio-isolated.png", vision, "open", world)["panel"]
    elements = []
    for name in ("MAIN", "SFX", "VOICE", "MUSIC"):
        row = actual["buttons"][name]
        if row["selected"] is not fixture[name.lower()]:
            raise ProtocolError(f"Original {name} isolation toggle differs")
        elements.append(element(name.lower(), "audio-toggle", row["label"], row["painted_bounds"],
                                "native-state-and-painted-control", selected=row["selected"]))
    config_audio.click_center(driver, actual["buttons"]["OK"]["painted_bounds"])
    config_audio.observe(driver, directory / "audio-accepted.png", vision, "cancel", world)
    return {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "elements": elements}


def audio_sample(driver, directory, environment, config, name, after=None):
    streams = monitor.list_devices("sink-inputs", environment)
    (directory / f"audio-{name}-streams.json").write_text(json.dumps(streams, indent=2) + "\n")
    if len(streams) != 1:
        raise ProtocolError("Original Workshop audio requires one playback stream on its private monitor")
    properties = streams[0].get("properties", {})
    identity = [properties.get(k, "").lower() for k in ("application.name", "application.process.binary", "node.name")]
    if not any("terranx.exe" in field for field in identity):
        raise ProtocolError("Workshop monitor could not bind the stream to the original process")

    def delayed_pointer():
        time.sleep(.46)
        move(driver, after)

    with ThreadPoolExecutor(max_workers=1) as workers:
        event = workers.submit(delayed_pointer) if after else None
        stats = monitor.record(directory / f"audio-{name}.pcm", environment, seconds=config["window_ms"] / 1000)
        if event:
            event.result()
    (directory / f"audio-{name}-stats.json").write_text(json.dumps(stats, indent=2) + "\n")
    if stats["peak"] == 0:
        result = "silence"
    elif stats["peak"] >= 128 and stats["signal_samples"] >= monitor.RATE // 20:
        result = "signal"
    else:
        raise ProtocolError(f"Original Workshop audio window yielded ambiguous PCM at {name}")
    return {"id": name, "pointer_after": after, "classified_pcm": result, "playback_streams": len(streams)}


def capture(driver, observer, vision, directory, environment, fixture):
    terrain = START.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.casefold() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    world = START.setup(driver, observer, vision, directory, fixture["seed"])
    audio_controls = audio_panel(driver, vision, directory, fixture["audio"], world)
    neutral = fixture["neutral"]
    move(driver, neutral)
    START.base.raw_key(driver, "u")
    frame = directory / "baseline.png"
    initial = workshop.observe(driver, vision, frame, "workshop", 1, None)
    controls = controls_from_baseline(initial["locations"]["elements"])
    with vision.Image.open(frame) as source:
        baseline = source.convert("RGB")
    if initial["world"] != world:
        raise ProtocolError("Original opening changed the all-player map world")

    def guard():
        state = workshop.current_state(driver, "workshop")
        if any(state[key] != initial[key] for key in ("draft", "world", "prototypes", "queue")):
            raise ProtocolError("Original hover changed the draft, prototype table, world or city queue")

    def sample(name, target, point, park=False, sent=False):
        if park:
            move(driver, neutral)
            time.sleep(.25)
        if not sent:
            move(driver, point)
        row = observed_hover(driver, vision, directory, fixture["settling_samples"], baseline, controls, name, target, point)
        guard()
        print(f"Captured {name}", file=sys.stderr, flush=True)
        return row

    trace = [sample("neutral", None, neutral)]
    for identity, control in controls.items():
        position = center(control["bounds"])
        if re.fullmatch(r"roster-[0-9]", identity):
            position[1] = 720
        trace.append(sample(f"hover-{identity}", identity, position, park=True))

    cancel = center(controls["cancel"]["bounds"])
    trace.append(sample("hover-cancel-offset", "cancel", [cancel[0] + 18, cancel[1] + 3], park=True))
    trace.append(sample("move-from-cancel-to-done", "done", center(controls["done"]["bounds"])))
    trace.append(sample("leave-done", None, neutral))
    audio = [audio_sample(driver, directory, environment, fixture["audio"], "neutral")]
    audio.append(audio_sample(driver, directory, environment, fixture["audio"], "enter-cancel", cancel))
    trace.append(sample("hover-cancel-audio", "cancel", cancel, sent=True))
    audio.append(audio_sample(driver, directory, environment, fixture["audio"], "leave-cancel", neutral))
    trace.append(sample("leave-cancel-audio", None, neutral, sent=True))
    if [row["classified_pcm"] for row in audio] != ["silence", "signal", "silence"]:
        raise ProtocolError("Original Cancel hover did not reproduce the isolated audio signal")
    trace.append(sample("hover-cancel-before-close", "cancel", cancel))

    driver.click(*cancel)
    closed = workshop.observe(driver, vision, directory / "closed.png", "map", 1, None)
    with vision.Image.open(directory / "closed.png") as source:
        if list(tooltip_frames(source.convert("RGB"), baseline)):
            raise ProtocolError("Closing the original Workshop left an original tooltip overlay")
    if any(closed[key] != initial[key] for key in ("world", "prototypes", "queue")):
        raise ProtocolError("Closing the original Workshop changed persistent state")
    move(driver, neutral)
    START.base.raw_key(driver, "u")
    trace.append(sample("reopen-neutral", None, neutral, sent=True))
    return terrain, {
        "initial_locations": initial["locations"], "world": world, "draft": initial["draft"],
        "prototype_table": initial["prototypes"], "queue": initial["queue"], "trace": trace,
        "audio_controls": audio_controls, "audio": audio,
        "closed": {"control": cancel, "screen": closed["screen"], "locations": closed["locations"], "tooltip": None},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original root Workshop tooltip case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-tooltips-", dir=args.artifacts))
    print(f"Private original Workshop tooltip captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        environment = close.enter_context(monitor.private_sink(directory))
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        for key in ("PULSE_SERVER", "PIPEWIRE_RUNTIME_DIR"):
            driver.env[key] = environment[key]
        terrain, output = capture(driver, observer, vision, directory, environment, case["input"])
        stamp = hashlib.sha256(geometry.fingerprint().encode("ascii"))
        for path in (Path(__file__), CASES, *(Path(module.__file__) for module in (config_audio, monitor, workshop))):
            stamp.update(path.read_bytes())
        metadata = dict(driver.metadata, contract=case["algorithm"], adapter_sha256=stamp.hexdigest(),
                        map_sha256=hashlib.sha256(terrain).hexdigest(), audio_sample_rate=monitor.RATE,
                        audio_format=monitor.FORMAT, audio_channels=monitor.CHANNELS,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original Workshop tooltip capture failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
