#!/usr/bin/env python3
"""Record original Workshop Hypnotic Trance and a matched ordinary Hive AI turn."""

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
from state_trace import ai_hive_psi_attack_original as psi, ai_hive_psi_presentation_original as presentation
from state_trace import ai_opening_original as opening, ai_production_original as units
from state_trace import ai_rival_attack_original as combat, ai_rival_pods_original as pods, original
from ui import map_hud_locations_original as hud, multiplayer_setup_original as setup, spatial, unit_orders_original as keys
from ui import workshop_police_chassis_eligibility_original as eligibility, workshop_tooltips_original as pointer
from ui import workshop_research_auto_design_original as research, workshop_trace_original as stock
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-trance-psi.json"
WINDOWS_HELPER = DIRECTORY / "workshop_trance_psi_win.py"
DOCUMENT = DIRECTORY / "design-workshop-trance-psi.md"
AUTHORED_SLOT = 64
TRANCE_FLAG = 262144
RECIPE = (0, 0, 0, 1)
COMPONENTS = ("chassis_id", "weapon_id", "armor_id", "reactor_id")
STEPS = ("open-workshop", "open-ability-picker", "focus-trance", "cancel-picker", "reopen-picker",
         "refocus-trance", "choose-trance", "apply-design", "done")


class TranceDriver(psi.PsiDriver):
    def reset(self):
        game = self.work / "game"
        (game / "Alpha Centauri.Ini").write_text(
            "[Alpha Centauri]\nDirectDraw=0\nds3d=0\neax=0\nDisableOpeningMovie=1\nVideo Mode=1024\n"
            "[PREFERENCES]\nForceOldVoxelAlgorithm=1\n")
        paths = (WINDOWS_HELPER, game / "terranx.exe", self.events, self.arm, self.stop)
        command = [str(self.wine), str(original.transport.runtime / "pythonw.exe")]
        command.extend(map(original.transport.winpath, paths))
        self.process = subprocess.Popen(command, cwd=game, env=self.env, stdout=self.log, stderr=self.log)


