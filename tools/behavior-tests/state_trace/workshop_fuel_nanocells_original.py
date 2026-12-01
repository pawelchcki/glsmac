#!/usr/bin/env python3
"""Observe Fuel Nanocells and matched aircraft fuel in the original game."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import workshop_marine_detachment_original as shared
from state_trace import workshop_repair_bay_original as repair
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


ORIGINAL, MEASURED = shared.SHARED, shared.MEASURED
DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-fuel-nanocells.json"
DOCUMENT = DIRECTORY / "design-workshop-fuel-nanocells.md"
HOME, AWAY = (19, 67), (21, 67)
STOCK, AUTHORED, AIRCRAFT = 65, 66, 7
NAME = "Nanocell Gun Needlejet"
ABILITY = 1 << 27
RECIPE = (5, 0, 0, 1)
STARTING_ROSTER = [(64, "Neutronium Garrison", 0), (STOCK, "Gun Needlejet", 0)]
PICKER_OPTIONS = (
    "NO SPECIAL ABILITY", "AIR SUPERIORITY: ATTACKS AIR UNITS", "FUEL NANOCELLS: INCREASED AIR RANGE",
)


def fingerprint():
    digest = hashlib.sha256(repair.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, technologies):
    if technologies != ["DocAir", "MatComp"]:
        raise ProtocolError("Original Fuel Nanocells requires the declared Gaian technologies")
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = ORIGINAL.original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    gaian, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    original = gaian.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if original.count(marker) != 1:
        raise ProtocolError("Original Fuel Nanocells Gaian technology source differs")
    patched = original.replace(marker, b"TECH, Ecology, TECH, DocAir, TECH, MatComp, SOCIAL,")
    gaian.write_bytes(patched)
    return {"map_sha256": hashlib.sha256(terrain).hexdigest(),
            "gaian_original_sha256": hashlib.sha256(original).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(patched).hexdigest()}


def nanocell_layout(driver, frame, image, vision):
    research, stock = ORIGINAL.research, ORIGINAL.stock
    ocr, blue = vision.vision, stock.WORKSHOP_TEXT
    window, controls = research.geometry.measure_open(driver, frame, vision)
    items = [element("workshop", "window", "Design Workshop", window["client_bounds"], "native-rect")]
    for identity, control in controls.items():
        left, top, right, bottom = control["painted_bounds"]
        if identity in research.geometry.geometry.BUTTONS:
            label = research.glyph(image, ocr, identity + "-label", (left + 3, top + 2, right - 3, bottom - 2),
                                   research.BLACK, identity)
            items.append(label)
            role, caption = "button", label["label"]
        else:
            role, caption = "option", identity.replace("-", " ").upper()
        items.append(element(identity, role, caption, control["painted_bounds"], "native-rect-and-paint", "workshop"))
    names = [research.glyph(image, ocr, f"draft-name-{i}", scope, blue, "workshop")
             for i, scope in enumerate(((375, 202, 651, 224), (375, 224, 651, 241)))]
    name = " ".join(row["label"] for row in names)
    if name != NAME.upper():
        raise VisionError("Original Workshop does not show the two-line Nanocell design name")
    cost = stock.read_quote(image.crop((0, 16, image.width, image.height)), ocr)
    for identity, scope, label in (
        ("draft-cost", (455, 241, 569, 260), f"COST: {cost}"),
        ("draft-stats", (417, 419, 609, 445), "1-1-12 NANOCELL"),
    ):
        items.append(shared.label(image, vision, identity, scope, blue, "workshop", label))
    footer = research.workshop_footer(image, ocr)
    status = next(row["label"] for row in footer if row["id"] == "draft-status")
    return items + names + footer, {"status": status, "preview_name": name, "cost_minerals": cost}


def author(driver, vision, directory, controls):
    stages = (
        ("open-workshop", 66, 32, None, 24), ("select-stock", STOCK, 0, None, 16),
        ("open-picker", STOCK, 0, 0, None), ("focus-superiority", STOCK, 0, 1, None),
        ("focus-nanocells", STOCK, 0, 2, None), ("choose-nanocells", AUTHORED, ABILITY, None, 24),
        ("apply-nanocells", AUTHORED, ABILITY, None, 24),
    )
    trace = []
    for (phase, slot, flags, focus, cost), control in zip(stages, controls, strict=True):
        shared.send(driver, control)
        frame = directory / f"{phase}.png"
        diagnostic = None

        def read(source):
            nonlocal diagnostic
            try:
                image = source.convert("RGB")
                designs, draft = ORIGINAL.trance.design_state(driver, True)
                roster = STARTING_ROSTER + [(AUTHORED, NAME, ABILITY)] if phase == "apply-nanocells" else STARTING_ROSTER
                if ((draft["slot"], draft["ability_flags"]) != (slot, flags)
                        or tuple(draft[key] for key in ORIGINAL.trance.COMPONENTS) != RECIPE
                        or [(row["slot"], row["name"], row["ability_flags"]) for row in designs] != roster):
                    raise VisionError("Original Fuel Nanocells design draft or roster differs")
                render = None
                if focus is not None:
                    items = ORIGINAL.eligibility.ability_picker(image, vision.vision)
                    options = [row for row in items if row["role"] == "option"]
                    if (tuple(row["label"] for row in options) != PICKER_OPTIONS
                            or [row["row"] for row in options if row["selected"]] != [focus]):
                        raise VisionError("Original Fuel Nanocells ability picker or focus differs")
                else:
                    painter = nanocell_layout if flags == ABILITY else MEASURED.workshop_layout
                    items, render = painter(driver, frame, image, vision)
                    if render["cost_minerals"] != cost:
                        raise VisionError("Original Fuel Nanocells Workshop cost differs")
                return {"phase": phase, "draft": draft, "designs": designs, "render": render,
                        "locations": ORIGINAL.trance.layout(image, items)}
            except (ProtocolError, VisionError) as error:
                diagnostic = error
                raise

        try:
            trace.append(vision.wait(driver, read, frame, 25))
        except (ProtocolError, VisionError) as error:
            raise VisionError(f"Original Fuel Nanocells Workshop {phase} did not settle: {diagnostic or error}") from error
    return trace, trace[-1]["designs"]


def native(driver):
    row = ORIGINAL.clean.native(driver)
    camera, selection, city = ORIGINAL.amphib.radar.camera_and_selection(driver, row["world"])
    raw = ORIGINAL.tiles.tiles_at_checkpoint(driver, row["world"]["map"])
    tiles = [dict(zip(raw["tile_columns"], values, strict=True))
             for values in raw["tiles"] if tuple(values[1:3]) in (HOME, AWAY)]
    return dict(row, camera=camera, selection=selection, city_name=city, tiles=tiles)


def observe(driver, vision, directory, phase, guard, painter):
    frame = directory / f"{phase}.png"
    deadline = time.monotonic() + 30
    previous, diagnostic = None, None
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            current = native(driver)
            if not guard(current):
                raise VisionError("Original Fuel Nanocells map or actors are still changing")
            with vision.Image.open(frame) as source:
                painted = painter(source.convert("RGB"), current)
            row = {"phase": phase, **current, **painted}
            if previous == row:
                return row
            previous = row
        except (ProtocolError, VisionError) as error:
            previous, diagnostic = None, error
        time.sleep(.25)
    raise VisionError(f"Original Fuel Nanocells {phase} did not settle: {diagnostic}")


def fuel_glyph(image, vision, offset, fuel, low):
    box = (42, 709 + offset, 113, 726 + offset)
    palette = {(0, 255, 0), (255, 255, 0)}
    colors = {color for _, color in image.crop(box).getcolors() or ()} & palette
    color = (255, 255, 0) if low else (0, 255, 0)
    if colors != {color}:
        raise VisionError("Original Needlejet fuel number has a different color")
    rect = bounds(image, box, {color})
    if offset:
        # The narrow diagonal is sometimes read as I alongside two adjacent digits.
        # Require its painted pixels before OCRing each side independently.
        _, top, _, _ = rect
        if any(image.getpixel((x, top + y)) != color for x, y in ((60, 0), (59, 3), (58, 8))):
            raise VisionError("Original Nanocell fuel lacks the measured slash glyph")
        left = text(image, (42, box[1], 57, box[3]), color, vision.vision, compact=True)
        right = text(image, (61, box[1], 113, box[3]), color, vision.vision, compact=True)
        value = f"{left}/{right}"
    else:
        value = text(image, box, color, vision.vision, compact=True)
    if value != fuel:
        raise VisionError(f"Original Needlejet display expected {fuel}, read {value}")
    return element("visible-fuel", "text", value, rect, "glyph-pixels", "map-unit-pane", rgb=list(color))


def map_layout(image, state, vision, location, prototype, fuel, moves, low):
    items = MEASURED.surface(image, state, vision)
    green = ORIGINAL.hud.GREEN_TEXT
    items.extend((
        shared.label(image, vision, "tile-coordinates", (180, 673, 241, 698), green, "map-tile-pane",
                     f"({location[0]},{location[1]})", compact=True),
        shared.label(image, vision, "tile-terrain", (138, 634, 243, 653), green, "map-tile-pane", "FLAT & ARID"),
    ))
    if prototype is None:
        return items
    authored = prototype == AUTHORED
    offset = 14 if authored else 0
    rows = (
        ("unit-name", (8, 634, 136, 653), "NANOCELL GUN" if authored else "GUN NEEDLEJET"),
        ("unit-stats", (8, 654 + offset, 134, 669 + offset), "(1-1-12, NANOCELL)" if authored else "(1-1-10)"),
        ("unit-morale", (8, 668 + offset, 121, 682 + offset), "GREEN"),
        ("home-base", (8, 683 + offset, 121, 697 + offset), "GAIA'S LANDING"),
        ("unit-moves", (8, 696 + offset, 121, 710 + offset), f"MOVES: {moves}"),
        ("fuel-caption", (8, 709 + offset, 41, 726 + offset), "FUEL:"),
        ("order", (8, 725 + offset, 125, 738 + offset), "NO ORDERS"),
    )
    for key, scope, label in rows:
        items.append(shared.label(image, vision, key, scope, green, "map-unit-pane", label))
    if authored:
        items.append(shared.label(image, vision, "unit-name-continuation", (8, 654, 136, 669),
                                  green, "map-unit-pane", "NEEDLEJET"))
    items.append(fuel_glyph(image, vision, offset, fuel, low))
    edge = ORIGINAL.amphib.cargo.STACK_EDGE
    x = 209 if location == HOME else 143
    if not all(image.getpixel((column, 707)) == edge for column in range(x, x + 65)):
        raise VisionError("Original Needlejet stack does not show the selected aircraft card")
    name = NAME if authored else "Gun Needlejet"
    items.append(element("selected-aircraft-card", "option", name, bounds(image, (x, 706, x + 65, 756), {edge}),
                         "painted-outline", selected=True))
    return items


def capture(args, case, directory):
    config, fixture = case["input"], case["input"]["fixture"]
    prototype = config["aircraft_prototype"]
    if prototype not in (STOCK, AUTHORED) or tuple(tuple(xy) for xy in fixture["route"]) != (HOME, AWAY):
        raise ProtocolError("Original Fuel Nanocells trace requires a declared aircraft and route")
    authored = prototype == AUTHORED
    capacity = 24 if authored else 20
    max_moves = 12 if authored else 10
    with ExitStack() as close:
        observer = ORIGINAL.original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = ORIGINAL.pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = shared.combat.CaptureDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture["gaian_added_technologies"])
        ORIGINAL.original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = native(driver)
        workshop, designs = author(driver, vision, directory, config["workshop_controls"])
        shared.send(driver, (295, 524))
        ORIGINAL.original.stable(driver, vision, directory / "workshop-done.png", 20, 1)
        if (ORIGINAL.clean.full_world(driver) != opening["world"]
                or ORIGINAL.trance.design_state(driver, False)[0] != designs):
            raise ProtocolError("Original Workshop Done lost a design or altered the sampled world")
        ORIGINAL.original.timing.hold_units(driver)
        held = deepcopy(opening["world"])
        held["units"][0]["order_code"] = 2
        ORIGINAL.original.stable(driver, vision, directory / "opening-scout-held.png", 20, 1)
        if ORIGINAL.clean.full_world(driver) != held:
            raise ProtocolError("Original Fuel Nanocells could not hold the opening Scout")
        shared.send(driver, "ctrl+k")
        warnings = [vision.wait(driver, lambda im: ORIGINAL.editor_warning(im, vision, 0),
                                directory / "editor-warning.png", 20)]
        shared.send(driver, (229, 373))
        warnings.append(vision.wait(driver, lambda im: ORIGINAL.editor_warning(im, vision, 1),
                                    directory / "editor-warning-focused.png", 20))
        shared.send(driver, (510, 402))
        ORIGINAL.original.stable(driver, vision, directory / "editor-on.png", 20, 1)
        if ORIGINAL.clean.native(driver)["editor"] != {"active": True, "used": True}:
            raise ProtocolError("Original Fuel Nanocells Scenario Editor did not activate")
        name = NAME if authored else "Gun Needlejet"
        placement, placed_world = repair.place_unit(driver, vision, directory, "aircraft", held, prototype,
                                                      name.upper(), AIRCRAFT)
        expected = deepcopy(placed_world)
        shared.send(driver, (24, 538))
        shared.send(driver, "ctrl+k")
        ORIGINAL.original.stable(driver, vision, directory / "editor-off.png", 20, 1)
        shared.send(driver, (241, 724))
        trace = []
        baseline = opening

        def point(phase, location, amount, moves, low=False, focus=None, resolving_turn=False):
            def guard(state):
                if (state["editor"] != {"active": False, "used": True} or state["selection"] != [1, AIRCRAFT]
                        or state["modal"] != int(focus is not None)):
                    return False
                world = state["world"]
                if resolving_turn:
                    return (world["turn"] == 1 and [row for row in world["units"] if row["owner"] == 1]
                            == [expected["units"][0], expected["units"][AIRCRAFT]])
                return world == expected and all(state[field] == baseline[field] for field in ("energy", "native_minerals"))

            def painter(image, state):
                items = map_layout(image, state, vision, location, prototype, f"{amount}/{capacity}", moves, low)
                if focus is not None:
                    warning = MEASURED.end_warning(image, state, vision, focus)["locations"]["elements"]
                    surface_ids = {row["id"] for row in items}
                    items.extend(row for row in warning if row["id"] not in surface_ids)
                return {"locations": ORIGINAL.trance.layout(image, items)}

            trace.append(observe(driver, vision, directory, phase, guard, painter))

        point("at-home", HOME, capacity, max_moves)
        shared.send(driver, config["move_key"])
        expected["units"][AIRCRAFT].update(x=AWAY[0], y=AWAY[1], movement_spent=3)
        point("first-flight", AWAY, capacity - 1, max_moves - 1)
        shared.send(driver, (890, 584))
        point("first-end-default", AWAY, capacity - 1, max_moves - 1, focus=0)
        shared.send(driver, "Down")
        point("first-end-focused", AWAY, capacity - 1, max_moves - 1, focus=1)
        shared.send(driver, "Return")
        expected["units"][AIRCRAFT].update(movement_spent=0, work=1)
        point("first-end-settled", AWAY, max_moves, max_moves, low=True, resolving_turn=True)
        baseline = trace[-1]
        expected = baseline["world"]
        shared.send(driver, (890, 584))
        point("second-end-default", AWAY, max_moves, max_moves, low=True, focus=0)
        shared.send(driver, "Down")
        point("second-end-focused", AWAY, max_moves, max_moves, low=True, focus=1)
        shared.send(driver, "Return")

        def guard_absence(state):
            return (state["world"]["turn"] == 2 and state["modal"] == 0 and state["selection"] == [0, -1]
                    and state["editor"] == {"active": False, "used": True}
                    and not any(row["owner"] == 1 and row["prototype_id"] == prototype for row in state["world"]["units"]))

        def absent_layout(image, state):
            items = map_layout(image, state, vision, AWAY, None, None, None, False)
            year = next(row["label"] for row in items if row["id"] == "mission-year")
            if year != "MISSION YEAR 2102":
                raise VisionError("Original Fuel Nanocells second resolved phase has a different painted year")
            return {"locations": ORIGINAL.trance.layout(image, items)}

        trace.append(observe(driver, vision, directory, "second-end-settled", guard_absence, absent_layout))
        output = {"opening": opening, "designs": designs, "workshop": workshop,
                  "editor_warnings": warnings, "placement": placement, "trace": trace}
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], adapter_sha256=fingerprint(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        (directory / "completed-case.json").write_text(
            json.dumps({"case": case, "reference": metadata, "output": output}, indent=2) + "\n")
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original Fuel Nanocells reference request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Fuel Nanocells runtime metadata differs between cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Fuel Nanocells captured changing adapter sources")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Fuel Nanocells trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
