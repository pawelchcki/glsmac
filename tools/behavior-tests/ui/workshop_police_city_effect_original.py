#!/usr/bin/env python3
"""Observe an original Workshop Police Infantry's effect in the city's Psych view."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import social_engineering_original as social, spatial
from ui import workshop_police_chassis_eligibility_original as eligibility
from ui import workshop_two_base_upgrade_original as world_reader
from ui.save_load_locations_original import bounds, element, text, union
from ui.vision import VisionError


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/design-workshop-police-city-effect.json"
REFERENCE = HERE / "observations/smacx-gog-2.0-design-workshop-police-chassis-eligibility.json"
START = eligibility.START
SPECIAL = eligibility.SPECIAL
WORKSHOP = world_reader.WORKSHOP
CITY = world_reader.CITY
NATIVE_MODAL = {"map": 0, "resource": 0, "psych": 0, "editor-warning": 1, "population-menu": 1, "create": 1}
CITY_GREEN = (16, 228, 0)
WHITE = (235, 235, 235)
BLACK = (0, 0, 0)
PORTRAIT_FRAMES = {(224, 192, 96): "worker", (224, 44, 20): "drone"}


def accepted_design(input_case):
    suite = read_json(eligibility.CASES)
    fixture, = suite["cases"]
    recording = read_json(REFERENCE)
    output = validate_observations(recording, suite)[fixture["id"]]
    if recording["repeat"] != 2 or input_case["fixture"] != fixture["input"]["fixture"]:
        raise ProtocolError("Original policing case requires the exact repeated Workshop availability fixture")
    desired = input_case["source_actions"]
    selected = [step for step in fixture["input"]["steps"] if step["id"] in desired]
    if [step["id"] for step in selected] != desired:
        raise ProtocolError("Original Workshop source controls do not match the declared ability path")
    probe = dict(fixture["input"], steps=selected)
    committed, = [row["committed_design"] for row in output["trace"] if row["action"] == "apply-police-infantry"]
    return probe, committed, recording["reference"]


def native(driver, step):
    state, _ = world_reader.all_native(driver, step)
    _, _, policies = social.read_social(driver)
    if state["energy"] != {owner: row["energy"] for owner, row in policies.items()}:
        raise ProtocolError("Original policing readbacks disagree on faction energy")
    home, = [row for row in state["world"]["bases"] if row["owner"] == 1]
    stationed = [row["runtime_id"] for row in state["world"]["units"] if (row["owner"], row["x"], row["y"]) ==
                  (1, home["x"], home["y"])]
    return dict(state, garrison=stationed, social=policies)


def city_controls(image, ocr, view):
    items = [WORKSHOP.glyph(image, ocr, "city-name", (303, 585, 716, 616), CITY_GREEN)]
    if items[0]["label"] != "GAIA'S LANDING":
        raise VisionError("Original policing comparison is not at Gaia's Landing")
    for name, search, pixel in (
        ("resource", (315, 296, 449, 322), (321, 306)),
        ("support", (448, 296, 579, 322), (453, 306)),
        ("psych", (577, 296, 708, 322), (584, 306)),
    ):
        area = bounds(image, search, spatial.CONTROL_FILL)
        left, top, right, bottom = area
        selected = image.getpixel(pixel) in CITY.SELECTED_TAB
        identity = f"{name}-tab"
        label = WORKSHOP.glyph(image, ocr, identity + "-label", (left + 4, top + 2, right - 4, bottom - 2),
                               BLACK, identity)
        if label["label"] != name.upper() or selected != (view == name):
            raise VisionError(f"Original city tab differs for {name}")
        items.extend((element(identity, "tab", label["label"], area, "painted-control", selected=selected), label))
    return items


def portrait(image, identity, search, frame_sample, parent):
    kind = PORTRAIT_FRAMES.get(image.getpixel(frame_sample))
    if kind is None:
        raise VisionError(f"Original Psych portrait {identity} has no recognized painted frame")
    measured = spatial.measure_bounds(image, search, lambda color: color != BLACK)
    return element(identity, "portrait", kind.upper(), measured, "painted-visible-portrait", parent, kind=kind)


def psych_locations(image, ocr, population):
    if population != 8:
        raise VisionError("Original Psych comparison requires the prepared population of eight")
    items = city_controls(image, ocr, "psych")
    rows = {}
    for index, name in enumerate(("unmodified", "police")):
        top = 100 + 39 * index
        caption = (565, top + 8, 658, top + 31)
        if not any(pixel == WHITE for pixel in image.crop(caption).getdata()):
            if index == 0:
                raise VisionError("Original Psych comparison lacks the unmodified citizen row")
            continue
        identity = f"psych-{name}"
        label = WORKSHOP.glyph(image, ocr, identity + "-label", caption, WHITE, identity)
        if label["label"] != name.upper():
            raise VisionError(f"Unexpected original Psych row: {label['label']}")
        cells = []
        for citizen in range(population):
            left = 317 + 23 * citizen
            right = left + (23 if citizen < population - 1 else 30)
            cells.append(portrait(image, f"{identity}-citizen-{citizen + 1}", (left, top, right, top + 38),
                                  (left + 4, top), identity))
        items.extend((element(identity, "row", label["label"],
                              union([label["bounds"], *(cell["bounds"] for cell in cells)]), "visible-element-union"),
                      label, *cells))
        rows[name] = [row["kind"] for row in cells]
    citizens = []
    for index in range(population):
        left = 269 + 48 * index
        citizens.append(portrait(image, f"inhabitant-{index + 1}", (left, 628, left + 39, 676),
                                 (left + 5, 628), "inhabitants"))
    items.extend((element("inhabitants", "group", "Inhabitants",
                          union([row["bounds"] for row in citizens]), "visible-element-union"), *citizens))
    return items, dict(rows, inhabitants=[row["kind"] for row in citizens])


def create_locations(image, ocr, expected_focus):
    outline = bounds(image, (155, 230, 869, 544), {SPECIAL.OUTLINE})
    label = WORKSHOP.glyph(image, ocr, "create-title", (366, 237, 655, 258), SPECIAL.BLUE, "create-dialog")
    if label["label"] != "SELECT TYPE OF UNIT TO CREATE":
        raise VisionError("Original Scenario Editor Create Unit list has not opened")
    items = [element("create-dialog", "dialog", label["label"], outline, "painted-outline"), label]
    selected = []
    for index, expected in enumerate(("UNITY GUNSHIP", "GUN NEEDLEJET", "POLICE INFANTRY")):
        y = 269 + 19 * index
        identity = f"create-option-{index}"
        label = WORKSHOP.glyph(image, ocr, identity + "-label", (177, y + 1, 451, y + 17), BLACK, identity)
        if label["label"] != expected:
            raise VisionError(f"Unexpected original authored unit option {label['label']}")
        active = image.getpixel((803, y + 7)) in eligibility.aircraft.abilities.SELECTED_FILL
        if active:
            selected.append(index)
        items.extend((element(identity, "option", expected, bounds(image, (169, y, 832, y + 18), spatial.CONTROL_FILL),
                              "painted-control", "create-dialog", selected=active), label))
    if selected != expected_focus:
        raise VisionError("Original Police Infantry row has not reached the declared focus")
    for index, label in enumerate(("ALL", "PLAYER", "MORALE", "OK", "CANCEL")):
        x = 170 + index * 137
        identity = f"create-{label.lower()}"
        area = bounds(image, (x, 508, x + 135, 533), spatial.CONTROL_FILL)
        glyph = WORKSHOP.glyph(image, ocr, identity + "-label", (x + 22, 513, x + 111, 530), BLACK, identity)
        if glyph["label"] != label:
            raise VisionError(f"Original Create Unit footer label differs: {glyph['label']}")
        items.extend((element(identity, "button", label, area, "painted-control", "create-dialog"), glyph))
    for identity, search in (("scroll-up", (831, 272, 851, 290)),
                             ("scroll-thumb", (831, 435, 851, 466)),
                             ("scroll-down", (831, 476, 851, 496))):
        area = bounds(image, search, {(53, 61, 115), (17, 50, 79)})
        items.append(element(identity, "button", None, area, "painted-control", "create-dialog"))
    return items


def map_locations(image, ocr, state, step):
    home, = [row for row in state["world"]["bases"] if row["owner"] == 1]
    x, y = state["camera"]["target_tile"]
    center = 528 + 48 * (home["x"] - x)
    top = 328 + 24 * (home["y"] - y)
    title = WORKSHOP.glyph(image, ocr, "map-city", (center - 87, top, center + 87, top + 14), CITY_GREEN)
    if title["label"] != "GAIA'S LANDING":
        raise VisionError("Original policing map lacks the measured home city")
    items = [title, WORKSHOP.glyph(image, ocr, "map-menu", (16, 526, 105, 551), world_reader.funded.ORANGE)]
    if "selected_unit" in step:
        identity = step["selected_unit"]
        selected, = [row for row in state["world"]["units"] if row["runtime_id"] == identity]
        name = WORKSHOP.glyph(image, ocr, "selected-unit", (21, 637, 125, 655), (116, 156, 56))
        if state["map_selection"] != {"mode": 1, "unit_runtime_id": identity} or name["label"] != selected["prototype_name"].upper():
            raise VisionError("Original mapped garrison unit HUD differs from the native selection")
        items.append(name)
    return items


def render(image, ocr, state, step):
    view = step["screen"]
    psych = None
    if view == "map":
        items = map_locations(image, ocr, state, step)
    elif view == "editor-warning":
        items = world_reader.setup_locations(image, ocr, step)
    elif view == "population-menu":
        palette = {(103, 91, 181), (28, 80, 99), (120, 164, 212), (104, 140, 196)}
        label = WORKSHOP.glyph(image, ocr, "increase-label", (494, 309, 747, 329), (176, 212, 235), "increase")
        if label["label"] != "INCREASE BASE POPULATION":
            raise VisionError("Original Edit Base population command is absent")
        items = [
            element("edit-base-menu", "menu", "Edit Base", bounds(image, (488, 308, 781, 691), palette), "painted-menu"),
            element("increase", "option", label["label"], bounds(image, (488, 308, 781, 328), palette),
                    "painted-control", "edit-base-menu"),
            label,
        ]
    elif view == "create":
        items = create_locations(image, ocr, step["focus"])
    elif view == "psych":
        items, psych = psych_locations(image, ocr, state["world"]["bases"][0]["population"])
    else:
        items = city_controls(image, ocr, "resource")
        if step["editor"]:
            area = bounds(image, (716, 294, 845, 319), spatial.CONTROL_FILL)
            label = WORKSHOP.glyph(image, ocr, "edit-base-label", (734, 299, 826, 316), BLACK, "edit-base")
            if label["label"] != "EDIT BASE":
                raise VisionError("Original Edit Base control is missing")
            items.extend((element("edit-base", "button", label["label"], area, "painted-control"), label))
        if step.get("worked_symbols"):
            centers = ((464, 165), (560, 165), (416, 189), (608, 189), (464, 213), (560, 213), (512, 141), (512, 237))
            for index, (x, y) in enumerate(centers, start=1):
                area = bounds(image, (x - 12, y - 12, x + 12, y + 12), {(235, 232, 62)})
                items.append(element(f"worked-tile-{index}", "marker", "Worked tile", area, "painted-icon"))
    return {"space": spatial.VIEWPORT_SPACE, "size": [1024, 768], "elements": items}, psych


def observe(driver, vision, directory, step):
    frame = directory / f"{step['id']}.png"
    previous, diagnostic = None, None
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            state = native(driver, step)
            if (state["world"]["turn"], state["modal_state"], state["workshop_open"], state["editor"]["active"]) != (
                    1, NATIVE_MODAL[step["screen"]], False, step["editor"]):
                raise VisionError("Original policing view, year or editor activation has not settled")
            if state["garrison"] != step["garrison"]:
                raise VisionError("Original garrison has not reached the declared comparison")
            city = state["world"]["bases"][0]
            if [city["population"], city["workers"]] != step["population_workers"]:
                raise VisionError("Original city population and tile assignments did not settle")
            if "camera" in step and state["camera"]["target_tile"] != step["camera"]:
                raise VisionError("Original scenario cursor does not match the declared adjacent site")
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
            if image.size != (1024, 768):
                raise VisionError("Original policing trace requires the unscaled viewport")
            locations, psych = render(image, vision.vision, state, step)
            point = dict(state, action=step["id"], screen=step["screen"], controls=step["controls"],
                         psych=psych, locations=locations)
        except (VisionError, ValueError) as failure:
            previous, diagnostic = None, failure
        else:
            if point == previous:
                return point
            previous = point
        time.sleep(.25)
    raise ProtocolError(f"Original policing checkpoint {step['id']} did not settle: {diagnostic}")


def capture(driver, observer, vision, directory, config):
    route, known_design, reference = accepted_design(config)
    _, known_opening = eligibility.initial_needlejet()
    preparation = directory / "author-police-infantry"
    preparation.mkdir()
    terrain, source, authored = eligibility.capture(driver, observer, vision, preparation, route, known_opening)
    created, = [row for row in authored["trace"] if row["action"] == "apply-police-infantry"]
    if created["committed_design"] != known_design:
        raise ProtocolError("Freshly authored Police Infantry differs from the original availability record")
    trace = []
    for step in config["steps"]:
        for control in step["controls"]:
            if isinstance(control, str):
                START.base.raw_key(driver, control)
            else:
                driver.click(*control)
        eligibility.tooltips.move(driver, [20, 20])
        point = observe(driver, vision, directory, step)
        if [row["id"] for row in point["world"]["players"]] != list(range(1, 8)):
            raise ProtocolError("Original policing lost a faction from the observation")
        trace.append(point)
        (directory / "policing-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        print(f"Captured {step['id']}", file=sys.stderr, flush=True)
    return terrain, source, reference, {"trace": trace, "authored_design": created["committed_design"],
                                        "workshop_quote": created["render"], "workshop_locations": created["locations"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Expected the declared original Workshop policing case")
    case, = request["cases"]
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="workshop-police-city-effect-", dir=args.artifacts))
    print(f"Private original policing captures: {directory}", file=sys.stderr, flush=True)
    with ExitStack() as close:
        observer = START.base.FactionVision()
        close.callback(observer.vision.close)
        vision = START.transport.base.ContextVision()
        close.callback(vision.vision.close)
        driver = START.transport.base.ContextDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        terrain, source, reference, output = capture(driver, observer, vision, directory, case["input"])
        map_digest = hashlib.sha256(terrain).hexdigest()
        if (map_digest != reference["map_sha256"] or source != reference["gaian_source"]
                or any(driver.metadata[key] != reference[key]
                       for key in ("executable_sha256", "assets_sha256", "engine_version"))):
            raise ProtocolError("Original policing does not match the established source and game")
        fingerprint = hashlib.sha256(reference["adapter_sha256"].encode("ascii"))
        for path in (Path(__file__), CASES, REFERENCE, eligibility.CASES, Path(eligibility.__file__),
                     Path(world_reader.__file__), Path(social.__file__)):
            fingerprint.update(path.read_bytes())
        metadata = dict(driver.metadata, adapter_sha256=fingerprint.hexdigest(), contract=case["algorithm"],
                        map_sha256=map_digest, gaian_source=source, paired_adapter_sha256=reference["adapter_sha256"],
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
    write_response(metadata, [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as failure:
        print(f"Original Workshop city policing trace failed: {failure}", file=sys.stderr, flush=True)
        raise SystemExit(1) from failure
