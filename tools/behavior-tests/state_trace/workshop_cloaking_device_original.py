#!/usr/bin/env python3
"""Trace the original Cloaking Device across matched ground movement inputs."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import workshop_aaa_tracking_original as shared
from state_trace import workshop_blink_displacer_original as blink
from state_trace import workshop_carrier_deck_original as measured
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-cloaking-device.json"
DOCUMENT = DIRECTORY / "design-workshop-cloaking-device.md"
HOME, HIVE_HOME = (19, 67), (1, 3)
APPROACH, DESTINATION, ENCOUNTER = (21, 67), (23, 67), (22, 68)
SCOUT, HIVE, DESIGN, CLOAK = 0, 1, 64, 4
NAME = "Cloaked Scout Infantry"
SURFACE_TILES = (HOME, HIVE_HOME, APPROACH, DESTINATION, ENCOUNTER)


def fingerprint():
    digest = hashlib.sha256(blink.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, technologies):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = shared.original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaia, = (path for path in game.iterdir() if path.is_file() and path.name.lower() == "gaians.txt")
    original = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if original.count(marker) != 1 or technologies != ["Surface"]:
        raise ProtocolError("Original Cloaking Device requires its declared Gaian technology source")
    changed = original.replace(marker, b"TECH, Ecology, TECH, Surface, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(original).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def stage(driver, world, prototype, authored):
    initial = ((SCOUT, 1, HOME, APPROACH), (HIVE, 2, HIVE_HOME, ENCOUNTER))
    sites = {APPROACH, DESTINATION, ENCOUNTER}
    if (world["turn"] != 1 or len(world["units"]) != 7 or len(world["bases"]) != 7
            or any((x["x"], x["y"]) in sites for x in world["units"] + world["bases"])
            or any((u["runtime_id"], u["owner"], u["prototype_id"], u["x"], u["y"], u["damage"],
                    u["order_code"], u["movement_spent"]) != (slot, owner, 2, *start, 0, 0, 0)
                   for slot, owner, start, _ in initial for u in (world["units"][slot],))
            or prototype not in (2, authored["slot"]) or authored["ability_flags"] != CLOAK):
        raise ProtocolError("Original Cloaking Device needs the declared unstacked starting Scouts and three empty tiles")

    expected = deepcopy(world)
    memory = shared.original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        table = memory.image_word(shared.tiles.MAP_TILE_POINTER)
        stride = shared.tiles.MAP_RECORD_BYTES

        def address(x, y):
            return table + stride * (y * (world["map"]["width"] // 2) + x // 2)

        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            os.kill(pid, signal.SIGSTOP)
            try:
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    status = next(row for row in (process / "status").read_text().splitlines() if row.startswith("State:"))
                    if status.split()[1] == "T":
                        break
                    time.sleep(.02)
                else:
                    raise ProtocolError("Original Cloaking Device fixture could not suspend the game")

                def put(offset, value):
                    if os.pwrite(writable.fileno(), value, offset) != len(value) or memory.read(offset, len(value)) != value:
                        raise ProtocolError("Original Cloaking Device fixture failed exact readback")

                if any(memory.read(address(*xy), 1)[0] >> 5 != 3
                       or memory.word(address(*xy) + 8) & 3 for xy in sites):
                    raise ProtocolError("Original Cloaking Device requires three original unoccupied arid tiles")
                for slot, owner, start, target in initial:
                    source, end = address(*start), address(*target)
                    source_items, target_items = memory.word(source + 8), memory.word(end + 8)
                    unit = memory.address(shared.units.UNIT_TABLE + slot * shared.units.UNIT_STRIDE)
                    if source_items & 3 != 3 or memory.read(unit + 48, 4) != b"\xff" * 4:
                        raise ProtocolError("Original Cloaking Device fixture source city or Scout stack differs")
                    put(source + 8, struct.pack("<I", source_items & ~shared.tiles.VEHICLE_PRESENT))
                    put(end + 8, struct.pack("<I", target_items | shared.tiles.VEHICLE_PRESENT))
                    put(end + 2, bytes([(memory.read(end + 2, 1)[0] & 0xF0) | owner]))
                    put(unit, struct.pack("<hh", *target))
                    expected["units"][slot].update(x=target[0], y=target[1])
                    if slot == SCOUT and prototype != 2:
                        put(unit + 10, struct.pack("<h", prototype))
                        expected["units"][slot].update(prototype_id=prototype, prototype_name=authored["name"])
                relations = shared.combat.relations(memory)
                for owner, peer in ((1, 2), (2, 1)):
                    relations[owner, peer] |= 24
                    put(shared.combat.relation_address(memory, owner, peer), struct.pack("<I", relations[owner, peer]))
                if shared.combat.relations(memory) != relations:
                    raise ProtocolError("Original Cloaking Device fixture changed another relationship")
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    actual = shared.clean.full_world(driver)
    if actual != expected:
        raise ProtocolError("Original Cloaking Device fixture changed another observed world field")
    return actual


def workshop_layout(driver, frame, image, vision, cloaked):
    research, stock = shared.research, shared.stock
    ocr, ink = vision.vision, stock.WORKSHOP_TEXT
    frames, controls = research.geometry.measure_open(driver, frame, vision)
    items = [element("workshop", "window", "Design Workshop", frames["client_bounds"], "native-rect")]
    for identity, row in controls.items():
        x, y, right, bottom = row["painted_bounds"]
        if identity in research.geometry.geometry.BUTTONS:
            label = research.glyph(image, ocr, identity + "-label", (x + 3, y + 2, right - 3, bottom - 2),
                                   research.BLACK, identity)
            items.append(label)
            role, caption = "button", label["label"]
        else:
            role, caption = "option", identity.replace("-", " ").upper()
        items.append(element(identity, role, caption, row["painted_bounds"], "native-rect-and-paint", "workshop"))
    names = [(411, 204, 612, 224)]
    offset = 16 if cloaked else 0
    if cloaked:
        names.append((413, 224, 611, 241))
    observed_names = [text(image, scope, ink, ocr) for scope in names]
    preview = " ".join(observed_names)
    if preview != (NAME.upper() if cloaked else "SCOUT INFANTRY"):
        raise VisionError(f"Original Cloaking Device Workshop preview differs: {preview}")
    cost = stock.read_quote(image.crop((0, offset, image.width, image.height)), ocr)
    for i, (label, scope) in enumerate(zip(observed_names, names, strict=True)):
        items.append(element(f"draft-name-{i}", "text", label, bounds(image, scope, {ink}), "glyph-pixels", "workshop"))
    quote = (455, 225 + offset, 569, 241 + offset)
    items.append(element("draft-cost", "text", f"COST: {cost}", bounds(image, quote, {ink}), "glyph-pixels", "workshop"))
    stat = (417, 419, 609, 445)
    items.append(element("draft-stats", "text", text(image, stat, ink, ocr), bounds(image, stat, {ink}),
                         "glyph-pixels", "workshop"))
    footer = research.workshop_footer(image, ocr)
    status = next(item["label"] for item in footer if item["id"] == "draft-status")
    return items + footer, {"status": status, "preview_name": preview, "cost_minerals": cost}


def author(driver, vision, directory, controls):
    trace = []
    phases = ("open-workshop", "open-ability-picker", "clear-ability", "reopen-ability-picker",
              "focus-cloaking-device", "choose-cloaking-device", "apply")
    for phase, control in zip(phases, controls, strict=True):
        if isinstance(control, str):
            shared.keys.raw_key(driver, control)
        else:
            driver.click(*control)
        shared.pointer.move(driver, [20, 20])
        frame = directory / f"{phase}.png"

        def read(source):
            image = source.convert("RGB")
            designs, draft = shared.trance.design_state(driver, True)
            cleared = phase in ("clear-ability", "reopen-ability-picker", "focus-cloaking-device")
            if ((draft["slot"], draft["ability_flags"]) != (DESIGN, 0 if cleared else CLOAK)
                    or tuple(draft[key] for key in shared.trance.COMPONENTS) != (0, 0, 0, 1)
                    or [(row["slot"], row["name"]) for row in designs] != ([(DESIGN, NAME)] if phase == "apply" else [])):
                raise VisionError("Original Cloaking Device draft or retained design has not settled")
            if phase in ("open-ability-picker", "reopen-ability-picker", "focus-cloaking-device"):
                items = shared.eligibility.ability_picker(image, vision.vision)
                options = [row for row in items if row["role"] == "option"]
                if ([row["label"] for row in options] !=
                        ["NO SPECIAL ABILITY", "CLOAKING DEVICE: INVISIBLE; IGNORES ZOCS"]
                        or [row["row"] for row in options if row["selected"]]
                        != [int(phase == "focus-cloaking-device")]):
                    raise VisionError("Original Cloaking Device Workshop picker options or focus differ")
                render = None
            else:
                items, render = workshop_layout(driver, frame, image, vision, not cleared)
            return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": shared.trance.layout(image, items)}

        trace.append(vision.wait(driver, read, frame, 25))
    committed, = trace[-1]["designs"]
    if committed["stored_cost"] != 1 or not committed["prototyped"] or committed["obsolete_for_player"]:
        raise ProtocolError("Original Cloaking Device committed row differs")
    return trace, committed


def native(driver):
    state = shared.clean.native(driver)
    world = state["world"]
    memory = shared.original.NativeMemory(driver)
    try:
        selection = [memory.image_word(offset, signed=True)
                     for offset in (shared.hud.production.MAP_MODE, shared.hud.production.MAP_SELECTION)]
        relations = shared.combat.relations(memory)
        visibility = [{"slot": unit["runtime_id"], "mask": memory.read(memory.address(
            shared.units.UNIT_TABLE + unit["runtime_id"] * shared.units.UNIT_STRIDE + 39), 1)[0]}
                      for unit in world["units"]]
    finally:
        memory.close()
    tiles = shared.tiles.tiles_at_checkpoint(driver, world["map"])
    anchors = [dict(zip(tiles["tile_columns"], values, strict=True))
               for values in tiles["tiles"] if tuple(values[1:3]) in SURFACE_TILES]
    return dict(state, selection=selection, relations=[relations[1, 2], relations[2, 1]],
                visibility_at_vehicles=visibility, tiles=anchors, battle_view=shared.battle.native_presentation(driver))


def observe(driver, vision, directory, phase, expected, painter):
    frame = directory / f"{phase}.png"
    previous, error = None, None
    deadline = time.monotonic() + 32
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            state = native(driver)
            if state["world"] != expected:
                raise VisionError("Original Cloaking Device expected all-player state has not settled")
            with vision.Image.open(frame) as source:
                seen = painter(source.convert("RGB"), state)
            result = {"phase": phase, **state, **seen}
            if result == previous:
                return result
            previous = result
        except (ProtocolError, VisionError) as failure:
            previous, error = None, failure
        time.sleep(.25)
    raise VisionError(f"Original Cloaking Device checkpoint {phase} did not settle: {error}")


def actor_paint(image, state, vision, cloaked, obscured=False):
    hud, ocr = shared.hud, vision.vision
    green = hud.GREEN_TEXT
    if obscured:
        items = [
            element("map-unit-pane", "panel", "Unit pane",
                    bounds(image, (2, 568, 137, 760), {hud.GREEN_OUTLINE}), "painted-frame"),
            element("map-tile-pane", "panel", "Tile pane",
                    bounds(image, (138, 568, 242, 701), {hud.GREEN_OUTLINE}), "painted-frame"),
        ]
    else:
        items = measured.surface(image, state, vision)
    fields = (
        ("unit-name", (8, 636, 133, 654), green, "CLOAKED SCOUT" if cloaked else "SCOUT PATROL"),
        ("unit-stats", (8, 667, 133, 683) if cloaked else (8, 653, 133, 669),
         green, "(1-1-1, CLOAKED)" if cloaked else "(1-1-1)"),
        ("unit-morale", (8, 683, 130, 697) if cloaked else (8, 667, 133, 683), green, "VERY GREEN (+)"),
        ("unit-movement", (8, 709, 132, 725) if cloaked else (8, 694, 132, 709),
         (255, 0, 0) if cloaked else green, "ALREADY MOVED" if cloaked else "MOVES: 1"),
        ("unit-order", (8, 723, 132, 740) if cloaked else (8, 709, 132, 725), green, "NO ORDERS"),
    )
    if cloaked:
        fields += (("unit-name-continuation", (8, 653, 133, 669), green, "INFANTRY"),)
    for identity, box, hue, expected in fields:
        label = text(image, box, hue, ocr)
        if label != expected:
            raise VisionError(f"Original Cloaking Device actor expected {expected}, read {label}")
        items.append(element(identity, "text", label, bounds(image, box, {hue}), "glyph-pixels", "map-unit-pane"))
    tile = (180, 673, 241, 698)
    location = text(image, tile, green, ocr, compact=True)
    scout = state["world"]["units"][SCOUT]
    if location != f"({scout['x']},{scout['y']})":
        raise VisionError(f"Original Cloaking Device painted tile {location} differs from the active Scout")
    items.append(element("tile-coordinates", "text", location, bounds(image, tile, {green}), "glyph-pixels",
                         "map-tile-pane"))
    terrain = (143, 632, 239, 651)
    items.append(shared.research.glyph(image, ocr, "tile-terrain", terrain, green, "map-tile-pane"))
    map_name, name_ink = (481, 326, 583, 344), (16, 228, 0)
    name = text(image, map_name, name_ink, ocr)
    if name != "GAIA'S LANDING":
        raise VisionError(f"Original Cloaking Device home map title differs: {name}")
    items.extend((
        element("home-city-label", "text", name, bounds(image, map_name, {name_ink}), "glyph-pixels"),
        element("rival-badge", "image", "Hive Scout badge",
                bounds(image, (639, 287, 666, 321), {(0, 0, 255)}), "painted-pixels"),
    ))
    if cloaked:
        items.append(element("scout-badge", "image", "Cloaked Scout badge",
                             bounds(image, (686, 263, 714, 299), {(0, 255, 0)}), "painted-pixels"))
    return items


def zone_help(image, state, vision):
    ocr = vision.vision
    if state["modal"] != 0 or state["selection"] != [1, SCOUT]:
        raise VisionError("Original Cloaking Device blocked Scout is no longer selected")
    items = actor_paint(image, state, vision, False, obscured=True)
    items.extend((
        element("zone-help", "help", "Zone of Control",
                bounds(image, (380, 530, 1018, 762), {(49, 78, 44), (73, 108, 61)}), "painted-frame"),
        element("zone-leader", "line", "Help callout to Hive Scout",
                bounds(image, (665, 330, 708, 531), {(116, 192, 160)}), "painted-pixels", "zone-help"),
    ))
    content = []
    for i, top in enumerate((553, 573, 593, 633, 653, 673, 693)):
        box, ink = (393, top, 999, top + 19), (92, 124, 188)
        label = text(image, box, ink, ocr).replace("’", "'").replace("”", '"')
        content.append(label)
        items.append(element(f"zone-line-{i}", "text", label, bounds(image, box, {ink}), "glyph-pixels", "zone-help"))
    if (not content[0].startswith("GROUND UNITS CANNOT MOVE BETWEEN SQUARES")
            or '"ZONE OF CONTROL"' not in content[1]
            or content[-1] != '* UNITS WITH THE "CLOAKING DEVICE" ABILITY MAY IGNORE ZONES OF CONTROL.'):
        raise VisionError("Original Cloaking Device Zone of Control explanation is incomplete")
    for element_ in shared.SPECIAL.buttons(image, ocr, (("zone-close", (393, 722, 1001, 749), (665, 727, 727, 743)),)):
        if element_["label"] != "CLOSE":
            raise VisionError("Original Zone of Control help Close button differs")
        items.append(dict(element_, parent="zone-help") if element_["role"] == "button" else element_)
    return {"locations": shared.trance.layout(image, items)}


def map_layout(image, state, vision, cloaked=None):
    expected = [0, -1] if cloaked else [1, SCOUT]
    if state["selection"] != expected or state["modal"] != 0 or state["battle_view"]["hud_mode"] != 0:
        raise VisionError("Original Cloaking Device map has not settled in the requested unit context")
    if cloaked is None:
        items = measured.surface(image, state, vision)
    else:
        items = actor_paint(image, state, vision, cloaked)
    return {"locations": shared.trance.layout(image, items)}


def capture(args, case, directory):
    config = case["input"]
    fixture = config["fixture"]
    variant = config["scout_prototype"] == DESIGN
    if (tuple(tuple(tile) for tile in fixture["tiles"]) != SURFACE_TILES
            or fixture["contacts_and_vendetta"] != 24):
        raise ProtocolError("Original Cloaking Device fixture input differs from its declared encounter")
    with ExitStack() as close:
        observer = shared.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = shared.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = shared.original.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture["gaian_added_technologies"])
        shared.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver)
        workshop, committed = author(driver, vision, directory, config["workshop_controls"])
        driver.click(295, 524)
        shared.pointer.move(driver, [20, 20])
        shared.original.stable(driver, vision, directory / "done.png", 20, 1)
        if shared.clean.full_world(driver) != opening["world"] or shared.trance.design_state(driver, False)[0] != [committed]:
            raise ProtocolError("Original Cloaking Device Workshop changed map state or lost the committed design")
        world = stage(driver, opening["world"], config["scout_prototype"], committed)
        shared.original.seed_control(driver, fixture["reference_rng_seed"])
        trace = []

        def point(phase, expected, painter):
            row = observe(driver, vision, directory, phase, expected, painter)
            if (row["energy"] != opening["energy"] or row["native_minerals"] != opening["native_minerals"]
                    or row["editor"] != opening["editor"] or row["world"]["turn"] != 1):
                raise ProtocolError(f"Original Cloaking Device changed another faction or city field at {phase}")
            trace.append(row)
            return row

        point("staged-position", world, lambda im, state: map_layout(im, state, vision))
        shared.keys.raw_key(driver, config["move_command"])
        shared.pointer.move(driver, [20, 20])
        settled = deepcopy(world)
        if variant:
            settled["units"][SCOUT].update(x=DESTINATION[0], y=DESTINATION[1], movement_spent=3)
            point("crossed-contact", settled, lambda im, state: blink.contact_layout(im, state, vision, 0))
            driver.click(300, 446)
            shared.pointer.move(driver, [20, 20])
            point("close-contact-focused", settled, lambda im, state: blink.contact_layout(im, state, vision, 1))
            driver.click(510, 498)
        else:
            help_ = point("blocked-zoc-help", settled, lambda im, state: zone_help(im, state, vision))
            close_button, = [item for item in help_["locations"]["elements"] if item["id"] == "zone-close"]
            x1, y1, x2, y2 = close_button["bounds"]
            driver.click((x1 + x2) // 2, (y1 + y2) // 2)
        shared.pointer.move(driver, [20, 20])
        point("settled-map", settled, lambda im, state: map_layout(im, state, vision, variant))
        output = {"opening": opening, "workshop": workshop, "committed": committed, "trace": trace}
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], adapter_sha256=fingerprint(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        receipt = {"case": case, "reference": metadata, "output": output}
        (directory / "completed-case.json").write_text(json.dumps(receipt, indent=2) + "\n")
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original Cloaking Device reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Cloaking Device runtime differs between fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Cloaking Device source changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Cloaking Device trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