def fingerprint():
    digest = hashlib.sha256(psi.fingerprint().encode("ascii")
                            + presentation.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, WINDOWS_HELPER, DOCUMENT, Path(eligibility.__file__), Path(research.__file__), Path(pointer.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def source_fixture(game, fixture):
    maps = game / "maps"
    for path in maps.iterdir():
        if path.is_file() and path.suffix.lower() == ".mp":
            path.unlink()
    map_data = original.base.arid_map()
    (maps / "PLANET.MP").write_bytes(map_data)
    hive = psi.stage_source(game, fixture["source_bonus"])
    gaia, = (path for path in game.iterdir() if path.name.lower() == "gaians.txt")
    data = gaia.read_bytes()
    marker = b"TECH, Ecology, SOCIAL,"
    if data.count(marker) != 1 or fixture["gaian_added_technology"] != "Brain":
        raise ProtocolError("Original Trance probe requires the declared Gaian technology source")
    changed = data.replace(marker, b"TECH, Ecology, TECH, Brain, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(map_data).hexdigest(),
            "hive_source_sha256": hive,
            "gaian_original_sha256": hashlib.sha256(data).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def design_state(driver, in_workshop):
    memory = original.NativeMemory(driver)
    try:
        designs = [row for row in stock.read_prototypes(memory, 1) if 64 <= row["slot"] < 128]
        draft = stock.read_draft(memory, 1) if in_workshop else None
        return designs, draft
    finally:
        memory.close()


def layout(image, items):
    if image.size != (1024, 768):
        raise VisionError("Original Trance geometry requires an unscaled viewport")
    return {"space": spatial.VIEWPORT_SPACE, "size": list(image.size), "elements": items}


def picker_layout(image, ocr):
    items = eligibility.ability_picker(image, ocr)
    by_id = {row["id"]: row for row in items}
    if {row["id"] for row in items if row["role"] == "option"} != {"option-0", "option-1"}:
        raise VisionError("Original Trance picker does not have its two observed rows")
    row = by_id["option-1"]
    _, top, right, bottom = row["bounds"]
    desc = research.glyph(image, ocr, "option-1-label", (214, top + 1, right, bottom), eligibility.SPECIAL.BLACK,
                          "option-1")
    if not desc["label"].startswith("HYPNOTIC TRANCE: +50% DEFENSE VS. PSI"):
        raise VisionError(f"Original Trance description differs: {desc['label']}")
    row["label"] = desc["label"]
    return [desc if item["id"] == desc["id"] else item for item in items if item["id"] != "option-1-cost"]


def preview_labels(image, ocr, render, draft):
    color = stock.WORKSHOP_TEXT
    items = [
        element("draft-cost", "text", f"COST: {render['cost_minerals']}",
                bounds(image, (455, 225, 569, 243), {color}), "glyph-pixels", "workshop"),
        research.glyph(image, ocr, "draft-stats", (417, 418, 607, 445), color, "workshop"),
    ]
    if draft["ability_flags"]:
        status = (420, 242, 604, 257)
        items.append(research.glyph(image, ocr, "prototype-status", status, color, "workshop"))
        for key, label, region, ink in (
            ("name", "Hypnotic Trance:", (681, 321, 775, 331), color),
            ("effect", "+50% defense vs.", (681, 331, 775, 342), (176, 212, 235)),
            ("target", "Psi", (681, 342, 775, 352), (176, 212, 235)),
        ):
            items.append(element(f"trance-card-{key}", "text", label,
                                 bounds(image, region, {ink}), "glyph-pixels", "ability-1"))
    return items


def workshop_point(driver, vision, frame, step):
    picker = step in ("open-ability-picker", "focus-trance", "reopen-picker", "refocus-trance")
    deadline = time.monotonic() + 16
    failure = None
    while time.monotonic() < deadline:
        try:
            driver.snapshot(frame)
            designs, draft = design_state(driver, True)
            with vision.Image.open(frame) as source:
                image = source.convert("RGB")
            if picker:
                items = picker_layout(image, vision.vision)
                selected, = [row["row"] for row in items if row["role"] == "option" and row["selected"]]
                if selected != int(step in ("focus-trance", "refocus-trance")):
                    raise VisionError("Original Trance picker focus has not settled")
                render = None
            else:
                items, render = research.workshop_layout(driver, frame, image, vision)
                items = [row for row in items if row["id"] not in ("draft-cost", "draft-stats")]
                items.extend(preview_labels(image, vision.vision, render, draft))
            expected = TRANCE_FLAG if step in ("choose-trance", "apply-design") else 0
            if ((draft["slot"], draft["ability_flags"]) != (AUTHORED_SLOT, expected)
                    or tuple(draft[key] for key in COMPONENTS) != RECIPE
                    or len(designs) != int(step == "apply-design")):
                raise VisionError("Original Trance draft or committed roster has not settled")
            return {"action": step, "draft": draft, "designs": designs, "render": render,
                    "locations": layout(image, items)}
        except VisionError as error:
            failure = error
            time.sleep(.2)
    raise VisionError(f"Original Trance Workshop point {step} failed: {failure}")


def author(driver, vision, directory, controls):
    trace = []
    for step, control in zip(STEPS, controls, strict=True):
        if isinstance(control, str):
            keys.raw_key(driver, control)
        else:
            driver.click(*control)
        pointer.move(driver, [20, 20])
        if step != "done":
            point = workshop_point(driver, vision, directory / f"{step}.png", step)
            trace.append(point)
    committed, = trace[-1]["designs"]
    if (committed["slot"], committed["name"], committed["ability_flags"],
            tuple(committed[key] for key in COMPONENTS)) != (AUTHORED_SLOT, "Trance Scout Infantry", TRANCE_FLAG, RECIPE):
        raise ProtocolError("Original Workshop did not author the measured Trance infantry recipe")
    return trace, committed


def apply_defender_prototype(driver, raw, committed, target):
    if target == 2:
        return raw
    source = raw["units"][0]
    if (source["runtime_id"], source["owner"], source["prototype_id"], source["x"], source["y"],
            source["damage"]) != (0, 1, 2, 2, 6, 9) or target != committed["slot"]:
        raise ProtocolError("Original Trance unit pointer fixture requires the declared Scout and committed recipe")
    memory = original.NativeMemory(driver)
    try:
        address = memory.address(units.UNIT_TABLE + 10)
        before, after = struct.pack("<h", source["prototype_id"]), struct.pack("<h", target)
        with Path(memory.file.name).open("r+b", buffering=0) as writable:
            if (memory.read(address, 2) != before
                    or os.pwrite(writable.fileno(), after, address) != len(after)
                    or memory.read(address, 2) != after):
                raise ProtocolError("Original Trance unit pointer could not be verified")
    finally:
        memory.close()
    expected = deepcopy(raw)
    expected["units"][0].update(prototype_id=target, prototype_name=committed["name"])
    actual = original.native(driver)
    if actual != expected:
        raise ProtocolError("Original Trance prototype pointer changed undeclared world fields")
    return actual


def map_point(driver, vision, frame, raw, fixture):
    state = psi.snapshot(driver, raw, fixture)
    native = presentation.native_presentation(driver)
    driver.snapshot(frame)
    with vision.Image.open(frame) as source:
        image = source.convert("RGB")
    ocr = vision.vision
    items = []
    for name, label, contour, glyph, color in (
        ("turn-complete", "TURN COMPLETE", (780, 569, 1019, 598), (833, 574, 977, 591), hud.ORANGE_TEXT),
        ("mission-year", f"MISSION YEAR {2100 + raw['turn']}", None, (784, 726, 900, 741), hud.TEAL_TEXT),
    ):
        if contour is not None:
            items.append(element(name, "button", label, bounds(image, contour, {color}), "painted-outline"))
        else:
            items.append(element(name, "text", label, bounds(image, glyph, {color}), "glyph-pixels"))
            if text(image, glyph, color, ocr) != label:
                raise VisionError(f"Original Trance map has no painted {label}")
            continue
        if text(image, glyph, color, ocr) != label:
            raise VisionError(f"Original Trance map has no painted {label}")
        items.append(element(name + "-label", "text", label, bounds(image, glyph, {color}), "glyph-pixels", name))
    if raw["turn"] == 2:
        for name, region in (("tile-terrain", (144, 620, 231, 650)), ("tile-coordinates", (185, 676, 236, 696))):
            display = text(image, region, hud.GREEN_TEXT, ocr, compact=name == "tile-coordinates")
            if display:
                items.append(element(name, "text", display, bounds(image, region, {hud.GREEN_TEXT}), "glyph-pixels"))
    return {"world": raw, "encounter": state["encounter"], "map_ui": native,
            "unit_morale": [{"runtime_id": unit["native_slot"], "value": unit["native_morale"]}
                            for unit in state["units"]], "locations": layout(image, items)}


def promotion_layout(image, vision):
    blue = (92, 124, 188)
    ocr = vision.vision
    items = []
    for name, expected, region in (
        ("caption", "SECURITY CHIEF", (399, 260, 621, 281)),
        ("report-1", "OUR TRANCE SCOUT INFANTRY UNIT HAS PERFORMED ADMIRABLY, AND HAS", (383, 288, 843, 311)),
        ("report-2", "NOW ACHIEVED GREEN STATUS.", (383, 311, 658, 330)),
    ):
        observed = text(image, region, blue, ocr)
        if observed != expected:
            raise VisionError(f"Original Trance promotion expected {expected}, read {observed}")
        items.append(element(name, "text", observed, bounds(image, region, {blue}), "glyph-pixels",
                             "title-panel" if name == "caption" else "message"))
    if setup.contrasted(ocr, image, (490, 422, 532, 442), dark=True) != "OK":
        raise VisionError("Original Trance promotion OK control is missing")
    groups = (
        ("dialog", "dialog", "Security Chief", (168, 250, 856, 548), {(73, 108, 61)}, None),
        ("title-panel", "panel", "Title panel", (174, 258, 850, 285), {(49, 78, 44)}, "dialog"),
        ("message", "panel", "Promotion message", (381, 285, 850, 337), {(35, 59, 34)}, "dialog"),
        ("illustration", "image", None, (175, 285, 381, 410), {(30, 53, 30)}, "dialog"),
        ("ok", "button", "OK", (175, 417, 853, 451), spatial.CONTROL_FILL, "dialog"),
        ("ok-label", "text", "OK", (498, 424, 523, 440), {(0, 0, 0)}, "ok"),
        ("unit-pane", "panel", "Unit pane", (4, 568, 138, 763), {hud.GREEN_OUTLINE}, None),
    )
    for name, role, label, region, colors, parent in groups:
        measure = {"panel": "painted-frame", "dialog": "visible-painted-outline",
                   "image": "painted-illustration-frame", "button": "painted-control", "text": "glyph-pixels"}[role]
        items.append(element(name, role, label, bounds(image, region, colors), measure, parent))
    for name, label, region in (
        ("unit-name", "Trance Scout Infantry", (23, 637, 114, 669)),
        ("unit-morale", "Green", (13, 681, 61, 697)),
        ("unit-damage", "Damaged 90%", (13, 723, 104, 739)),
    ):
        ink = {(116, 156, 56), (255, 0, 0)} if name == "unit-damage" else {(116, 156, 56)}
        items.append(element(name, "text", label, bounds(image, region, ink), "glyph-pixels", "unit-pane"))
    return layout(image, items)


def milestone_layout(image, vision, phase):
    notice = combat.notice_geometry(vision, image, phase)
    control = notice["control"]
    items = [element("dialog-control", "button", control["label"], control["bounds"], "painted-control")]
    if phase == "milestone":
        items.append(element("caption", "text", notice["title"], notice["title_bounds"], "glyph-pixels"))
    return layout(image, items)


def follow_turn(driver, vision, directory, config):
    driver.click(*config["end_turn"])
    pointer.move(driver, [20, 20])
    frame = directory / "end-turn-pending.png"
    notices = []
    previous = None
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        with vision.Image.open(frame) as source:
            image = source.convert("RGB")
        if original.base.dismiss_research(driver, vision, image):
            previous = None
            continue
        raw = original.native(driver)
        if raw["turn"] == 1 and config["defender_prototype"] == AUTHORED_SLOT:
            phase = ("promotion", "milestone", "gallery")[len(notices)] if len(notices) < 3 else None
            try:
                if phase == "promotion":
                    observed = promotion_layout(image, vision)
                    click = [510, 432]
                elif phase in ("milestone", "gallery"):
                    observed = milestone_layout(image, vision, phase)
                    click = [925, 759]
                else:
                    observed = None
            except VisionError:
                observed = None
            if observed is not None:
                turn = psi.snapshot(driver, raw, config["fixture"])
                defender, = [unit for unit in turn["units"] if unit["prototype_id"] == AUTHORED_SLOT]
                (directory / f"{phase}.png").write_bytes(frame.read_bytes())
                notices.append({"phase": phase, "world": raw, "defender_morale": defender["native_morale"],
                                "locations": observed, "dismiss": click})
                driver.click(*click)
                pointer.move(driver, [20, 20])
                continue
        if raw["turn"] > 2:
            raise ProtocolError("Original Trance encounter advanced past its next-year checkpoint")
        if raw["turn"] == 2:
            if raw == previous:
                if config["defender_prototype"] == AUTHORED_SLOT and not notices:
                    raise ProtocolError("Original Trance promotion was not observed")
                return raw, notices
            previous = raw
        time.sleep(.4)
    raise ProtocolError(f"Original Trance encounter failed to settle after {[row['phase'] for row in notices]}: {frame}")


def capture(args, case, directory):
    config = case["input"]
    fixture = config["fixture"]
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = TranceDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture)
        original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening_raw = original.native(driver)
        trace, committed = author(driver, vision, directory, config["workshop_controls"])
        map_raw = original.stable(driver, vision, directory / "done.png", 30, 1)
        if map_raw != opening_raw or design_state(driver, False)[0] != [committed]:
            raise ProtocolError("Original Workshop did not persist its design while preserving the all-player world")
        original.timing.hold_units(driver)
        opening.wait_turn_complete(driver, vision, directory / "held.png")
        held_raw = original.stable(driver, vision, directory / "held-stable.png", 30, 1)
        raw, slot = psi.stage_encounter(driver, held_raw, fixture)
        raw = apply_defender_prototype(driver, raw, committed, config["defender_prototype"])
        before = map_point(driver, vision, directory / "prepared-map.png", raw, fixture)
        driver.arm_after_hold(slot)
        if config["end_turn"] != [890, 584]:
            raise ProtocolError("Original Trance requires the verified ordinary end turn control")
        resolved, notices = follow_turn(driver, vision, directory, config)
        opening.wait_turn_complete(driver, vision, directory / "resolved-map.png")
        after = map_point(driver, vision, directory / "resolved-map.png", resolved, fixture)
        events = driver.finish()
        calculations = [event for event in events if event["kind"] == "battle-compute-return"
                        and event["attacker"].get("owner") == 2 and event["attacker"].get("prototype_id") == 8
                        and event["defender"].get("slot") == 0]
        if not calculations or any(row["defender"]["prototype_id"] != config["defender_prototype"] for row in calculations):
            raise ProtocolError("Original Hive did not evaluate the declared defender prototype")
        output = {"opening_world": opening_raw, "workshop": trace, "committed_design": committed,
                  "held_world": held_raw, "prepared": before, "notices": notices, "resolved": after, "events": events}
        (directory / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
        metadata = dict(driver.metadata, **sources, contract=case["algorithm"], ocr_version=vision.vision.version,
                        ocr_model_sha256=vision.vision.model_sha256, adapter_sha256=fingerprint())
        return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("Undeclared original Workshop Trance request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results = []
    reference = None
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Trance duel runtime differs across fresh cases")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Trance inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Trance trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
