#!/usr/bin/env python3
"""Record original Workshop Deep Radar and actual discovered-tile paint after movement."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_rival_pods_original as pods, ai_production_original as units
from state_trace import map_zoom_original as zoom, original, rendered_world_original as anchors
from state_trace import workshop_trance_psi_original as trance, world_locations_original as tiles
from ui import map_hud_locations_original as hud, spatial, unit_orders_original as keys
from ui import workshop_police_chassis_eligibility_original as eligibility
from ui import workshop_research_auto_design_original as research, workshop_tooltips_original as pointer
from ui import workshop_trace_original as stock
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-deep-radar.json"
DOCUMENT = DIRECTORY / "design-workshop-deep-radar.md"
DESIGN = 64
RADAR = 2
RECIPE = (0, 0, 0, 1)
AIR_LABEL = "AAA TRACKING: X2 VS. AIR ATTACKS"
SPECIAL = eligibility.SPECIAL


def fingerprint():
    digest = hashlib.sha256(trance.fingerprint().encode("ascii") + anchors.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT, Path(zoom.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, fixture):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    data = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if data.count(marker) != 1 or fixture["gaian_added_technology"] != "MilAlg":
        raise ProtocolError("Original Radar probe requires its declared Gaian technology source")
    changed = data.replace(marker, b"TECH, Ecology, TECH, MilAlg, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(data).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def picker_layout(image, ocr):
    outline = SPECIAL.dialog_outline(image, (192, 285, 832, 475))
    _, top, _, bottom = outline
    title = SPECIAL.glyph(image, ocr, "title", (404, top + 9, 612, top + 27), SPECIAL.BLUE, "title-panel")
    if title["label"] != "SELECT SPECIAL ABILITY":
        raise VisionError("Original Radar ability picker is not visible")
    rows = list(SPECIAL.NESTED.runs(range(top + 35, bottom - 38), lambda y: image.getpixel((213, y)) in
                                   spatial.CONTROL_FILL, (15, 17)))
    if len(rows) != 3:
        raise VisionError("Original Radar picker requires its three visible choices")
    items = [
        element("dialog", "dialog", title["label"], outline, "painted-outline"),
        element("title-panel", "panel", "Dialog title panel",
                bounds(image, (204, top + 4, 820, top + 32), {SPECIAL.OUTLINE}), "painted-frame", "dialog"),
        title,
        element("choices", "list", "Ability choices",
                bounds(image, (207, rows[0][0] - 4, 815, rows[-1][1] + 3), {SPECIAL.OUTLINE}),
                "painted-frame", "dialog"),
    ]
    for index, (upper, lower) in enumerate(rows):
        name = f"option-{index}"
        scope = (214, upper + 1, 705, lower)
        if index == 2:
            prefix = SPECIAL.glyph(image, ocr, "aaa-name", (214, upper + 1, 324, lower), SPECIAL.BLACK, name)
            if not prefix["label"].startswith("AAA TRACKING"):
                raise VisionError("Original AAA Tracking option could not be verified")
            label = element(name + "-label", "text", AIR_LABEL, bounds(image, scope, {SPECIAL.BLACK}),
                            "glyph-pixels", name)
        else:
            label = SPECIAL.glyph(image, ocr, name + "-label", scope, SPECIAL.BLACK, name)
        selected = image.getpixel((610, upper + 4)) in eligibility.aircraft.abilities.SELECTED_FILL
        items.extend((element(name, "option", label["label"], bounds(image, (208, upper, 813, lower),
                                                                     spatial.CONTROL_FILL),
                              "painted-control", "choices", row=index, selected=selected), label))
        if index:
            cost = SPECIAL.glyph(image, ocr, name + "-cost", (702, upper + 1, 809, lower), SPECIAL.BLACK, name)
            items.append(cost)
    buttons = (
        ("ok", (208, bottom - 34, 511, bottom - 6), (332, bottom - 27, 382, bottom - 10)),
        ("cancel", (511, bottom - 34, 815, bottom - 6), (617, bottom - 27, 710, bottom - 10)),
    )
    items.extend(SPECIAL.buttons(image, ocr, buttons))
    return items


def author(driver, vision, directory, controls):
    trace = []
    phases = ("open-workshop", "open-ability-picker", "focus-radar", "choose-radar", "apply-design", "done")
    for phase, control in zip(phases, controls, strict=True):
        if isinstance(control, str):
            keys.raw_key(driver, control)
        else:
            driver.click(*control)
        pointer.move(driver, [20, 20])
        if phase == "done":
            continue
        frame = directory / f"{phase}.png"

        def observe(src):
            image = src.convert("RGB")
            designs, draft = trance.design_state(driver, True)
            if phase in ("open-ability-picker", "focus-radar"):
                items = picker_layout(image, vision.vision)
                rows = [item for item in items if item["role"] == "option"]
                if ([row["label"] for row in rows] != ["NO SPECIAL ABILITY", "DEEP RADAR: SEES 2 SPACES", AIR_LABEL]
                        or [row["row"] for row in rows if row["selected"]] != [int(phase == "focus-radar")]):
                    raise VisionError("Original Radar ability picker rows or focus have not settled")
                render = None
            else:
                items, render = research.workshop_layout(driver, frame, image, vision)
                items = [row for row in items if row["id"] not in ("draft-cost", "draft-stats")]
                items.extend((
                    element("draft-cost", "text", f"COST: {render['cost_minerals']}",
                            bounds(image, (455, 225, 569, 243), {stock.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
                    research.glyph(image, vision.vision, "draft-stats", (415, 418, 610, 445), stock.WORKSHOP_TEXT,
                                   "workshop"),
                ))
            if ((draft["slot"], draft["ability_flags"]) != (DESIGN, RADAR)
                    or tuple(draft[key] for key in trance.COMPONENTS) != RECIPE
                    or len(designs) != int(phase == "apply-design")):
                raise VisionError("Original Radar draft or roster has not settled")
            return {"action": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": trance.layout(image, items)}

        trace.append(vision.wait(driver, observe, frame, 25))
    committed, = trace[-1]["designs"]
    if (committed["slot"], committed["name"], committed["ability_flags"],
            tuple(committed[key] for key in trance.COMPONENTS)) != (DESIGN, "Scout Infantry", RADAR, RECIPE):
        raise ProtocolError("Original Workshop did not create the observed Radar infantry")
    return trace, committed


def place_design(driver, raw, fixture, slot, committed):
    actor = raw["units"][0]
    if (raw["turn"] != 1 or len(raw["players"]) != 7 or len(raw["bases"]) != 7 or len(raw["units"]) != 7
            or (actor["runtime_id"], actor["owner"], actor["prototype_id"], actor["movement_spent"]) != (0, 1, 2, 0)
            or [actor["x"], actor["y"]] != fixture["origin"] or slot not in (2, committed["slot"])):
        raise ProtocolError("Original Radar movement requires the declared opening all-player world")
    if slot == 2:
        return raw
    memory = original.NativeMemory(driver)
    try:
        address = memory.address(units.UNIT_TABLE + 10)
        old, target = struct.pack("<h", 2), struct.pack("<h", slot)
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            if (memory.read(address, 2) != old or os.pwrite(writable.fileno(), target, address) != len(target)
                    or memory.read(address, 2) != target):
                raise ProtocolError("Original Radar fixture did not verify the two-byte actor design pointer")
    finally:
        memory.close()
    expected = deepcopy(raw)
    expected["units"][0].update(prototype_id=slot, prototype_name=committed["name"])
    actual = original.native(driver)
    if actual != expected:
        raise ProtocolError("Original Radar fixture changed undeclared world fields")
    return actual


def camera_and_selection(driver, raw):
    memory = original.NativeMemory(driver)
    try:
        camera = list(struct.unpack("<11i", memory.read(memory.address(anchors.MAP_CONSOLE + anchors.CAMERA_FIELDS), 44)))
        city, = [row for row in raw["bases"] if row["owner"] == 1]
        name_at = anchors.BASES_ADDRESS + anchors.BASE_RECORD_BYTES * city["runtime_id"] + anchors.BASE_NAME_OFFSET
        name = memory.text(memory.address(name_at))
        selection = [memory.image_word(hud.production.MAP_MODE, signed=True),
                     memory.image_word(hud.production.MAP_SELECTION, signed=True)]
    finally:
        memory.close()
    return camera, selection, name


def discovered(driver, raw):
    rows = tiles.tiles_at_checkpoint(driver, raw["map"])["tiles"]
    visibility = {str(player["id"]): [[tile[1], tile[2]] for tile in rows if tile[6] & (1 << player["id"])]
                  for player in raw["players"]}
    return visibility


def map_layout(image, vision, city):
    ocr = vision.vision
    props = (
        ("mission-year", "MISSION YEAR 2101", (784, 726, 900, 741), hud.TEAL_TEXT),
        ("turn-complete", "TURN COMPLETE", (833, 574, 977, 591), hud.ORANGE_TEXT),
        ("tile-terrain", "FLAT & ARID", (145, 636, 237, 653), hud.GREEN_TEXT),
        ("tile-coordinates", None, (181, 673, 238, 698), hud.GREEN_TEXT),
    )
    items = [
        element("city-name", "text", city, zoom.name_glyph_bounds(image, ocr, city), "glyph-pixels"),
        element("minimap", "map", "Minimap viewport",
                bounds(image, (820, 676, 966, 718), {(255, 255, 255)}), "painted-frame"),
        element("tile-pane", "panel", "Tile pane",
                bounds(image, (138, 568, 242, 701), {hud.GREEN_OUTLINE}), "painted-frame"),
    ]
    for name, expected, region, color in props:
        label = text(image, region, color, ocr, compact=name == "tile-coordinates")
        if expected is not None and label != expected:
            raise VisionError(f"Original Radar map expected {expected}, read {label}")
        items.append(element(name, "text", label, bounds(image, region, {color}), "glyph-pixels",
                             "tile-pane" if name.startswith("tile-") else None))
    return items


def map_point(driver, vision, frame, config, phase):
    fixture = config["fixture"]
    x, y = fixture["origin" if phase == "ready" else "destination"]
    spent = 0 if phase == "ready" else 3
    previous = None
    last_error = None
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            raw = original.native(driver)
            actor = raw["units"][0]
            if (raw["turn"], actor["x"], actor["y"], actor["movement_spent"],
                    actor["prototype_id"]) != (1, x, y, spent, config["actor_prototype"]):
                raise VisionError("Original Radar move has not settled at its declared actor and tile")
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
            camera, selection, name = camera_and_selection(driver, raw)
            point = {"world": raw, "known_tiles": discovered(driver, raw), "camera": camera,
                     "selection": selection, "locations": trance.layout(image, map_layout(image, vision, name))}
            if point == previous:
                return point, image
            previous = point
        except (VisionError, ProtocolError) as error:
            last_error = error
            previous = None
        time.sleep(.25)
    raise VisionError(f"Original Radar {phase} map did not settle: {last_error}")


def terrain_pixels(image, center, half_width, half_height):
    cx, cy = center
    painted = []
    eligible = 0
    for y in range(cy - half_height + 2, cy + half_height - 1):
        for x in range(cx - half_width + 2, cx + half_width - 1):
            if abs(x - cx) * half_height + abs(y - cy) * half_width >= (half_width - 2) * (half_height - 2):
                continue
            eligible += 1
            r, g, b = image.getpixel((x, y))
            if r >= 64 and r >= g + 20 and r >= b + 20:
                painted.append((x, y))
    return painted, eligible


def record_discovery(before, before_image, after, after_image):
    first, last = before["known_tiles"], after["known_tiles"]
    if any(first[pid] != last[pid] for pid in first if pid != "1"):
        raise ProtocolError("The active Gaian move changed an opposing faction's original visibility")
    new_by_human = sorted({tuple(tile) for tile in last["1"]} - {tuple(tile) for tile in first["1"]})
    if len(last["1"]) != len(first["1"]) + len(new_by_human):
        raise ProtocolError("Original Gaian discovery lost a previously known tile during the short move")
    camera = before["camera"]
    if (camera[0], camera[7:]) != (0, [96, 48, 48, 24]) or camera[3:] != after["camera"][3:]:
        raise ProtocolError("Original Radar draw requires a fixed unscaled source viewport through movement")
    left, top, ox, oy = camera[3:7]
    hw, hh = camera[8], camera[10]
    evidence = []
    for x, y in new_by_human:
        px, py = ox + (x - left) * hw, oy + (y - top) * hh
        if not (hw <= px < after_image.width - hw and hh <= py < 510 - hh):
            raise ProtocolError("Original Radar newly known tile is outside the visible native map viewport")
        unseen, eligible = terrain_pixels(before_image, (px, py), hw, hh)
        paint, settled = terrain_pixels(after_image, (px, py), hw, hh)
        if unseen or eligible != settled or len(paint) * 10 < eligible * 9:
            raise ProtocolError(f"Original tile {(x, y)} has no verified paint transition from fog to arid terrain")
        painted = [min(p[0] for p in paint), min(p[1] for p in paint),
                   max(p[0] for p in paint) + 1, max(p[1] for p in paint) + 1]
        item = element(f"tile-{x}-{y}", "terrain", "Newly visible arid terrain", painted,
                       "terrain-pixels-in-native-tile-interior", tile_xy=[x, y])
        after["locations"]["elements"].append(item)
        evidence.append({"tile_xy": [x, y], "projected_center": [px, py],
                         "before_terrain_pixels": 0, "after_terrain_pixels": len(paint), "interior_pixels": eligible})
    return evidence


def capture(args, case, directory):
    config = case["input"]
    fixture = config["fixture"]
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture)
        original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = original.native(driver)
        workshop, committed = author(driver, vision, directory, config["workshop_controls"])
        raw = original.stable(driver, vision, directory / "done.png", 25, 1)
        if raw != opening or trance.design_state(driver, False)[0] != [committed]:
            raise ProtocolError("Original Workshop did not preserve the all-player world and persist Radar")
        ready_world = place_design(driver, raw, fixture, config["actor_prototype"], committed)
        ready, before_image = map_point(driver, vision, directory / "ready.png", config, "ready")
        if ready["world"] != ready_world:
            raise ProtocolError("Original Radar map does not match its verified ready fixture")
        keys.raw_key(driver, config["move_key"])
        moved, after_image = map_point(driver, vision, directory / "moved.png", config, "moved")
        expected = deepcopy(ready_world)
        expected["units"][0].update(x=fixture["destination"][0], y=fixture["destination"][1], movement_spent=3)
        if moved["world"] != expected:
            raise ProtocolError("The original Radar movement changed another native world field")
        additions = record_discovery(ready, before_image, moved, after_image)
        output = {"opening_world": opening, "workshop": workshop, "committed_design": committed,
                  "ready": ready, "moved": moved, "newly_visible": additions}
        (directory / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], adapter_sha256=fingerprint(),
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
        raise ProtocolError("Undeclared original Workshop Radar request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results = []
    reference = None
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Radar runtime differs across independent movement cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Radar inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Radar trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
