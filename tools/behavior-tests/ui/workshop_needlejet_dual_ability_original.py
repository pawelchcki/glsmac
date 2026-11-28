#!/usr/bin/env python3
"""Observe two compatible Needlejet abilities and restore the original saved design."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import save_load_locations_original as files
from ui import spatial
from ui import workshop_needlejet_dual_ability_contract as contract
from ui import workshop_needlejet_original as aircraft
from ui import workshop_neural_abilities_original as neural
from ui.vision import VisionError


STOCK = neural.STOCK
STARTUP = neural.STARTUP
GEOMETRY = neural.geometry
SPECIAL = neural.special
CASES = Path(__file__).resolve().parent / "cases/design-workshop-needlejet-dual-ability.json"


def fingerprint():
    digest = hashlib.sha256(neural.fingerprint().encode("ascii") + aircraft.fingerprint().encode("ascii"))
    digest.update(files.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prepare_source(driver):
    matches = [path for path in (driver.work / "game").iterdir() if path.name.lower() == "gaians.txt"]
    if len(matches) != 1:
        raise ProtocolError("Original dual-ability Needlejet requires the Gaian source file")
    source, = matches
    original = source.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if original.count(marker) != 1:
        raise ProtocolError("Original dual-ability Needlejet starting technology marker differs")
    added = b"".join(b"TECH, " + tech.encode("ascii") + b", "
                     for tech in contract.FIXTURE["added_starting_technologies"])
    fixture = original.replace(marker, b"TECH, Ecology, " + added + b"SOCIAL,")
    source.write_bytes(fixture)
    return {"original_sha256": hashlib.sha256(original).hexdigest(),
            "overridden_sha256": hashlib.sha256(fixture).hexdigest()}


def ability_cards(image, ocr, state, observed):
    element = files.element
    window, local = observed
    x, y, _, _ = window["client_bounds"]
    frames = GEOMETRY.painted_cards(image.load())
    color = STOCK.WORKSHOP_TEXT
    light = STOCK.PICKER_LABEL
    two = state["draft"]["ability_flags"] == contract.BOTH
    rows = []

    def add_card(identity, title):
        native = GEOMETRY.geometry.translate_rect(local[identity], x, y)
        paint = GEOMETRY.geometry.card_frame(native)
        if tuple(paint) not in frames:
            raise VisionError(f"Original dual-ability Needlejet {identity} native rectangle differs from paint")
        rows.append(element(identity, "card", title, paint, "native-rect-and-paint", "workshop", native_bounds=native))
        return paint

    add_card("chassis", "Chassis")
    label, ink = aircraft.chassis_label(image, ocr, (248, 232, 347, 248))
    if ink is None:
        raise VisionError("Original dual-ability Needlejet chassis lacks a visible name")
    rows.extend((
        SPECIAL.glyph(image, ocr, "chassis-heading", (261, 175, 328, 192), color, "chassis"),
        element("chassis-name", "text", label, ink, "glyph-pixels", "chassis"),
        SPECIAL.glyph(image, ocr, "chassis-domain", (284, 248, 300, 260), color, "chassis"),
        SPECIAL.glyph(image, ocr, "chassis-movement", (302, 248, 312, 260), color, "chassis"),
    ))
    for slot in (1, 2):
        identity = f"ability-{slot}"
        left, top, right, _ = add_card(identity, f"Special Ability {slot}")
        rows.extend((
            SPECIAL.glyph(image, ocr, f"{identity}-heading", (left + 15, top + 1, right - 15, top + 18), color, identity),
            SPECIAL.glyph(image, ocr, f"{identity}-heading-line-2", (left + 15, top + 17, right - 15, top + 38),
                          color, identity),
        ))
    first_name = (678, 330, 777, 343)
    ink_color = color if SPECIAL.NESTED.measure_glyph(image, first_name, color) else light
    rows.extend((
        SPECIAL.glyph(image, ocr, "ability-1-name", first_name, ink_color, "ability-1"),
        SPECIAL.glyph(image, ocr, "ability-1-detail", (678, 343, 777, 355), light, "ability-1"),
        SPECIAL.glyph(image, ocr, "ability-2-name", (677, 414, 777, 437), color, "ability-2"),
    ))
    if two:
        gains = SPECIAL.glyph(image, ocr, "ability-2-detail-1", (742, 422, 777, 437), light, "ability-2")
        if gains["label"] == "SAINS":
            gains["label"] = "GAINS"
        rows.extend((gains, SPECIAL.glyph(image, ocr, "ability-2-detail-2", (677, 436, 777, 451), light, "ability-2")))
    rows.extend((
        SPECIAL.glyph(image, ocr, "preview-name", (386, 202, 638, 225), color, "workshop"),
        SPECIAL.glyph(image, ocr, "material-quote", (470, 225, 551, 241), color, "workshop"),
        SPECIAL.glyph(image, ocr, "design-stats", (410, 419, 614, 444), color, "workshop"),
        SPECIAL.glyph(image, ocr, "status", (309, 646, 708, 673), color, "workshop"),
    ))
    for name, region in (
        ("apply", (242, 488, 349, 510)),
        ("done", (242, 514, 349, 536)),
        ("cancel", (674, 514, 781, 536)),
    ):
        native = GEOMETRY.geometry.translate_rect(local[name], x, y)
        paint = files.bounds(image, region, spatial.CONTROL_FILL)
        if paint != native:
            raise VisionError(f"Original dual-ability Needlejet {name} painted and native bounds differ")
        left, top, right, bottom = paint
        label = SPECIAL.glyph(image, ocr, f"{name}-label", (left + 3, top + 2, right - 3, bottom - 2),
                              SPECIAL.BLACK, name)
        rows.extend((element(name, "button", label["label"], paint, "native-rect-and-paint", "workshop",
                             native_bounds=native), label))
    root = element("workshop", "group", "Measured Needlejet abilities, quote and controls",
                   files.union([row["bounds"] for row in rows]), "visible-element-union")
    return [root, *rows]


def file_selector(image, ocr, action, screen):
    title_region = (478, 162, 545, 178)
    title = files.text(image, title_region, files.TEAL, ocr)
    outline = files.bounds(image, (352, 151, 672, 546), {files.FRAME})
    title_frame = files.bounds(image, (357, 158, 668, 182), {files.SELECTOR_TITLE_FRAME})
    return [
        files.element("visible-outline", "dialog", title, outline, "painted-outline"),
        files.element("title-panel", "panel", "Title panel", title_frame, "painted-frame", "visible-outline"),
        files.element("caption", "caption", title, files.bounds(image, title_region, {files.TEAL}),
                      "glyph-pixels", "title-panel"),
        *files.file_entries(image, screen, ocr),
        *files.filename(image, contract.SELECTORS[action], ocr),
        *files.buttons(image, ocr, False),
    ]


def render_state(image, vision, step, state, geometry, before):
    if image.size != tuple(contract.SIZE):
        raise VisionError("Original dual-ability Needlejet requires the unscaled viewport")
    ocr = vision.vision
    if step.screen == "workshop":
        elements = ability_cards(image, ocr, state, geometry)
    elif step.screen in contract.ROWS:
        _, locations = neural.locate(image, vision, step.screen, 2)
        return locations
    elif step.screen in ("save", "load"):
        elements = file_selector(image, ocr, step.action, step.screen)
    elif step.screen == "load-summary":
        with vision.Image.open(before) as source:
            return files.locate(image, source.convert("RGB"), "load-summary", ocr)
    else:
        vision.require_text(image, (16, 526, 105, 551), "MENU")
        elements = []
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": elements}


def observe(driver, path, vision, step, save, baseline, before):
    previous = None
    diagnostic = None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(path)
        try:
            state = STOCK.live_state(driver)
            other = [row for row in state["prototypes"] if row["slot"] not in (65, 66)]
            if baseline is not None and (state["world"] != baseline["world"] or other != baseline["prototypes"]):
                raise ProtocolError("Original dual-ability Needlejet changed player world or other active designs")
            native = GEOMETRY.native_bounds(driver) if step.screen == "workshop" else None
            with vision.Image.open(path) as source:
                locations = render_state(source.convert("RGB"), vision, step, state, native, before)
            active = {row["slot"]: row for row in state["prototypes"]}
            point = {"action": step.action, "screen": step.screen, "modal_state": state["modal_state"],
                     "workshop_open": state["workshop_open"], "draft": state["draft"], "dual_design": active.get(65),
                     "single_design": active.get(66), "save_present": save.is_file(), "locations": locations}
            contract.validate_point(point, step)
        except (ProtocolError, VisionError, ValueError) as failure:
            diagnostic = failure
            previous = None
        else:
            if point == previous:
                return point, state
            previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original dual-ability Needlejet {step.action} did not settle: {diagnostic}")


def capture(driver, observer, vision, directory):
    terrain = STARTUP.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    save = driver.work / "game/saves" / contract.FILE_NAME
    if save.exists():
        raise ProtocolError("Original dual-ability Needlejet fixture already contains its private save")
    trace = []
    worlds = {}
    initial = None
    saved_digest = None
    for step in contract.STEPS:
        if step.control == "type-save-name":
            subprocess.run(["xdotool", "type", "--clearmodifiers", "--delay", "90", contract.FILE_NAME],
                           env=driver.env, check=True, timeout=10)
        else:
            neural.COMPONENT.send_control(driver, step.control)
        baseline_frame = directory / "leave-single.png" if step.screen == "load-summary" else None
        point, state = observe(driver, directory / f"{step.action}.png", vision, step, save, initial, baseline_frame)
        if initial is None:
            initial = state
        if step.action in contract.WORLD_SNAPSHOTS:
            worlds[step.action] = state["world"]
        if step.action == "confirm-save":
            if save.stat().st_size <= 0:
                raise ProtocolError("Original dual-ability Needlejet Save produced an empty file")
            saved_digest = hashlib.sha256(save.read_bytes()).digest()
        trace.append(point)
        (directory / "dual-ability-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    output = {"trace": trace, "world_snapshots": dict(sorted(worlds.items())),
              "initial_prototypes": initial["prototypes"],
              "save_unchanged": saved_digest == hashlib.sha256(save.read_bytes()).digest()}
    contract.validate_output(output)
    return terrain, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    case, = load_request()["cases"]
    contract.validate_case(case)
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="needlejet-dual-ability-", dir=args.artifacts))
    print(f"Private original dual-ability Needlejet artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = prepare_source(driver)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original dual-ability Needlejet observer changed during capture")
        metadata = dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                        map_sha256=hashlib.sha256(terrain).hexdigest(), gaian_source=source,
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original dual-ability Needlejet failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
