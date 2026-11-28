#!/usr/bin/env python3
"""Observe natural AI movement, new units and research through MY2109."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from protocol import ProtocolError, load_request, write_response
from state_trace import ai_opening_original as opening, ai_production_original as production, original
from state_trace.run import read_json
from state_trace.schema import ALGORITHM, validate_reference_output
from ui.vision import VisionError


CASES = Path(__file__).with_name("cases") / "ai-later-opening-turns.json"
PROFILE = "ai-later-opening-turns-v1"


def fingerprint():
    digest = hashlib.sha256(opening.fingerprint().encode("ascii"))
    for path in (Path(__file__), CASES, Path(production.__file__)):
        digest.update(path.read_bytes())
    return digest.hexdigest()


class AdditiveOpeningIdentity(original.Identity):
    def observe(self, driver, raw, previous):
        production.read_home_bases(driver, raw["units"])
        slots = {unit["runtime_id"] for unit in raw["units"]}
        if not self.units.keys() <= slots:
            raise ProtocolError("original later opening lost a tracked unit record")
        if {base["runtime_id"] for base in raw["bases"]} != set(self.bases):
            raise ProtocolError("original later opening changed the base inventory")
        if previous is not None and raw["turn"] != previous["turn"] + 1:
            raise ProtocolError("original later opening skipped a native round")
        for unit in raw["units"]:
            slot = unit["runtime_id"]
            if slot in self.units:
                continue
            if previous is None or slot != len(self.units):
                raise ProtocolError("original later opening encountered a non-additive unit birth")
            self.add_produced_unit(unit, raw, previous)

        state = opening.opening_state(driver, raw, self)
        for unit, native in zip(state["units"], raw["units"], strict=True):
            home = native["home_base_id"]
            if home == -1:
                unit["home_base"] = None
            elif home in self.bases and self.bases[home][1] == native["owner"]:
                unit["home_base"] = self.bases[home][0]
            else:
                raise ProtocolError("original later opening read an invalid unit home base")
        return state

    def add_produced_unit(self, unit, raw, previous):
        slot, owner = unit["runtime_id"], unit["owner"]
        home, design = unit["home_base_id"], unit["prototype_id"]
        if home not in self.bases or self.bases[home][1] != owner:
            raise ProtocolError("original opening birth has no independently identified home base")
        previous_base, = [base for base in previous["bases"] if base["runtime_id"] == home]
        current_base, = [base for base in raw["bases"] if base["runtime_id"] == home]
        if previous_base["project_id"] != design or current_base["raw_minerals"] >= previous_base["raw_minerals"]:
            raise ProtocolError("original opening birth cannot be linked to preceding home-base production")
        prototype = original.token(unit["prototype_name"])
        name = f"unit:player:{owner}:{prototype}:production:{raw['turn']}:{slot}"
        self.units[slot] = (name, owner, design)


def capture(case, args, directory):
    observer = original.base.FactionVision()
    vision = original.transport.base.ContextVision()
    driver = None
    try:
        driver = original.transport.base.ContextDriver(args.assets, args.wine, directory)
        maps = driver.work / "game/maps"
        for candidate in maps.iterdir():
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        map_data = original.base.arid_map()
        (maps / "PLANET.MP").write_bytes(map_data)
        first = original.setup(driver, observer, vision, directory, case["input"]["fixture"]["reference_rng_seed"])
        identities = AdditiveOpeningIdentity(first)
        turn = first["turn"]
        previous = None
        output = {"checkpoints": []}
        for action in case["input"]["actions"]:
            identifier = action["id"]
            if action["kind"] == "hold-human-and-end-turn":
                original.timing.hold_units(driver)
                turn += 1
                opening.next_turn(driver, vision, directory, identifier, turn)
            frame = directory / f"{identifier}.png"
            raw = original.stable(driver, vision, frame, 45, turn)
            state = identities.observe(driver, raw, previous)
            (directory / f"{identifier}.native.json").write_text(json.dumps(raw, indent=2) + "\n")
            previous = raw
            output["checkpoints"].append({"id": identifier, "after_action": identifier, "state": state})
            (directory / "progress.json").write_text(json.dumps(output, indent=2) + "\n")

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
        raise ProtocolError("undeclared original later opening AI trace input")
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ai-opening-", dir=args.artifacts))
    case, = cases
    directory = work / case["id"]
    directory.mkdir()
    print(f"Original later opening artifacts: {directory}", file=sys.stderr, flush=True)
    metadata, output = capture(case, args, directory)
    if fingerprint() != initial:
        raise ProtocolError("original later opening recorder changed during execution")
    write_response(dict(metadata, contract=ALGORITHM, profile=PROFILE, adapter_sha256=initial),
                   [{"id": case["id"], "status": "ok", "output": output}])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"original later opening AI capture failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
