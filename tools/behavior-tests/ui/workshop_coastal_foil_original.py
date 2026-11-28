#!/usr/bin/env python3
"""Record an original coastal Chassis picker and armored Transport design."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from state_trace import world_locations_original as world_locations
from ui import spatial
from ui import workshop_coastal_foil_contract as contract
from ui import workshop_geometry_original as geometry
from ui import workshop_special_locations_original as special
from ui.save_load_locations_original import bounds, element, union
from ui.vision import VisionError


STARTUP = special.STARTUP
STOCK = special.STOCK
COMPONENT = special.component
NESTED = special.NESTED
CASES = Path(__file__).resolve().parent / "cases/design-workshop-coastal-foil.json"
MAP_TERRAIN_START = 15 + 0xaa4
# The compact original font conflates these letters at this viewport.
WEAPON_OCR_ALIASES = {"HANG WEAPONS": "HAND WEAPONS", "COLONY MOCULE": "COLONY MODULE"}


def fingerprint():
    digest = hashlib.sha256(geometry.fingerprint().encode("ascii") + special.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), CASES, Path(world_locations.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def prepare_source(driver):
    files = [path for path in (driver.work / "game").iterdir() if path.name.lower() == "gaians.txt"]
    if len(files) != 1:
        raise ProtocolError("Original coastal Workshop faction source is missing or ambiguous")
    path, = files
    prior = path.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if prior.count(marker) != 1:
        raise ProtocolError("Original coastal Workshop faction technology marker differs")
    added = b"".join(b"TECH, " + name.encode("ascii") + b", " for name in contract.FIXTURE["added_starting_technologies"])
    changed = prior.replace(marker, b"TECH, Ecology, " + added + b"SOCIAL,")
    path.write_bytes(changed)
    return {"original_sha256": hashlib.sha256(prior).hexdigest(),
            "overridden_sha256": hashlib.sha256(changed).hexdigest()}


def shallows():
    left, top, right, bottom = contract.FIXTURE["shallow_patch"]["bounds"]
    return {(x, y) for y in range(top, bottom) for x in range(left, right) if (x + y) % 2 == 0}


def coastal_map():
    terrain = bytearray(STARTUP.base.arid_map())
    half_width = contract.FIXTURE["width"] // 2
    contour = contract.FIXTURE["shallow_patch"]["contour"]
    for x, y in shallows():
        address = MAP_TERRAIN_START + world_locations.MAP_RECORD_BYTES * (y * half_width + x // 2)
        terrain[address:address + 2] = bytes((64, contour))
    return bytes(terrain)


def coast_state(driver, world):
    result = world_locations.tiles_at_checkpoint(driver, world["map"])
    by_xy = {(row[1], row[2]): row for row in result["tiles"]}
    water = {xy for xy, row in by_xy.items() if row[4] < 60}
    if water != shallows() or any(by_xy[xy][4] != contract.FIXTURE["shallow_patch"]["contour"] for xy in water):
        raise ProtocolError("Original coastal Workshop loaded different native shallows")
    city, = [row for row in world["bases"] if row["owner"] == 1]
    x, y = city["x"], city["y"]
    neighbours = {(x + dx, y + dy) for dx, dy in (
        (-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1),
    )}

    def tile(xy):
        row = by_xy[xy]
        return {"xy": list(xy), "contour": row[4], "region": row[5]}

    return {"base_id": city["runtime_id"], "land_tile": tile((x, y)),
            "adjacent_shallows": [tile(xy) for xy in sorted(neighbours & water)],
            "shallow_tile_count": len(water)}


def stacked_label(image, ocr, search, color):
    left, top, right, bottom = search
    pixels = image.load()
    spans = NESTED.runs(range(top, bottom), lambda y: any(
        pixels[x, y] == color for x in range(left, right)
    ), (1, bottom - top))
    lines = [COMPONENT.read_ink(image, (left, first, right, last), color, ocr) for first, last in spans]
    if not lines:
        return None, None
    return " ".join(label for label, _ in lines), union([ink for _, ink in lines])


def card_locations(image, ocr, render, draft):
    cards = sorted((box for box in geometry.painted_cards(image.load()) if box[0] < 350), key=lambda row: row[1])
    if len(cards) != 3:
        raise VisionError("Original coastal Workshop component frames are incomplete")
    items = []
    for frame, name, heading in zip(cards, ("chassis", "equipment", "armor"), ("Chassis", "Equipment", "Shielding"), strict=True):
        left, top, right, _ = frame
        items.extend((
            element(name, "card", heading, list(frame), "painted-frame", "workshop"),
            special.glyph(image, ocr, f"{name}-heading", (left + 5, top + 3, right - 5, top + 19),
                          STOCK.WORKSHOP_TEXT, name),
        ))
    items.extend((
        special.glyph(image, ocr, "chassis-name", (248, 232, 347, 248), STOCK.PICKER_LABEL, "chassis"),
        special.glyph(image, ocr, "equipment-metric", (247, 343, 346, 356), STOCK.WORKSHOP_TEXT, "equipment"),
        special.glyph(image, ocr, "armor-metric", (248, 437, 347, 450), STOCK.WORKSHOP_TEXT, "armor"),
        special.glyph(image, ocr, "preview-name", (386, 202, 638, 225), STOCK.WORKSHOP_TEXT, "workshop"),
        element("material-quote", "text", f"COST: {render['cost_minerals']}",
                bounds(image, (470, 225, 551, 241), {STOCK.WORKSHOP_TEXT}), "glyph-pixels", "workshop"),
        special.glyph(image, ocr, "design-stats", (449, 420, 570, 443), STOCK.WORKSHOP_TEXT, "workshop"),
    ))
    if draft["weapon_id"] == 19:
        items.append(special.glyph(image, ocr, "cargo", (471, 447, 550, 466), STOCK.WORKSHOP_TEXT, "workshop"))
    return [element("workshop", "group", "Measured coastal Workshop draft",
                    union([row["bounds"] for row in items]), "visible-element-union"), *items]


def picker_locations(image, ocr, screen, draft, render):
    pixels = image.load()
    frame = COMPONENT.painted_frame(pixels)
    records = [element("picker-frame", "panel", f"{screen.title()} picker", frame, "visible-painted-frame")]
    if screen == "weapon":
        cells = NESTED.picker_cells(image, pixels, render)
        chosen = (3, 2)
    else:
        cells = [{"row": row, "column": col, "bounds": box, "highlighted": pixels[box[0] + 1, box[1]] == spatial.FRAME_GREEN}
                 for row, col, box in COMPONENT.cell_frames(pixels, frame)]
        chosen = (0, draft["chassis_id"] if screen == "chassis" else draft["armor_id"])
    for cell in cells:
        row, col = (cell[key] for key in ("row", "column"))
        identity = f"cell-{row}-{col}"
        left, top, right, bottom = cell["bounds"]
        region = (left + 3, top + 2, right - 3, top + 24)
        label, ink = stacked_label(image, ocr, region, STOCK.PICKER_LABEL)
        if screen == "weapon":
            label = WEAPON_OCR_ALIASES.get(label, label)
        records.append(element(identity, "option", label, cell["bounds"],
                               "visible-painted-frame", "picker-frame", row=row, column=col,
                               selected=(row, col) == chosen, highlighted=cell["highlighted"]))
        if ink is not None:
            records.append(element(f"{identity}-name", "text", label, ink, "glyph-pixels", identity))
            if screen != "weapon":
                records.extend((
                    special.glyph(image, ocr, f"{identity}-category", (left + 2, bottom - 18, right - 20, bottom - 2),
                                  STOCK.WORKSHOP_TEXT, identity),
                    special.glyph(image, ocr, f"{identity}-value", (right - 13, bottom - 18, right - 2, bottom - 2),
                                  STOCK.WORKSHOP_TEXT, identity),
                ))
    return records


def locate(image, vision, screen, state):
    if image.size != tuple(contract.SIZE):
        raise VisionError("Original coastal Workshop requires the unscaled viewport")
    ocr = vision.vision
    render = STOCK.read_render(image, state["modal_state"], ocr)
    if bool(render) != bool(state["modal_state"]):
        raise VisionError("Original coastal Workshop paint differs from its modal")
    if screen in contract.GRIDS:
        records = picker_locations(image, ocr, screen, state["draft"], render)
    elif screen == "workshop":
        records = card_locations(image, ocr, render, state["draft"])
    else:
        records = []
    return render, {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, path, vision, step, baseline, committed):
    action, _, screen, _ = step
    expected_modal = contract.MODALS[screen]
    deadline = time.monotonic() + 35
    previous = None
    last_error = None
    while time.monotonic() < deadline:
        driver.snapshot(path)
        state = STOCK.live_state(driver)
        if state["modal_state"] != expected_modal or state["workshop_open"] != bool(expected_modal):
            previous = None
            time.sleep(.25)
            continue
        design = next((row for row in state["prototypes"] if row["slot"] == contract.SHIP["slot"]), None)
        other = [row for row in state["prototypes"] if row["slot"] != contract.SHIP["slot"]]
        if baseline and (state["world"] != baseline["world"] or other != baseline["prototypes"]):
            raise ProtocolError("Original coastal Workshop changed the observed world or existing designs")
        try:
            with vision.Image.open(path) as source:
                render, locations = locate(source.convert("RGB"), vision, screen, state)
            point = {"action": action, "screen": screen, "modal_state": state["modal_state"], "draft": state["draft"],
                     "design": design, "render": render, "locations": locations}
            contract.validate_point(point, step, committed)
        except (VisionError, ProtocolError, ValueError) as error:
            previous = None
            last_error = error
            time.sleep(.25)
            continue
        if previous == point:
            return state, point
        previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original coastal Workshop did not settle at {action}: {last_error}")


def capture(driver, observer, vision, directory):
    terrain = coastal_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    baseline = None
    committed = False
    trace = []
    for step in contract.STEPS:
        action, control, *_ = step
        COMPONENT.send_control(driver, control)
        committed = committed or action == "apply-design"
        state, point = observe(driver, directory / f"{action}.png", vision, step, baseline, committed)
        if baseline is None:
            baseline = state
            coast = coast_state(driver, state["world"])
            human, = [row for row in state["world"]["players"] if row["is_human"]]
            if (human["id"], human["owned_tech_ids"], coast) != (1, contract.TECHNOLOGIES, contract.COAST):
                raise ProtocolError("Original coastal Workshop world or starting technologies differ")
        trace.append(point)
        (directory / "trace-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
    if coast_state(driver, state["world"]) != coast:
        raise ProtocolError("Original coastal Workshop changed the observed shoreline")
    output = {"world": baseline["world"], "coast": coast, "initial_prototypes": baseline["prototypes"], "trace": trace}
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
    directory = Path(tempfile.mkdtemp(prefix="coastal-foil-", dir=args.artifacts))
    print(f"Private original coastal Workshop artifacts: {directory}", file=sys.stderr, flush=True)
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = prepare_source(driver)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != initial:
            raise ProtocolError("Original coastal Workshop observer changed during capture")
        write_response(dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=initial,
                            map_sha256=hashlib.sha256(terrain).hexdigest(), gaian_source=source,
                            ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256),
                       [{"id": case["id"], "status": "ok", "output": output}])
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original coastal Workshop trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
