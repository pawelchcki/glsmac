#!/usr/bin/env python3
"""Observe original named landmarks, erasure, and persistence through Save/Load."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import diplomacy_live_original as diplomacy
from state_trace import original, rendered_world_original as rendered, world_locations_original as census
from ui import resign_locations_original as dialogs
from ui import save_load_locations_original as chooser
from ui import workshop_production_original as production
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/landmark-locations.json"
LANDMARK_COUNT = 0x00949890
LANDMARK_TABLE = 0x00949894
CURSOR = 0x23C08
FRAME = {(35, 59, 34), (49, 78, 44)}
DRAFT_COLOR = (120, 164, 212)
LANDMARK_INK = (255, 255, 255)
MAP_LABEL_REGION = (480, 327, 580, 344)


def fingerprint():
    digest = hashlib.sha256(rendered.fingerprint().encode("ascii") + chooser.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, Path(dialogs.__file__), Path(dialogs.menu.__file__),
                 Path(dialogs.menu.glyphs.__file__), Path(census.__file__), Path(diplomacy.__file__),
                 Path(production.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def native_controls(driver, initial, identities):
    raw = original.native(driver)
    if raw != initial:
        raise ProtocolError("Original landmark action changed a guarded all-player world field")
    _, _, _, camera = rendered.native_scene(driver, raw, identities.state(raw, "core"))
    memory = original.NativeMemory(driver)
    try:
        count = memory.image_word(LANDMARK_COUNT)
        if count > 64:
            raise ProtocolError("Original landmark count outside its native table")
        markers = []
        for slot in range(count):
            address = memory.address(LANDMARK_TABLE + slot * 40)
            x, y, name = struct.unpack("<ii32s", memory.read(address, 40))
            text = name.partition(b"\0")[0].decode("latin1")
            if not (text and 0 <= x < raw["map"]["width"] and 0 <= y < raw["map"]["height"] and (x + y) % 2 == 0):
                raise ProtocolError("Original landmark record has invalid text or position")
            markers.append({"slot": slot, "tile": [x, y], "label": text})
        block = memory.read(memory.address(rendered.MAP_CONSOLE + CURSOR), 264)
        cursor_index, _, *coordinates = struct.unpack("<66i", block)
        cursor = [coordinates[cursor_index], coordinates[cursor_index + 32]] if 0 <= cursor_index < 32 else None
        return {"camera": camera, "cursor": cursor,
                "mode": memory.image_word(production.MAP_MODE, signed=True),
                "selection": memory.image_word(production.MAP_SELECTION, signed=True),
                "modal": memory.image_word(dialogs.MODAL_STATE, signed=True), "landmarks": markers}
    finally:
        memory.close()


def glyph(image, ocr, box, color, expected):
    observed = dialogs.text(image, box, color, ocr, compact=True)
    if observed != expected.replace(" ", ""):
        raise VisionError(f"Original landmark label {observed!r} differs from {expected!r}")
    return {"label": expected, "bounds": dialogs.bounds(image, box, {color})}


def name_dialog(image, ocr, draft):
    # A blinking caret is a tall single-pixel stroke at the end of the field.
    caret = [x for x in range(231, 840)
             if sum(image.getpixel((x, y)) == DRAFT_COLOR for y in range(294, 315)) >= 18]
    if len(caret) > 1:
        raise VisionError("Original landmark name has an ambiguous input caret")
    field = (231, 297, caret[0] if caret else 840, 312)
    value = None
    if draft:
        value = glyph(image, ocr, field, DRAFT_COLOR, draft)
    elif DRAFT_COLOR in set(image.crop(field).getdata()):
        raise VisionError("Original landmark name field is not empty")
    return {
        "caption": glyph(image, ocr, (403, 264, 621, 283), dialogs.BLUE, "ENTER NAME FOR LANDMARK"),
        "caption_frame": dialogs.bounds(image, (174, 256, 851, 285), FRAME),
        "name_frame": dialogs.bounds(image, (175, 286, 846, 324), FRAME),
        "label": glyph(image, ocr, (182, 292, 231, 315), DRAFT_COLOR, "NAME:"),
        "draft": value,
        "controls": [
            dialogs.control(image, ocr, (179, 332, 509, 356), (318, 335, 369, 354), "OK"),
            dialogs.control(image, ocr, (512, 332, 843, 356), (617, 335, 739, 354), "CANCEL"),
        ],
    }


def erase_dialog(image, ocr, label, affirmative):
    question_box = (179, 287, 844, 311)
    message = dialogs.text(image, question_box, dialogs.BLUE, ocr)
    if "ERASE THE LANDMARK" not in message or label not in message:
        raise VisionError("Original erase prompt did not name the recorded landmark")
    choices = []
    for i, (top, name) in enumerate(((320, "NO"), (342, "YES"))):
        area = (182, top, 840, top + 20)
        selected = image.getpixel((815, top + 9)) in dialogs.SELECTED
        if selected != (i == int(affirmative)):
            raise VisionError("Original erase prompt's active choice differs")
        box = (183, top + 1, 267, top + 19)
        observed = dialogs.text(image, box, dialogs.BLACK, ocr).rstrip(".")
        if observed != name and (name, observed) != ("YES", "YOS"):
            raise VisionError("Original erase prompt did not paint the expected choice labels")
        choices.append({"label": name, "selected": selected,
                        "bounds": dialogs.bounds(image, area, dialogs.SELECTED if selected else dialogs.NORMAL),
                        "glyph_bounds": dialogs.bounds(image, box, {dialogs.BLACK})})
    return {
        "caption": glyph(image, ocr, (403, 264, 621, 283), dialogs.BLUE, "OPERATIONS DIRECTOR"),
        "caption_frame": dialogs.bounds(image, (174, 256, 851, 285), FRAME),
        "prompt": {"label": label, "bounds": dialogs.bounds(image, question_box, {dialogs.BLUE})},
        "prompt_frame": dialogs.bounds(image, (175, 285, 846, 315), FRAME),
        "choices": choices,
        "ok": dialogs.control(image, ocr, (180, 369, 841, 396), (488, 372, 533, 391), "OK"),
    }


def load_summary(image, ocr):
    return {
        "caption": glyph(image, ocr, (398, 261, 627, 282), dialogs.BLUE, "DIFFICULTY LEVEL: CITIZEN"),
        "caption_frame": dialogs.bounds(image, (195, 254, 829, 285), FRAME),
        "leader": glyph(image, ocr, (463, 290, 697, 310), dialogs.BLUE, "LADY DEIRDRE OF THE GAIANS"),
        "year": glyph(image, ocr, (492, 309, 666, 329), dialogs.BLUE, "MISSION YEAR 2101"),
        "portrait_paint": dialogs.bounds(image, (196, 284, 335, 448), {(30, 53, 30)}),
        "controls": chooser.buttons(image, ocr, True),
    }


def map_paint(image, context, menu_vision, panel, marker):
    context.require_text(image, (785, 572, 1013, 598), "TURN COMPLETE")
    menu = dialogs.menu.observe(image, menu_vision)
    if len(menu["headers"]) != (0 if panel == "map" else 9):
        raise VisionError("Original landmark map menu has not settled")
    child = menu["child"]
    choices = None
    if panel == "cascade":
        if not child or child["parent_index"] != 3:
            raise VisionError("Original landmark Map cascade has not appeared")
        choices = [row for row in child["rows"] if row.get("label") in ("NAME LANDMARK", "ERASE LANDMARK")]
        if len(choices) != 2:
            raise VisionError("Original Map cascade did not show both landmark choices")
    elif child:
        raise VisionError("Original landmark Map cascade remains open")
    label = None
    if not child:
        if marker:
            label = glyph(image, context.vision, MAP_LABEL_REGION, LANDMARK_INK, marker["label"])
        elif LANDMARK_INK in set(image.crop(MAP_LABEL_REGION).getdata()):
            raise VisionError("Original empty label region still paints a landmark")
    return {"menu_headers": menu["headers"], "landmark_commands": choices, "label": label}


def observe(driver, context, menu_vision, filename, step, world, identities, config, reference_frame):
    previous, failure = None, None
    deadline = time.monotonic() + 28
    panel = step["panel"]
    expected_marker = {"slot": 0, "tile": config["target"], "label": config["label"]}
    expected = [expected_marker] if step.get("named") else []
    while time.monotonic() < deadline:
        driver.snapshot(filename)
        try:
            native = native_controls(driver, world, identities)
            if native["landmarks"] != expected:
                raise VisionError(f"Original landmark native table differs: {native['landmarks']}")
            if "target_x" in step and native["camera"]["target_tile_xy"] != [step["target_x"], config["target"][1]]:
                raise VisionError("Original landmark camera target has not settled")
            with context.Image.open(filename) as screenshot:
                image = screenshot.convert("RGB")
            if image.size != rendered.VIEWPORT:
                raise ProtocolError("Original landmark capture requires the declared viewport")
            if panel in ("map", "parent", "cascade"):
                paint = map_paint(image, context, menu_vision, panel, expected[0] if expected else None)
            elif panel in ("name", "draft"):
                paint = name_dialog(image, context.vision, config["label"] if panel == "draft" else None)
            elif panel in ("erase-no", "erase-yes"):
                paint = erase_dialog(image, context.vision, config["label"], panel == "erase-yes")
            elif panel == "load-summary":
                paint = load_summary(image, context.vision)
            else:
                paint = chooser.locate(image, reference_frame, panel, context.vision)
            point = {"id": step["id"], "panel": panel, "native": native, "paint": paint}
            if point == previous:
                return point, image
            previous = point
        except VisionError as error:
            previous, failure = None, error
        time.sleep(.25)
    raise ProtocolError(f"Original landmark did not settle at {step['id']}: {failure}")


def capture(args, case, directory):
    with ExitStack() as release:
        setup = original.base.FactionVision()
        release.callback(setup.vision.close)
        context = original.transport.base.ContextVision()
        release.callback(context.vision.close)
        menu_vision = dialogs.menu.glyphs.IngameMenuVision()
        release.callback(menu_vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        release.callback(driver.close)
        maps = driver.work / "game/maps"
        for old in maps.iterdir():
            if old.is_file() and old.suffix.lower() == ".mp":
                old.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        config = case["input"]
        world = original.setup(driver, setup, context, directory, config["seed"])
        ids = original.Identity(world)
        relations = diplomacy.native_diplomacy(driver)["relationships"]
        initial_tiles = census.tiles_at_checkpoint(driver, world["map"])
        tile, = [row for row in initial_tiles["tiles"] if row[1:3] == config["target"]]
        target_tile = dict(zip(initial_tiles["tile_columns"], tile, strict=True))
        if (target_tile["territory_owner_slot"] != 1 or target_tile["items"] & 3
                or not target_tile["visibility_mask"] & 2):
            raise ProtocolError("Original landmark fixture target is not a visible empty Gaian tile")
        file = driver.work / "game" / "saves" / config["filename"]
        if file.exists():
            raise ProtocolError("Original landmark fixture already contains its private save")
        saved_hash = None
        trace = []
        saved_background = None
        for step in config["steps"]:
            action = step.get("action", {})
            for xy in action.get("clicks", []):
                driver.click(*xy)
                time.sleep(.32)
            if "key" in action:
                original.base.raw_key(driver, action["key"])
            if "type" in action:
                subprocess.run(["xdotool", "type", "--clearmodifiers", "--delay", "90", action["type"]],
                               env=driver.env, check=True, timeout=15)
            point, image = observe(driver, context, menu_vision, directory / f"{step['id']}.png", step, world, ids,
                                   config, saved_background)
            if step["id"] in ("named-map", "erased-map"):
                saved_background = image
            if step["id"] == "saved":
                if not file.is_file() or file.stat().st_size == 0:
                    raise ProtocolError("Original landmark save was not written")
                saved_hash = hashlib.sha256(file.read_bytes()).digest()
            if saved_hash is not None and hashlib.sha256(file.read_bytes()).digest() != saved_hash:
                raise ProtocolError("Original landmark used a different file after saving")
            if diplomacy.native_diplomacy(driver)["relationships"] != relations:
                raise ProtocolError("Original landmark action changed a guarded relationship or treasury field")
            now = census.tiles_at_checkpoint(driver, world["map"])
            changes = [{"before": old, "after": new} for old, new in zip(initial_tiles["tiles"], now["tiles"], strict=True)
                       if old != new]
            if any(row["after"][1:3] != config["target"] for row in changes):
                raise ProtocolError("Original landmark action modified an unrelated physical tile")
            point.update(save_present=file.is_file(), tile_changes=changes)
            trace.append(point)
            (directory/"progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        metadata = dict(driver.metadata, contract=case["algorithm"], map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=context.vision.version, ocr_model_sha256=context.vision.model_sha256)
        return {"world": world, "relationships": relations, "trace": trace, "target_tile": target_tile,
                "native_tiles_checked": initial_tiles["native_tile_count"], "tile_columns": initial_tiles["tile_columns"],
                "space": dialogs.spatial.VIEWPORT_SPACE, "size": list(rendered.VIEWPORT)}, metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original named landmark case")
    case, = request["cases"]
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="landmark-", dir=args.artifacts))
    print(f"Private original landmark capture: {directory}", file=sys.stderr, flush=True)
    output, metadata = capture(args, case, directory)
    if fingerprint() != initial:
        raise ProtocolError("Original landmark recorder changed during capture")
    write_response(dict(metadata, adapter_sha256=initial), [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    main()
