#!/usr/bin/env python3
"""Record original Workshop design and world restoration through Save/Load."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from state_trace import save_load_original as persistence
from ui import spatial
from ui import workshop_creation_original as creation
from ui import workshop_nested_locations_original as nested
from ui import workshop_persistence_contract as contract
from ui import workshop_retirement_original as retirement
from ui.save_load_locations_original import element, union
from ui.vision import VisionError


STOCK = creation.stock
REFERENCE = STOCK.startup
CASES = Path(__file__).resolve().parent / "cases/design-workshop-persistence.json"


def fingerprint():
    digest = hashlib.sha256(retirement.fingerprint().encode("ascii") + nested.fingerprint().encode("ascii"))
    for path in (Path(__file__), Path(contract.__file__), Path(persistence.__file__), CASES,
                 Path(element.__code__.co_filename)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def design_locations(image, ocr):
    if image.size != tuple(contract.SIZE):
        raise VisionError("Original Workshop persistence requires an unscaled viewport")
    selected = [row for row in nested.roster_cells(image, image.load()) if row["highlighted"]]
    if len(selected) != 1:
        raise VisionError("Original Workshop design roster lacks a unique painted highlight")
    roster = selected[0]
    left, top, right, bottom = roster["bounds"]

    def glyph(identity, region, color, parent):
        label = STOCK.read_label(STOCK.label_mask(image, region, color, ocr), ocr)
        bounds = spatial.measure_bounds(image, region, lambda pixel: pixel == color)
        return element(identity, "text", label, bounds, "glyph-pixels", parent)

    name = glyph("roster-name", (left + 3, top + 2, right - 3, top + 17), nested.ROSTER_GLYPH, "roster-card")
    stats = glyph("roster-stats", (left + 3, bottom - 14, right - 3, bottom - 2), nested.ROSTER_GLYPH, "roster-card")
    if (name["label"], stats["label"]) != ("1. LASER", "2-1-1"):
        raise VisionError("Original Workshop roster highlight does not identify the Laser Squad")
    rows = [element("roster-card", "option", name["label"], roster["bounds"], "painted-frame", "workshop",
                    selected=True, column=roster["column"]), name, stats]
    for identity, region in (
        ("preview-name", (385, 203, 638, 227)),
        ("material-quote", (470, 225, 551, 241)),
        ("prototype-quote", (423, 239, 588, 254)),
    ):
        rows.append(glyph(identity, region, STOCK.WORKSHOP_TEXT, "workshop"))
    prefix, sep, amount = rows[-1]["label"].partition(":")
    if not sep or prefix != "PROTOTYPE COST" or not amount.strip().isdigit():
        raise VisionError("Original Workshop prototype cost has no readable numeral")
    frame = element("workshop", "group", "Measured Workshop design", union([row["bounds"] for row in rows]),
                    "visible-element-union")
    return int(amount), {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": [frame, *rows]}


def send_control(driver, control):
    if control == "type-filename":
        subprocess.run(["xdotool", "type", "--clearmodifiers", "--delay", "90", contract.FILE_NAME],
                       env=driver.env, check=True, timeout=10)
    elif control == "hold":
        REFERENCE.timing.hold_units(driver)
    elif isinstance(control, str):
        REFERENCE.base.raw_key(driver, control)
    elif control:
        driver.click(*control)


def read_persistence_screen(driver, vision, path, action, screen):
    filename = None
    if screen == "load-summary":
        difficulty, year = contract.SUMMARY
        persistence.wait_text(driver, vision, path, (375, 260, 655, 282), difficulty)
        persistence.wait_contrasted_text(driver, vision, path, (510, 308, 648, 330), year,
                                         lambda rgb: rgb[1] > 100 and rgb[2] > 100)
        return {"difficulty": difficulty, "mission_year": year}, filename
    persistence.wait_text(driver, vision, path, persistence.TITLE_BOX, screen.upper())
    if action == "name-save":
        persistence.wait_contrasted_text(driver, vision, path, (365, 478, 452, 494), contract.FILE_NAME,
                                         lambda rgb: rgb[1] > 100 and rgb[2] > 100)
        filename = contract.FILE_NAME
    elif screen == "load":
        persistence.wait_contrasted_text(driver, vision, path, (378, 229, 472, 248), contract.FILE_NAME,
                                         lambda rgb: max(rgb) < 95)
        filename = contract.FILE_NAME
    return {"caption": screen.upper()}, filename


def read_native_dialog(driver, modal):
    previous = None
    deadline = time.monotonic() + persistence.TIMEOUT
    while time.monotonic() < deadline:
        state = STOCK.live_state(driver)
        if state["modal_state"] != modal or state["workshop_open"]:
            previous = None
        elif state == previous:
            return state
        else:
            previous = state
        time.sleep(.35)
    raise ProtocolError("Original persistence dialog state did not settle")


def observe(driver, path, vision, action, screen):
    modal = contract.MODALS[screen]
    filename = None
    geometry = None
    if screen in ("save", "load", "load-summary"):
        rendered, filename = read_persistence_screen(driver, vision, path, action, screen)
        state = read_native_dialog(driver, modal)
    elif screen == "retirement":
        state = retirement.observe_retirement(driver, path, vision, int(action == "highlight-retire-choice"))
        rendered = state["render"]
    else:
        if action in ("confirm-save", "confirm-load"):
            persistence.wait_map(driver, vision, path)
        state = STOCK.observe(driver, path, modal, vision)
        rendered = state["render"]
        if action in contract.MEASUREMENTS:
            with vision.Image.open(path) as source:
                prototype_cost, geometry = design_locations(source.convert("RGB"), vision.vision)
            rendered["prototype_cost_minerals"] = prototype_cost
    return state, rendered, filename, geometry


def capture(driver, observer, vision, directory):
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    terrain = REFERENCE.base.arid_map()
    (maps / "PLANET.MP").write_bytes(terrain)
    REFERENCE.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    save = driver.work / "game/saves" / contract.FILE_NAME
    if save.exists():
        raise ProtocolError("Original Workshop fixture already contains its test filename")
    original = None
    snapshots = {}
    points = []
    saved_digest = None
    for action, control, screen in contract.STEPS:
        send_control(driver, control)
        state, render, filename, locations = observe(driver, directory / f"{action}.png", vision, action, screen)
        world = state["world"]
        if original is None:
            original = state
            human, = [player for player in world["players"] if player["is_human"]]
            if (human["id"], human["owned_tech_ids"]) != (1, [3]):
                raise ProtocolError("Original Workshop persistence fixture did not start with Applied Physics only")
        relation = contract.expected_world_relation(action)
        expected_world = contract.held_scout(original["world"]) if relation == "held-scout" else original["world"]
        if world != expected_world:
            raise ProtocolError(f"Unexpected all-player world after original control {action}")
        if action in {"confirm-save", "hold-scout", contract.RESTORE_ACTION}:
            snapshots[relation] = world
        other = [row for row in state["prototypes"] if row["slot"] != contract.DESIGN_SLOT]
        if other != original["prototypes"]:
            raise ProtocolError(f"Unrelated original prototype records changed after {action}")
        design = next((row for row in state["prototypes"] if row["slot"] == contract.DESIGN_SLOT), None)
        if action == "confirm-save":
            if not save.is_file() or save.stat().st_size == 0:
                raise ProtocolError("Confirmed original save did not write its private file")
            saved_digest = hashlib.sha256(save.read_bytes()).digest()
        points.append({"action": action, "screen": screen, "modal_state": state["modal_state"],
                       "draft": state["draft"], "world_relation": relation, "design": design,
                       "save_present": save.is_file(), "filename": filename, "render": render, "locations": locations})
        (directory / "trace-progress.json").write_text(json.dumps(points, indent=2) + "\n")
    output = {"saved_world": snapshots["saved"], "held_world": snapshots["held-scout"],
              "restored_world": snapshots["restored"], "trace": points,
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
    source_fingerprint = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="persistence-", dir=args.artifacts))
    print(f"Private original Workshop persistence artifacts: {directory}", file=sys.stderr, flush=True)
    observer = REFERENCE.base.FactionVision()
    vision = REFERENCE.transport.base.ContextVision()
    driver = None
    try:
        driver = REFERENCE.transport.base.ContextDriver(args.assets, args.wine, directory)
        source = creation.apply_source_fixture(driver)
        terrain, output = capture(driver, observer, vision, directory)
        if fingerprint() != source_fingerprint:
            raise ProtocolError("Original Workshop persistence observer changed during capture")
        write_response(dict(driver.metadata, contract=contract.ALGORITHM, adapter_sha256=source_fingerprint,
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
        print(f"Original Workshop persistence failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
