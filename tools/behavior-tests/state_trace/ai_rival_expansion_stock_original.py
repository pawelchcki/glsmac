#!/usr/bin/env python3
"""Observe settled AI production and expansion through MY2132 on the stock arid fixture."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_opening_original as opening, ai_production_original as production, original
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError, consensus


CASES = Path(__file__).with_name("cases") / "ai-rival-expansion-stock.json"
PROFILE = "ai-rival-expansion-stock-v1"
BASE_NAME_OFFSET = 19


def fingerprint():
    digest = hashlib.sha256(opening.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, Path(production.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class ColonyVision(original.transport.base.ContextVision):
    def __init__(self):
        super().__init__()
        self.monuments_open = False

    def monuments_button(self, image):
        crop = image.convert("RGB").crop((890, 751, 961, 765))
        mask = self.Image.new("L", crop.size, 255)
        mask.putdata([0 if pixel == (0, 0, 0) else 255 for pixel in crop.getdata()])
        mask = self.vision.ImageOps.expand(mask, 8, 255)
        readings = [self.vision.text(mask.resize((mask.width * scale, mask.height * scale),
                                                self.Image.Resampling.LANCZOS))
                    for scale in (3, 4, 5)]
        return consensus(readings)

    def close_known_prompt(self, driver, image):
        try:
            self.require_text(image, (175, 257, 846, 286), "SECRETS OF THE HUMAN BRAIN")
        except VisionError:
            pass
        else:
            driver.click(510, 352)
            return True
        try:
            if self.monuments_open and self.monuments_button(image) == "CLOSE":
                driver.click(920, 758)
                self.monuments_open = False
                return True
            self.require_text(image, (253, 126, 772, 142), "GAIAN SCIENTISTS DISCOVER BIOGENETICS")
            if self.monuments_button(image) != "BACK":
                raise VisionError("original Monuments Back label unavailable")
        except VisionError:
            pass
        else:
            driver.click(920, 758)
            self.monuments_open = True
            return True
        try:
            self.require_text(image, (275, 94, 753, 126), "OUR RESEARCHERS HAVE MADE A BREAKTHROUGH")
        except VisionError:
            return original.base.dismiss_research(driver, self, image)
        original.base.raw_key(driver, "Escape")
        time.sleep(.45)
        return True


def prepare_round(driver, vision, directory, label):
    frame = directory / f"{label}-prepare.png"
    for _ in range(10):
        driver.snapshot(frame)
        with vision.Image.open(frame) as image:
            if not vision.close_known_prompt(driver, image):
                return
        time.sleep(.45)
    raise ProtocolError(f"original AI expansion prompts did not clear before {label}")


def advance_round(driver, vision, directory, label, turn):
    prepare_round(driver, vision, directory, label)
    original.timing.hold_units(driver)
    opening.wait_turn_complete(driver, vision, directory / f"{label}-before.png")
    driver.click(890, 584)
    frame = directory / f"{label}.png"
    previous = None
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        driver.snapshot(frame)
        with vision.Image.open(frame) as image:
            if vision.close_known_prompt(driver, image):
                previous = None
                continue
        raw = original.native(driver)
        if raw["turn"] > turn:
            raise ProtocolError("original advanced past the AI colony checkpoint")
        if raw["turn"] == turn:
            if raw == previous:
                return raw
            previous = raw
        time.sleep(.4)
    raise ProtocolError(f"original AI expansion checkpoint did not settle: {frame}")


def colony_state(driver, raw):
    players = raw["players"]
    if ({player["id"]: player["faction_filename"] for player in players if player["alive"]} != opening.ROSTER
            or [player["id"] for player in players if player["is_human"]] != [1]):
        raise ProtocolError("original AI expansion trace requires all seven declared factions")
    state = {"turn": raw["turn"], "map": raw["map"], "players": [], "research": {},
             "units": [], "bases": []}
    for player in players:
        owner = f"player:{player['id']}"
        state["players"].append({"id": owner, "faction": player["faction_filename"],
                                 "is_human": player["is_human"]})
        state["research"][owner] = {"owned_tech_ids": player["owned_tech_ids"],
                                    "target_id": player["research_target"],
                                    "accumulated": player["research_accumulated"]}

    bases_by_slot = {}
    memory = original.NativeMemory(driver)
    try:
        for city in raw["bases"]:
            slot, project_id = city["runtime_id"], city["project_id"]
            owner, x, y = city["owner"], city["x"], city["y"]
            address = production.BASE_TABLE + slot * production.BASE_STRIDE + BASE_NAME_OFFSET
            base = {
                "id": f"base:player:{owner}:{x}:{y}:0", "native_slot": slot, "owner": f"player:{owner}",
                "x": x, "y": y, "name": memory.text(memory.address(address)),
                "population": city["population"],
                "project": {"id": project_id, "name": opening.project_name(memory, project_id)},
                "resources": {"minerals": city["raw_minerals"], "nutrients": city["raw_nutrients"]},
                "jobs": {"workers": city["workers"], "specialist_codes": city["doctor_codes"]},
                "worked_tile_mask": city["worked_mask"],
            }
            bases_by_slot[slot] = base
            state["bases"].append(base)
    finally:
        memory.close()

    production.read_home_bases(driver, raw["units"])
    for actor in raw["units"]:
        slot, home_slot = actor["runtime_id"], actor["home_base_id"]
        owner = f"player:{actor['owner']}"
        home = None
        if home_slot != -1:
            if home_slot not in bases_by_slot:
                raise ProtocolError("original AI expansion trace found an unrecognized native unit home field")
            home = bases_by_slot[home_slot]["id"]
        state["units"].append({
            "id": f"unit-slot:{slot}", "native_slot": slot, "owner": owner,
            "x": actor["x"], "y": actor["y"], "prototype_id": actor["prototype_id"],
            "prototype": original.token(actor["prototype_name"]), "home_base": home,
            "home_native_slot": home_slot,
            "order_code": actor["order_code"], "damage": actor["damage"],
            "movement_spent_thirds": actor["movement_spent"],
        })
    return state


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = ColonyVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        maps = driver.work / "game/maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        fixture = case["input"]["fixture"]
        raw = original.setup(driver, observer, vision, directory, fixture["reference_rng_seed"])
        turn = raw["turn"]
        declared = {point["after_action"]: point["id"] for point in case["input"]["checkpoints"]}
        actions = case["input"]["actions"]
        starting_bases = {(city["owner"], city["x"], city["y"]) for city in raw["bases"]}
        if len(starting_bases) != 7:
            raise ProtocolError("original AI expansion fixture requires seven initial bases")
        output = {"checkpoints": []}
        for action in actions:
            identifier = action["id"]
            if action["kind"] == "hold-human-and-end-turn":
                turn += 1
                raw = advance_round(driver, vision, directory, identifier, turn)
            current_bases = {(city["owner"], city["x"], city["y"]) for city in raw["bases"]}
            if current_bases != starting_bases or len(current_bases) != len(raw["bases"]):
                raise ProtocolError("original stock expansion trace changed the base inventory")
            state = colony_state(driver, raw)
            if identifier in declared:
                output["checkpoints"].append({"id": declared[identifier], "after_action": identifier, "state": state})
                (directory / "progress.json").write_text(json.dumps(output, indent=2) + "\n")
            (directory / f"{identifier}.native.json").write_text(json.dumps(raw, indent=2) + "\n")
        validate_reference_output(output, case["input"])
        metadata = dict(driver.metadata, map_sha256=hashlib.sha256(map_data).hexdigest(),
                        ocr_version=vision.vision.version, ocr_model_sha256=vision.vision.model_sha256)
        return metadata, output
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    cases = load_request()["cases"]
    if cases != read_json(CASES)["cases"]:
        raise ProtocolError("undeclared original AI expansion trace input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ai-rival-expansion-stock-", dir=args.artifacts))
    case, = cases
    directory = work / case["id"]
    directory.mkdir()
    metadata, output = capture(case, args, directory)
    if fingerprint() != initial:
        raise ProtocolError("original AI expansion recorder changed during execution")
    write_response(dict(metadata, contract=ALGORITHM, profile=PROFILE, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"original AI expansion capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
