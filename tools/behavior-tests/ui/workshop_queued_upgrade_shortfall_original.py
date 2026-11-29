#!/usr/bin/env python3
"""Observe the original Workshop bulk Upgrade refusal with nonempty production."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import workshop_queued_upgrade_original as funded
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-queued-upgrade-shortfall.json"
SOLO = "design-workshop-individual-upgrade"
BULK = "design-workshop-queued-upgrade"
SOLO_ID = "workshop-individual-upgrade-insufficient-energy"
SOLO_BUILD = "built"
BULK_SELECT = "select-source-design"
START = funded.START
OBSERVED_GAME = ("world", "human_base", "energy", "rival_queues", "prototypes", "map_selection")
EXECUTABLE_METADATA = ("executable_sha256", "assets_sha256", "engine_version")


def frozen_record(name):
    case_path = HERE / "cases" / f"{name}.json"
    record_path = HERE / "observations" / f"smacx-gog-2.0-{name}.json"
    recorded = read_json(record_path)
    if recorded["repeat"] != 2:
        raise ProtocolError(f"Original {name} record needs two independent repeats")
    return validate_observations(recorded, read_json(case_path)), recorded["reference"], (case_path, record_path)


def references(config):
    solo, solo_meta, solo_paths = frozen_record(SOLO)
    bulk, bulk_meta, bulk_paths = frozen_record(BULK)
    prefix, = bulk.values()
    before_quote = []
    for row in prefix["trace"]:
        before_quote.append(row)
        if row["action"] == BULK_SELECT:
            break
    if (not before_quote or before_quote[-1]["action"] != BULK_SELECT
            or [step["id"] for step in config["steps"][:len(before_quote)]]
            != [row["action"] for row in before_quote]):
        raise ProtocolError("Original shortfall must follow the funded queue population route")
    built = solo[SOLO_ID]["trace"][0]
    if built["action"] != SOLO_BUILD:
        raise ProtocolError("Original low-energy comparator has no independently recorded unit birth")
    for key in (*EXECUTABLE_METADATA, "map_sha256"):
        if solo_meta[key] != bulk_meta[key]:
            raise ProtocolError(f"Original paired references differ in {key}")
    return before_quote, built, solo_meta, bulk_meta, (*solo_paths, *bulk_paths)


def shortfall_locations(image, ocr):
    if image.size != (1024, 768):
        raise VisionError("Original Workshop shortfall requires an unscaled viewport")
    quote = funded.quote_ui
    frame_ink = {quote.GREEN_OUTLINE}
    label_ink = {quote.TEXT_INK}
    caption_box = (352, 294, 673, 313)
    reader = funded.upgrade.dialog.NoticeVision(ocr)
    caption = reader.text(image, caption_box)
    if caption != "OPERATIONS DIRECTOR":
        raise VisionError("Original Workshop shortfall title is absent")
    outer_outline = funded.bounds(image, (164, 282, 859, 485), frame_ink)
    items = [
        funded.element("dialog", "dialog", caption, outer_outline, "painted-inset-outline"),
        funded.element("title-panel", "panel", "Caption", funded.bounds(image, (174, 287, 849, 317), frame_ink),
                       "painted-frame", "dialog"),
        funded.element("caption", "caption", caption, funded.bounds(image, caption_box, label_ink),
                       "glyph-pixels", "title-panel"),
        funded.element("portrait", "image", "Operations Director illustration",
                       funded.bounds(image, (175, 317, 380, 440), {quote.PORTRAIT_OUTLINE}),
                       "painted-frame", "dialog"),
        funded.element("message-panel", "panel", "Upgrade shortfall",
                       funded.bounds(image, (382, 317, 849, 390), frame_ink), "painted-frame", "dialog"),
    ]
    text = []
    for index, (top, bottom) in enumerate(((323, 342), (342, 363), (363, 383))):
        region = (385, top, 845, bottom)
        line = reader.text(image, region)
        text.append(line)
        items.append(funded.element(f"message-{index}", "text", line, funded.bounds(image, region, label_ink),
                                    "glyph-pixels", "message-panel"))
    price = re.search(r"WOULD COST ([0-9]+) ENERGY CREDITS", text[1])
    reserve = re.search(r"ONLY ([0-9]+) CREDITS IN RESERVE", text[2])
    if not price or not reserve or int(price[1]) <= int(reserve[1]):
        raise VisionError(f"Original Workshop shortfall does not provide price and reserve: {text}")
    search = (177, 440, 845, 478)
    pixels = image.load()
    control_rows = [y for y in range(search[1], search[3])
                    if any(pixels[x, y] in funded.spatial.CONTROL_FILL for x in range(search[0], search[2]))]
    if not control_rows or control_rows != list(range(control_rows[0], control_rows[-1] + 1)):
        raise VisionError("Original shortfall does not show a single painted response row")
    ok_search = (492, 455, 529, 472)
    label = reader.text(image, ok_search, black=True)
    if label != "OK":
        raise VisionError("Original Workshop shortfall footer does not show OK")
    items.extend((
        funded.element("ok", "button", label, funded.bounds(image, search, funded.spatial.CONTROL_FILL),
                       "painted-control", "dialog"),
        funded.element("ok-label", "text", label, funded.bounds(image, ok_search, {quote.BLACK_INK}),
                       "glyph-pixels", "ok"),
    ))
    return items, {"caption": caption, "lines": text, "cost_energy": int(price[1]), "available_energy": int(reserve[1]),
                   "responses": [label]}


def observe_shortfall(driver, vision, directory, step):
    frame = directory / f"{step['id']}.png"
    previous = None
    diagnostic = None
    until = time.monotonic() + 39
    while time.monotonic() < until:
        driver.snapshot(frame)
        try:
            state, prototypes, _ = funded.earlier_queue.native_state(driver, "quote")
            if (state["world"]["turn"], state["modal_state"], state["workshop_open"]) != (4, 2, True):
                raise VisionError("Original Workshop shortfall modal is absent")
            with vision.Image.open(frame) as source:
                items, notice = shortfall_locations(source.convert("RGB"), vision.vision)
            if notice["available_energy"] != state["energy"]["1"]:
                raise ProtocolError("Original Workshop shortfall and native treasury disagree")
            point = dict(state, prototypes=prototypes, upgrade_quote=None, notice=notice, action=step["id"],
                         control=step["control"], screen="shortfall",
                         locations={"space": funded.spatial.VIEWPORT_SPACE, "size": [1024, 768], "elements": items})
        except (VisionError, ValueError) as error:
            previous = None
            diagnostic = error
        else:
            if point == previous:
                return point
            previous = point
        time.sleep(.25)
    raise ProtocolError(f"Original Workshop shortfall at {step['id']} did not settle: {diagnostic}")


def capture(driver, observer, vision, directory, config, prefix, built):
    preparation = directory / "produce-source-unit"
    preparation.mkdir()
    terrain, source = funded.individual.prepare_unit(driver, observer, vision, preparation, 0)
    trace = []
    for index, step in enumerate(config["steps"]):
        control = step.get("control")
        if isinstance(control, str):
            START.base.raw_key(driver, control)
        elif control:
            driver.click(*control)
        if step.get("park"):
            funded.pointer.move(driver, [20, 20])
        if step["screen"] == "shortfall":
            point = observe_shortfall(driver, vision, directory, step)
        else:
            point = funded.observe(driver, vision, directory, step)
            point["notice"] = None
        if index == 0 and any(point[key] != built[key] for key in ("world", "human_base", "map_selection", "energy")):
            raise ProtocolError("Fresh original low-energy build differs from the independent map-action record")
        if index < len(prefix):
            same = ("world", "human_base", "rival_queues", "prototypes", "map_selection", "queue", "picker", "draft")
            if any(point[key] != prefix[index][key] for key in same):
                raise ProtocolError(f"Original low-energy queue setup differs from the funded route at {step['id']}")
        if trace:
            if any(point[key] != trace[0][key] for key in OBSERVED_GAME):
                raise ProtocolError(f"Original Workshop refusal changed game state at {step['id']}")
        if index >= len(prefix) and point["queue"] != prefix[-1]["queue"]:
            raise ProtocolError("Original Workshop refusal changed the stored waiting rows")
        trace.append(point)
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    return terrain, source, trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Workshop queue shortfall case")
    case, = request["cases"]
    prefix, built, solo, bulk, paths = references(case["input"])
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-queued-upgrade-shortfall-", dir=args.artifacts))
    print(f"Private original Workshop shortfall captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        terrain, source, trace = capture(driver, observer, vision, directory, case["input"], prefix, built)
        map_digest = hashlib.sha256(terrain).hexdigest()
        if (any(driver.metadata[key] != solo[key] for key in EXECUTABLE_METADATA)
                or map_digest != solo["map_sha256"] or source != solo["gaian_sources"][SOLO_ID]):
            raise ProtocolError("Original shortfall reference changed the prior map/build or low-energy faction input")
        fingerprint = hashlib.sha256(funded.individual.fingerprint().encode("ascii"))
        for path in (Path(__file__), Path(funded.__file__), Path(funded.quote_ui.__file__), CASES, *paths):
            fingerprint.update(path.read_bytes())
        metadata = dict(driver.metadata, adapter_sha256=fingerprint.hexdigest(), contract=case["algorithm"],
                        map_sha256=map_digest, gaian_source=source, ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256,
                        paired_adapters={SOLO: solo["adapter_sha256"], BULK: bulk["adapter_sha256"]})
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": {"trace": trace}}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original Workshop Upgrade shortfall failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
