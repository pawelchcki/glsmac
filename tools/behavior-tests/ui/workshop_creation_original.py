#!/usr/bin/env python3
"""Observe original Workshop creation using one private starting-tech override."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from protocol import ProtocolError, load_request, write_response
from ui import workshop_creation_contract as contract
from ui import workshop_trace_original as stock
from ui.startup_inventory_sources import technology_override
from ui.vision import VisionError


def fingerprint():
    digest = hashlib.sha256(stock.fingerprint().encode("ascii"))
    for source in (Path(__file__), Path(contract.__file__), Path(__file__).with_name("startup_inventory_sources.py")):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def apply_source_fixture(driver):
    files = [path for path in (driver.work / "game").iterdir() if path.name.lower() == "gaians.txt"]
    if len(files) != 1:
        raise ProtocolError("The original Gaian source file is missing or ambiguous")
    path, = files
    prior = path.read_bytes()
    override = contract.FIXTURE["starting_technology_override"]
    changed = technology_override(prior, "GAIANS", override["from"], override["to"])
    path.write_bytes(changed)
    return {
        "original_sha256": hashlib.sha256(prior).hexdigest(),
        "overridden_sha256": hashlib.sha256(changed).hexdigest(),
    }


def prototype_changes(initial, current):
    before = {record["slot"]: record for record in initial}
    after = {record["slot"]: record for record in current}
    return {
        "changed": [record for slot, record in after.items() if before.get(slot) != record],
        "removed_slots": sorted(before.keys() - after.keys()),
    }


def checkpoint(action, state, prototypes):
    return {
        "action": action,
        "modal_state": state["modal_state"],
        "draft": state["draft"],
        "render": state["render"],
        "prototype_changes": prototype_changes(prototypes, state["prototypes"]),
    }


def capture(driver, observer, vision, directory):
    stock.startup.setup(driver, observer, vision, directory, contract.FIXTURE["reference_rng_seed"])
    initial = stock.observe(driver, directory / "initial-map.png", 0, vision)
    world = initial["world"]
    human, = [player for player in world["players"] if player["is_human"]]
    if (human["id"], human["owned_tech_ids"]) != (1, [3]):
        raise ProtocolError(f"Original Gaian starting technology override was not observed: {human}")
    prototypes = initial["prototypes"]
    trace = [checkpoint("initial", initial, prototypes)]
    for index, (action, (control, modal)) in enumerate(contract.ACTIONS.items(), 1):
        if isinstance(control, str):
            stock.startup.base.raw_key(driver, control)
        else:
            driver.click(*control)
        state = stock.observe(driver, directory / f"checkpoint-{index}.png", modal, vision)
        if state["world"] != world:
            raise ProtocolError(f"All-faction state changed during Workshop creation action {action}")
        trace.append(checkpoint(action, state, prototypes))
        (directory / "trace-progress.json").write_text(json.dumps({"trace": trace}, indent=2) + "\n")
    output = {"world": world, "initial_prototypes": prototypes, "trace": trace}
    contract.validate_output(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    cases = load_request()["cases"]
    for case in cases:
        contract.validate_case(case)
    initial_fingerprint = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="creation-", dir=args.artifacts))
    print(f"Original Workshop creation artifacts: {root}", file=sys.stderr, flush=True)
    observer = stock.startup.base.FactionVision()
    vision = stock.startup.transport.base.ContextVision()
    driver = None
    try:
        driver = stock.startup.transport.base.ContextDriver(args.assets, args.wine, root)
        source = apply_source_fixture(driver)
        game_maps = driver.work / "game/maps"
        for candidate in game_maps.glob("*"):
            if candidate.is_file() and candidate.suffix.lower() == ".mp":
                candidate.unlink()
        terrain = stock.startup.base.arid_map()
        (game_maps / "PLANET.MP").write_bytes(terrain)
        rows = []
        for case in cases:
            directory = root / case["id"]
            directory.mkdir()
            output = capture(driver, observer, vision, directory)
            rows.append({"id": case["id"], "status": "ok", "output": output})
        if fingerprint() != initial_fingerprint:
            raise ProtocolError("Original Workshop creation recorder changed during recording")
        write_response(dict(
            driver.metadata,
            contract=contract.ALGORITHM,
            adapter_sha256=initial_fingerprint,
            map_sha256=hashlib.sha256(terrain).hexdigest(),
            fixture=contract.FIXTURE,
            gaian_source=source,
            ocr_version=vision.vision.version,
            ocr_model_sha256=vision.vision.model_sha256,
        ), rows)
    finally:
        if driver:
            driver.close()
        observer.vision.close()
        vision.vision.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ProtocolError, VisionError, subprocess.SubprocessError) as error:
        print(f"Original Workshop creation trace failed: {error}", file=sys.stderr)
        raise SystemExit(1)
