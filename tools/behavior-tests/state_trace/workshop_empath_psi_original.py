#!/usr/bin/env python3
"""Record original Workshop Empath Song and a matched player-initiated psi battle."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json
from protocol import ProtocolError, load_request, probe_request, write_response
from state_trace import ai_hive_psi_attack_original as psi, ai_hive_psi_presentation_original as presentation
from state_trace import ai_production_original as units, ai_rival_attack_original as combat
from state_trace import ai_rival_pods_original as pods, original, workshop_trance_psi_original as trance
from state_trace import world_locations_original as locations
from ui import live_combat_original as live, map_hud_locations_original as hud
from ui import unit_orders_original as keys, workshop_police_chassis_eligibility_original as eligibility
from ui import workshop_research_auto_design_original as research, workshop_tooltips_original as pointer
from ui import workshop_trace_original as stock
from ui.save_load_locations_original import bounds, element, text
from ui.vision import VisionError


DIRECTORY = Path(__file__).resolve().parent
CASES = DIRECTORY / "cases/design-workshop-empath-psi.json"
WINDOWS_HELPER = DIRECTORY / "workshop_empath_psi_win.py"
DOCUMENT = DIRECTORY / "design-workshop-empath-psi.md"
DESIGN = 64
EMPATH = 2048
NAME = "Empath Scout Infantry"
RECIPE = (0, 0, 0, 1)
STACK_LINKS = 48


class EmpathDriver(psi.PsiDriver):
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
    digest = hashlib.sha256(trance.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, DOCUMENT, WINDOWS_HELPER, Path(live.__file__)):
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
    if data.count(marker) != 1 or fixture["gaian_added_technology"] != "CentEmp":
        raise ProtocolError("Original Empath probe requires the declared Gaian technology source")
    changed = data.replace(marker, b"TECH, Ecology, TECH, CentEmp, SOCIAL,")
    gaia.write_bytes(changed)
    return {"map_sha256": hashlib.sha256(map_data).hexdigest(), "hive_source_sha256": hive,
            "gaian_original_sha256": hashlib.sha256(data).hexdigest(),
            "gaian_fixture_sha256": hashlib.sha256(changed).hexdigest()}


def author(driver, vision, directory, controls):
    trace = []
    phases = ("open-workshop", "open-ability-picker", "focus-empath", "choose-empath", "apply-design", "done")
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
            if phase in ("open-ability-picker", "focus-empath"):
                items = eligibility.ability_picker(image, vision.vision)
                rows = [item for item in items if item["role"] == "option"]
                if ([row["label"] for row in rows] != ["NO SPECIAL ABILITY", "EMPATH SONG: +50% ATTACK VS. PSI"]
                        or [row["row"] for row in rows if row["selected"]] != [int(phase == "focus-empath")]):
                    raise VisionError("Original Empath picker rows or focus have not settled")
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
            expected = EMPATH if phase in ("choose-empath", "apply-design") else 0
            if ((draft["slot"], draft["ability_flags"]) != (DESIGN, expected)
                    or tuple(draft[key] for key in trance.COMPONENTS) != RECIPE
                    or len(designs) != int(phase == "apply-design")):
                raise VisionError("Original Empath draft or roster has not settled")
            return {"action": phase, "draft": draft, "designs": designs, "render": render,
                    "locations": trance.layout(image, items)}

        trace.append(vision.wait(driver, observe, frame, 25))
    committed, = trace[-1]["designs"]
    if (committed["slot"], committed["name"], committed["ability_flags"],
            tuple(committed[key] for key in trance.COMPONENTS)) != (DESIGN, NAME, EMPATH, RECIPE):
        raise ProtocolError("Original Workshop did not create the verified Empath infantry")
    return trace, committed


def prepare_encounter(driver, raw, fixture, attacker_design, committed):
    expected = deepcopy(raw)
    attacker, = [row for row in expected["units"] if row["owner"] == 1]
    worm, = [row for row in expected["units"] if (row["owner"], row["prototype_id"]) == (2, 8)]
    target = fixture["defender_tile"]
    if (raw["turn"] != 1 or len(raw["units"]) != 8 or len(raw["bases"]) != 7
            or (attacker["runtime_id"], attacker["prototype_id"], attacker["damage"], attacker["order_code"]) != (0, 2, 0, 0)
            or [attacker["x"], attacker["y"]] != fixture["attacker_tile"]
            or target != [attacker["x"] + 1, attacker["y"] + 1]
            or (worm["runtime_id"], worm["x"], worm["y"], worm["damage"]) != (2, 1, 3, 0)
            or any([row["x"], row["y"]] == target for row in raw["units"] + raw["bases"])
            or fixture["defender_damage"] != 0 or attacker_design not in (2, committed["slot"])):
        raise ProtocolError("Original Empath probe requires its declared unoccupied adjacent tile and starting units")

    memory = original.NativeMemory(driver)
    try:
        process = Path(memory.file.name).parent
        pid = int(process.name)
        base = memory.image_word(locations.MAP_TILE_POINTER)

        def tile(x, y):
            return base + locations.MAP_RECORD_BYTES * (y * (raw["map"]["width"] // 2) + x // 2)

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
                    raise ProtocolError("Original Empath fixture could not suspend the original process")

                def write(address, value):
                    if (os.pwrite(writable.fileno(), value, address) != len(value)
                            or memory.read(address, len(value)) != value):
                        raise ProtocolError("Original Empath fixture write differs on readback")

                start, destination = tile(worm["x"], worm["y"]), tile(*target)
                cell = memory.read(destination, locations.MAP_RECORD_BYTES)
                flags = struct.unpack_from("<I", cell, 8)[0]
                colocated = [row for row in raw["units"] if [row["x"], row["y"]] == [worm["x"], worm["y"]]]
                if (flags & 3 or not cell[4] & 2 or cell[0] >> 5 != 3
                        or not memory.word(start + 8) & locations.VEHICLE_PRESENT
                        or {(row["owner"], row["prototype_id"]) for row in colocated} != {(2, 2), (2, 8)}):
                    raise ProtocolError("Original Empath encounter requires visible arid land and the Hive source stack")
                scout, = [row for row in colocated if row["prototype_id"] == 2]
                slots = [scout["runtime_id"], worm["runtime_id"]]
                records = [memory.address(units.UNIT_TABLE + units.UNIT_STRIDE * slot) for slot in slots]
                links = [struct.unpack("<hh", memory.read(address + STACK_LINKS, 4)) for address in records]
                if not ((links[0], links[1]) == ((slots[1], -1), (-1, slots[0]))
                        or (links[0], links[1]) == ((-1, slots[1]), (slots[0], -1))):
                    raise ProtocolError("Original Empath encounter source does not have reciprocal two-unit stack links")
                for address in records:
                    write(address + STACK_LINKS, struct.pack("<hh", -1, -1))
                write(destination + 8, struct.pack("<I", flags | locations.VEHICLE_PRESENT))
                write(destination + 2, bytes([(cell[2] & 0xF0) | worm["owner"]]))
                write(records[1], struct.pack("<hh", *target))
                worm.update(x=target[0], y=target[1])
                relationships = combat.relations(memory)
                for owner, peer in ((1, 2), (2, 1)):
                    relationships[owner, peer] |= fixture["added_relationship_flags"]
                    write(combat.relation_address(memory, owner, peer), struct.pack("<I", relationships[owner, peer]))
                if combat.relations(memory) != relationships:
                    raise ProtocolError("Original Empath fixture changed another directed relationship")
                if attacker_design != 2:
                    address = memory.address(units.UNIT_TABLE + 10)
                    if memory.read(address, 2) != struct.pack("<h", attacker["prototype_id"]):
                        raise ProtocolError("Original Empath fixture starting design did not read back")
                    write(address, struct.pack("<h", attacker_design))
                    attacker.update(prototype_id=attacker_design, prototype_name=committed["name"])
            finally:
                os.kill(pid, signal.SIGCONT)
    finally:
        memory.close()
    actual = original.native(driver)
    if actual != expected:
        raise ProtocolError("Original Empath staging changed undeclared all-player fields")
    return actual, [{"slot": slot, "before": list(link), "after": [-1, -1]}
                    for slot, link in zip(slots, links, strict=True)]


def preferences(driver, vision, frame):
    keys.raw_key(driver, "ctrl+o")
    vision.wait(driver, lambda image: vision.require_text(image, (440, 210, 715, 231),
                                                           "CONFIRM ODDS BEFORE ATTACKING"), frame, 35)
    with vision.Image.open(frame) as source:
        selected = vision.preference(source.convert("RGB"), 220)
    if not selected:
        driver.click(427, 220)

    def confirm(image):
        if not vision.preference(image.convert("RGB"), 220):
            raise VisionError("Original confirm-odds preference has not settled")
        return True

    vision.wait(driver, confirm, frame, 25)
    driver.click(302, 496)
    pointer.move(driver, [20, 20])


def state_point(driver, raw, fixture):
    state = psi.snapshot(driver, raw, fixture)
    return {"world": raw, "encounter": state["encounter"],
            "map_ui": presentation.native_presentation(driver),
            "unit_morale": [{"runtime_id": unit["native_slot"], "value": unit["native_morale"]}
                            for unit in state["units"]]}


def promotion(vision, image):
    ocr = vision.vision
    blue = (92, 124, 188)
    regions = ((399, 260, 621, 281), (383, 288, 843, 311), (383, 311, 843, 332))
    labels = [text(image, region, blue, ocr) for region in regions]
    if labels[0] != "SECURITY CHIEF" or "ACHIEVED GREEN STATUS" not in labels[2]:
        raise VisionError("Original Empath encounter promotion is not visible")
    items = [
        element("dialog", "dialog", "Security Chief", bounds(image, (168, 250, 856, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        element("illustration", "image", None, bounds(image, (175, 285, 381, 410), {(30, 53, 30)}),
                "painted-illustration-frame", "dialog"),
    ]
    for (name, region, label) in zip(("caption", "report-1", "report-2"), regions, labels, strict=True):
        items.append(element(name, "text", label, bounds(image, region, {blue}), "glyph-pixels", "dialog"))
    button = setup_label(vision, image, (490, 422, 532, 442))
    if button != "OK":
        raise VisionError("Original Empath encounter promotion OK is not visible")
    items.append(element("ok", "button", button, bounds(image, (175, 417, 853, 451), live.spatial.CONTROL_FILL),
                         "painted-control", "dialog"))
    return trance.layout(image, items)


def setup_label(vision, image, region):
    return live.setup.contrasted(vision.vision, image, region, dark=True)


def resolved_view(vision, image):
    result = []
    for name, expected, scope, ink in (
        ("turn-complete", "TURN COMPLETE", (833, 574, 977, 591), hud.ORANGE_TEXT),
        ("mission-year", "MISSION YEAR 2101", (784, 726, 900, 741), hud.TEAL_TEXT),
        ("tile-coordinates", None, (185, 676, 236, 696), hud.GREEN_TEXT),
    ):
        label = text(image, scope, ink, vision.vision, compact=name == "tile-coordinates")
        if expected is not None and label != expected:
            raise VisionError(f"Original Empath encounter map expected {expected}, read {label}")
        result.append(element(name, "text", label, bounds(image, scope, {ink}), "glyph-pixels"))
    return trance.layout(image, result)


def odds_dialog(vision, source):
    image = source.convert("RGB")
    ocr = vision.vision
    blue, highlight = (92, 124, 188), (132, 192, 200)
    header, opening, body = (396, 260, 625, 282), (387, 289, 840, 311), (387, 311, 842, 331)
    caption = text(image, header, blue, ocr)
    introduction = text(image, opening, blue, ocr)
    question = text(image, body, blue, ocr)
    ratio = re.fullmatch(r"(\d+) TO (\d+):?", text(image, body, highlight, ocr))
    if (caption != "SECURITY CHIEF" or not introduction.startswith("OUR FORCES ARE READY")
            or not question.startswith("ODDS ARE") or not question.endswith("THEM TO PROCEED?") or ratio is None):
        raise VisionError("Original Empath attack odds are not fully visible")
    odds = [int(value) for value in ratio.groups()]
    entries, selected, controls = live.read_choices(vision, image, (430, 452), 480)
    if entries[0] != "NO. CALL OFF THE ATTACK." or not entries[1].endswith("PROCEED AS ORDERED."):
        raise VisionError("Original Empath combat options are not fully visible")
    entries[1] = "YES. PROCEED AS ORDERED."
    items = [
        element("dialog", "dialog", caption, bounds(image, (168, 250, 856, 548), {(73, 108, 61)}),
                "visible-painted-outline"),
        element("caption", "text", caption, bounds(image, header, {blue}), "glyph-pixels", "dialog"),
        element("introduction", "text", introduction, bounds(image, opening, {blue}), "glyph-pixels", "dialog"),
        element("odds", "text", f"ODDS ARE {odds[0]} TO {odds[1]}: SHALL I ORDER THEM TO PROCEED?",
                bounds(image, body, {blue, highlight}), "glyph-pixels", "dialog"),
        element("odds-quote", "text", f"{odds[0]} TO {odds[1]}", bounds(image, body, {highlight}),
                "highlighted-glyph-pixels", "odds"),
        element("illustration", "image", "Attack illustration",
                bounds(image, (177, 286, 379, 409), {(30, 53, 30)}), "painted-frame", "dialog"),
    ]
    items.extend(dict(control, parent="dialog", label=entries[index] if index < 2 else "OK")
                 for index, control in enumerate(controls))
    return {"odds": odds, "entries": entries, "selected": selected, "locations": trance.layout(image, items)}


def battle(driver, vision, directory, config):
    fixture, key = config["fixture"], config["attack_key"]
    trace = []

    def checkpoint(phase, **data):
        trace.append({"phase": phase, **state_point(driver, original.native(driver), fixture), **data})

    keys.raw_key(driver, key)
    spotted = vision.wait(driver, lambda image: live.read_spotted(vision, image), directory / "spotted.png", 25)
    checkpoint("enemy-spotted", **spotted)
    keys.raw_key(driver, key)
    quote = vision.wait(driver, lambda image: odds_dialog(vision, image), directory / "odds.png", 35)
    if quote["selected"] != 0:
        raise ProtocolError("Original Empath encounter lacks the actual default cancellation choice")
    checkpoint("odds", **quote)
    keys.raw_key(driver, "Down")

    def proceed(image):
        result = odds_dialog(vision, image)
        if result["selected"] != 1 or result["odds"] != quote["odds"]:
            raise VisionError("Original Empath encounter Proceed selection has not settled")
        return result

    selected = vision.wait(driver, proceed, directory / "proceed.png", 25)
    checkpoint("proceed-selected", **selected)
    keys.raw_key(driver, "Return")
    frame = directory / "pending.png"
    deadline = time.monotonic() + 75
    previous = None
    done = set()
    while time.monotonic() < deadline and driver.process.poll() is None:
        driver.snapshot(frame)
        with vision.Image.open(frame) as source:
            image = source.convert("RGB")
        phases = (
            ("promotion", lambda: promotion(vision, image), [510, 432]),
            ("milestone", lambda: trance.milestone_layout(image, vision, "milestone"), [925, 759]),
            ("gallery", lambda: trance.milestone_layout(image, vision, "gallery"), [925, 759]),
            ("incoming-call", lambda: live.read_incoming_call(vision, image)["locations"], None),
        )
        for phase, reader, click in phases:
            if phase in done:
                continue
            try:
                observed = reader()
            except VisionError:
                continue
            (directory / f"{phase}.png").write_bytes(frame.read_bytes())
            checkpoint(phase, locations=observed, dismiss=click)
            if click:
                driver.click(*click)
            else:
                keys.raw_key(driver, "Down")
                keys.raw_key(driver, "Return")
            pointer.move(driver, [20, 20])
            done.add(phase)
            break
        else:
            raw = original.native(driver)
            if len(raw["units"]) == 7 and raw == previous:
                try:
                    layout = resolved_view(vision, image)
                except VisionError:
                    continue
                checkpoint("resolved", locations=layout)
                return trace
            previous = raw
        time.sleep(.3)
    raise ProtocolError(f"Original Empath encounter failed to finish after {[row['phase'] for row in trace]}: {frame}")


def capture(args, case, directory):
    config = case["input"]
    fixture = config["fixture"]
    with ExitStack() as close:
        observer = original.base.FactionVision()
        close.callback(observer.vision.close)
        vision = pods.ColonyVision()
        close.callback(vision.vision.close)
        driver = EmpathDriver(args.assets, args.wine, directory)
        close.callback(driver.close)
        sources = source_fixture(driver.work / "game", fixture)
        original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        opening = original.native(driver)
        workshop, committed = author(driver, vision, directory, config["workshop_controls"])
        raw = original.stable(driver, vision, directory / "done.png", 25, 1)
        if raw != opening or trance.design_state(driver, False)[0] != [committed]:
            raise ProtocolError("Workshop did not preserve the native original world or persist Empath")
        preferences(driver, vision, directory / "odds-preference.png")
        raw, stack_links = prepare_encounter(driver, raw, fixture, config["attacker_prototype"], committed)
        original.seed_control(driver, fixture["seed_before_encounter"])
        staged = state_point(driver, raw, fixture)
        driver.arm_after_hold(0)
        combat_trace = battle(driver, vision, directory, config)
        events = driver.finish()
        calculations = [row for row in events if row["kind"] == "battle-compute-return"
                        and row["attacker"].get("slot") == 0 and row["defender"].get("prototype_id") == 8]
        if (not calculations or any(row["attacker"]["prototype_id"] != config["attacker_prototype"]
                or (row["defender"]["x"], row["defender"]["y"]) != tuple(fixture["defender_tile"]) for row in calculations)
                or any(row["kind"] == "battle-compute-return" and row["attacker"].get("slot") == 0
                       and row["defender"].get("prototype_id") != 8 for row in events)):
            raise ProtocolError("Original Empath calculation did not bind the declared original attacker and Worm")
        output = {"opening_world": opening, "workshop": workshop, "committed_design": committed, "staged": staged,
                  "combat": combat_trace, "events": events, "fixture_stack_links": stack_links}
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
        raise ProtocolError("Undeclared original Workshop Empath request")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    results = []
    reference = None
    for case in request["cases"]:
        directory = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        metadata, output = capture(args, case, directory)
        if reference is not None and reference != metadata:
            raise ProtocolError("Original Empath runtime differs across independent encounters")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if initial != fingerprint():
        raise ProtocolError("Original Empath inputs changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProtocolError, ValueError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop Empath trace failed: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
