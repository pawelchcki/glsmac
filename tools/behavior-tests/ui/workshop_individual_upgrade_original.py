#!/usr/bin/env python3
"""Observe the original map Action Upgrade Unit command at two treasury balances."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

from protocol import ProtocolError, load_request, write_response
from ui import ingame_menu_locations_original as menu
from ui import spatial
from ui import workshop_individual_upgrade_contract as contract
from ui import workshop_naval_launch_original as native_helpers
from ui import workshop_quote_locations_original as quote
from ui import workshop_upgrade_original as upgrade
from ui.vision import VisionError


PRODUCTION = upgrade.production
STOCK = PRODUCTION.creation.stock
STARTUP = STOCK.startup
SPECIAL = native_helpers.SPECIAL
CASES = Path(__file__).resolve().parent / "cases/design-workshop-individual-upgrade.json"


def fingerprint():
    digest = hashlib.sha256(quote.fingerprint().encode("ascii") + native_helpers.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__), CASES, Path(menu.__file__), Path(menu.glyphs.__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def prepare_source(driver, bonus):
    source = PRODUCTION.creation.apply_source_fixture(driver)
    copied = [path for path in (driver.work / "game").iterdir() if path.name.lower() == "gaians.txt"]
    if len(copied) != 1:
        raise ProtocolError("Original individual upgrade requires the private Gaian source")
    path, = copied
    prior = path.read_bytes()
    marker = b"TECH, Physic, SOCIAL,"
    if prior.count(marker) != 1:
        raise ProtocolError("Original individual upgrade Applied Physics marker differs")
    energy = f"ENERGY, {bonus}, ".encode("ascii") if bonus else b""
    changed = prior.replace(marker, b"TECH, Physic, TECH, Indust, " + energy + b"SOCIAL,")
    path.write_bytes(changed)
    return {**source, "upgrade_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def native_state(driver):
    state = upgrade.add_upgrade_state(driver, PRODUCTION.live_state(driver))
    memory = STARTUP.NativeMemory(driver)
    try:
        prototypes = STOCK.read_prototypes(memory, 1)
        base = state["human_base"]
        anchors = native_helpers.map_anchors
        address = memory.address(anchors.BASES_ADDRESS + base["runtime_id"] * anchors.BASE_RECORD_BYTES)
        size, project, *items = struct.unpack("<11i", memory.read(address + native_helpers.picker.QUEUE_SIZE_OFFSET, 44))
        if not 0 <= size <= len(items) or project != base["project_id"]:
            raise ProtocolError("Original individual upgrade queue no longer matches its project")
        state["queue"] = {"current": project, "waiting": items[:size]}
    finally:
        memory.close()
    return state, prototypes


def action_menu(image, reader, modal):
    if modal:
        headers = reader.headers(image)
        state = {"headers": menu.header_locations(image, headers) if headers else [], "child": None}
        if headers:
            state["menu_bounds"] = native_helpers.bounds(image, (4, 345, 134, 512), menu.HEADER_BACKGROUND)
    else:
        state = menu.observe(image, reader)
    if not state["headers"]:
        return []
    action, = [row for row in state["headers"] if row["label"] == "ACTION"]
    element = native_helpers.element
    rows = [
        element("main-menu", "menu", "Main menu", state["menu_bounds"], "painted-menu"),
        element("action-header", "option", action["label"], action["bounds"], "painted-control", "main-menu",
                selected=action["active"]),
        element("action-label", "text", action["label"], action["glyph_bounds"], "glyph-pixels", "action-header"),
    ]
    child = state["child"]
    if child is not None:
        if child["parent_index"] != 4:
            raise VisionError("Original individual upgrade did not open the Action submenu")
        rows.append(element("action-menu", "menu", "Action", child["bounds"], "painted-menu"))
        commands = [row for row in child["rows"] if row.get("label") == "UPGRADE UNIT"]
        if len(commands) != 1:
            raise VisionError("Original Action menu does not show one Upgrade Unit command")
        command, = commands
        key_box = command["right_glyph_bounds"]
        if key_box is None:
            raise VisionError("Original Upgrade Unit command has no painted shortcut")
        color = next(ink for ink, tone in menu.glyphs.IngameMenuVision.FONTS.items() if tone == command["tone"])
        shortcut = native_helpers.text(image, tuple(key_box), color, reader.vision, compact=True)
        rows.extend((
            element("upgrade-command", "option", command["label"], command["bounds"],
                    "painted-control", "action-menu", tone=command["tone"]),
            element("upgrade-label", "text", command["label"], command["glyph_bounds"], "glyph-pixels", "upgrade-command"),
            element("upgrade-shortcut", "text", shortcut, key_box, "glyph-pixels", "upgrade-command"),
        ))
    return rows


def visible_outline(image):
    pixels = image.load()
    strokes = [
        (y, left, right) for y in range(251, 263) for left, right in
        SPECIAL.NESTED.runs(range(152, 870), lambda x: pixels[x, y] == spatial.FRAME_GREEN, (600, 718))
    ]
    if len(strokes) != 1:
        raise VisionError("Original individual upgrade lacks its dialog top stroke")
    top, inner_left, right = strokes[0]
    left = inner_left - 1
    ends = []
    for x in (left, right):
        bottom = top + 1
        while bottom < 560 and pixels[x, bottom] == spatial.FRAME_GREEN:
            bottom += 1
        ends.append(bottom)
    if ends[0] != ends[1] or ends[0] - top < 250:
        raise VisionError("Original individual upgrade dialog side stroke differs")
    return [left, top, right + 1, ends[0]]


def upgrade_dialog(image, ocr, funded):
    element = native_helpers.element
    bounds = native_helpers.bounds
    reader = upgrade.dialog.NoticeVision(ocr)

    def ink(identity, box, parent, black=False):
        label = reader.text(image, box, black=black).replace("AVAILABLE}.", "AVAILABLE).")
        return element(identity, "text", label,
                       bounds(image, box, {SPECIAL.BLACK if black else SPECIAL.BLUE}), "glyph-pixels", parent)

    caption = ink("caption", (402, 261, 619, 281), "title-panel")
    rows = [
        element("dialog", "dialog", caption["label"], visible_outline(image), "painted-outline"),
        element("title-panel", "panel", "Caption", bounds(image, (175, 257, 848, 285), {quote.GREEN_OUTLINE}),
                "painted-frame", "dialog"),
        caption,
        element("portrait", "image", "Operations Director illustration",
                bounds(image, (173, 284, 381, 409), {quote.PORTRAIT_OUTLINE}), "painted-frame", "dialog"),
        element("message-panel", "panel", "Upgrade message",
                bounds(image, (382, 285, 848, 357), {quote.GREEN_OUTLINE}), "painted-frame", "dialog"),
    ]
    for index, box in enumerate(((385, 292, 842, 310), (385, 312, 842, 330), (385, 331, 842, 351))):
        rows.append(ink(f"line-{index}", box, "message-panel"))
    if funded:
        for index, top, bottom, sample, box in (
            (0, 418, 441, 430, (184, 422, 425, 439)), (1, 441, 465, 452, (184, 444, 430, 461)),
        ):
            identity = f"choice-{index}"
            label = ink(f"{identity}-label", box, identity, black=True)
            search = (177, top, 844, bottom)
            selected = image.getpixel((800, sample)) in quote.CHOICE_HIGHLIGHT
            rows.extend((
                element(identity, "option", label["label"], bounds(image, search, spatial.CONTROL_FILL),
                        "painted-control", "dialog", selected=selected),
                label,
            ))
            if selected:
                rows.append(element("choice-highlight", "selection-highlight", label["label"],
                                    bounds(image, search, quote.CHOICE_HIGHLIGHT), "painted-highlight", identity))
    y1, y2 = (470, 495) if funded else (419, 445)
    label_box = (495, 475, 527, 490) if funded else (495, 424, 527, 440)
    ok = ink("ok-label", label_box, "ok", black=True)
    rows.extend((
        element("ok", "button", ok["label"], bounds(image, (177, y1, 844, y2), spatial.CONTROL_FILL),
                "painted-control", "dialog"),
        ok,
    ))
    return rows


def map_hud(image, ocr, step):
    green = native_helpers.geometry.GREEN
    movement_color = (255, 0, 0) if step.upgraded else green
    rows = [
        SPECIAL.glyph(image, ocr, key, box, color, "map-hud")
        for key, box, color in (
            ("unit", (22, 638, 124, 655), green),
            ("stats", (28, 653, 119, 669), green),
            ("movement", (11, 695, 123, 710), movement_color),
            ("credits", (784, 741, 900, 756), native_helpers.geometry.TEAL),
            ("year", (784, 726, 901, 741), native_helpers.geometry.TEAL),
        )
    ]
    rows[3]["label"] = rows[3]["label"].replace("ENEROY:", "ENERGY:")
    if step.screen == "map":
        rows.append(SPECIAL.glyph(image, ocr, "map-base", (429, 327, 595, 343), (16, 228, 0), "map-hud"))
        project = SPECIAL.glyph(image, ocr, "map-project", (429, 343, 595, 360), (16, 228, 0), "map-hud")
        project["label"] = project["label"].strip("({[])} ")
        rows.append(project)
    return native_helpers.geometry.grouped(rows, "Measured original unit and treasury", "map-hud")


def render_state(image, vision, menu_reader, step):
    if image.size != (1024, 768):
        raise VisionError("Original individual upgrade requires the unscaled viewport")
    ocr = vision.vision
    records = map_hud(image, ocr, step) + action_menu(image, menu_reader, step.screen != "map")
    if step.screen != "map":
        records.extend(upgrade_dialog(image, ocr, step.screen == "quote"))
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": records}


def observe(driver, frame, vision, menu_reader, step, case, baseline):
    previous = None
    diagnostic = None
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        try:
            state, prototypes = native_state(driver)
            if baseline is not None and prototypes != baseline:
                raise ProtocolError("Original individual upgrade altered the active prototype table")
            with vision.Image.open(frame) as source:
                locations = render_state(source.convert("RGB"), vision, menu_reader, step)
            point = {"action": step.action, "locations": locations, **state}
            contract.validate_point(point, step, case)
        except (ProtocolError, VisionError, ValueError) as failure:
            diagnostic = failure
            previous = None
        else:
            if point == previous:
                return point, prototypes
            previous = point
        time.sleep(.35)
    raise ProtocolError(f"Original individual upgrade checkpoint {step.action} did not settle: {diagnostic}")


def drive(driver, step, previous):
    control = step.control
    if control == "upgrade-command":
        command, = [r for r in previous["locations"]["elements"] if r["id"] == "upgrade-command" and r["tone"] == "light"]
        left, top, right, bottom = command["bounds"]
        driver.click((left + right) // 2, (top + bottom) // 2)
    elif isinstance(control, str):
        STARTUP.base.raw_key(driver, control)
    elif control:
        driver.click(*control)


def prepare_unit(driver, observer, vision, directory, bonus):
    source = prepare_source(driver, bonus)
    terrain = STARTUP.base.arid_map()
    maps = driver.work / "game/maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    (maps / "PLANET.MP").write_bytes(terrain)
    STARTUP.setup(driver, observer, vision, directory, upgrade.contract.FIXTURE["reference_rng_seed"])
    native, _ = native_state(driver)
    if native["energy"]["1"] != 11 + bonus or [
        p["owned_tech_ids"] for p in native["world"]["players"] if p["is_human"]
    ] != [[1, 3]]:
        raise ProtocolError("Original individual upgrade private fixture did not initialize")
    for action, control, turn in upgrade.contract.ACTIONS:
        if action == "reopen-workshop":
            break
        upgrade.execute_control(driver, vision, directory, action, control, turn)
        upgrade.observe(driver, directory / f"{action}.png", action, vision, turn)
    return terrain, source


def capture(args, case, directory):
    observer = STARTUP.base.FactionVision()
    vision = STARTUP.transport.base.ContextVision()
    menu_reader = menu.glyphs.IngameMenuVision()
    driver = None
    try:
        driver = STARTUP.transport.base.ContextDriver(args.assets, args.wine, directory)
        build = directory / "produce-source-unit"
        build.mkdir()
        terrain, source = prepare_unit(driver, observer, vision, build, contract.bonus_for(case))
        trace = []
        baseline = None
        for step in contract.PLANS[case["id"]]:
            drive(driver, step, trace[-1] if trace else None)
            point, prototypes = observe(driver, directory / f"{step.action}.png", vision, menu_reader, step, case, baseline)
            if baseline is None:
                baseline = prototypes
            trace.append(point)
            (directory / "individual-upgrade-progress.json").write_text(json.dumps(trace, indent=2) + "\n")
        output = {"trace": trace}
        contract.validate_output(output, case)
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(terrain).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, source, output
    finally:
        if driver is not None:
            driver.close()
        observer.vision.close()
        vision.vision.close()
        menu_reader.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        contract.validate_case(case)
    if not cases:
        raise ProtocolError("Original individual upgrade requires a declared case")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="individual-upgrade-", dir=args.artifacts))
    print(f"Private original individual upgrade artifacts: {directory}", file=sys.stderr, flush=True)
    records = []
    sources = {}
    reference = None
    for case in cases:
        child = directory / case["id"]
        child.mkdir()
        metadata, source, result = capture(args, case, child)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original individual upgrade reference runtime metadata differs")
        reference = metadata
        sources[case["id"]] = source
        records.append({"id": case["id"], "status": "ok", "output": result})
    contract.validate_pair({row["id"]: row["output"] for row in records})
    if initial != fingerprint():
        raise ProtocolError("Original individual upgrade observer changed during recording")
    write_response(dict(reference, contract=contract.ALGORITHM, adapter_sha256=initial, gaian_sources=sources), records)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original individual upgrade failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
