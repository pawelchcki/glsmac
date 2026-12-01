#!/usr/bin/env python3
"""Re-read the original Classic Dogpile unit home slot alongside the frozen legacy field."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare import read_json, validate_observations
from protocol import ProtocolError, canonical, load_request, probe_request, write_response
from ui import classic_dogpile_home_slots_contract as contract
from ui import classic_hotseat_dogpile_seeded_original as seeded
from ui import classic_hotseat_dogpile_world_original as legacy


HERE = Path(__file__).resolve().parent
CASES = HERE / "cases/classic-dogpile-home-slots.json"
WORLD = seeded.PRIOR
SEEDED = HERE / "observations/smac-gog-classic-hotseat-dogpile-seeded.json"
LEGACY_OFFSET = 12
HOME_OFFSET = 46
SPEEDER = ("Trained Chaos Speeder", 5, "spartan-objectives-closed")
GARRISON = ("ECM Plasma Garrison", 2, legacy.LATER_POINT)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint():
    paths = (Path(__file__), Path(contract.__file__), CASES, WORLD, SEEDED, legacy.CASES, seeded.CASES,
             legacy.PRIOR, Path(legacy.__file__), Path(seeded.__file__), Path(legacy.round_probe.__file__),
             seeded.HELPER)
    return hashlib.sha256(b"".join(path.read_bytes() for path in paths)).hexdigest()


def read_homes(driver, measured):
    with ExitStack() as close:
        memory = legacy.ClassicMemory(driver)
        close.callback(memory.close)
        rows = []
        for known in measured["units"]:
            slot = known["native_slot"]
            raw = memory.image(legacy.UNIT_TABLE + legacy.UNIT_STRIDE * slot, legacy.UNIT_STRIDE)
            identity = (*struct.unpack_from("<hh", raw), struct.unpack_from("<h", raw, 10)[0], raw[14])
            if identity != (known["x"], known["y"], known["prototype_id"], known["owner"]):
                raise ProtocolError("original Dogpile unit changed during the home-slot readback")
            old = struct.unpack_from("<h", raw, LEGACY_OFFSET)[0]
            home = struct.unpack_from("<h", raw, HOME_OFFSET)[0]
            if old != known["home_slot"]:
                raise ProtocolError("live original byte 12 did not match the legacy home field")
            rows.append({"unit_id": known["id"], "native_slot": slot, "legacy_byte_12": old, "home_slot": home,
                         "home_base": contract.resolve_home(measured["bases"], home)})
        if (memory.word(legacy.BASE_COUNT), memory.word(legacy.UNIT_COUNT)) != (len(measured["bases"]), len(rows)):
            raise ProtocolError("original Dogpile actor roster changed during the home-slot readback")
    return rows


class HomeReadback:
    def __init__(self, *args, home_checkpoints):
        super().__init__(*args)
        self.home_checkpoints = frozenset(home_checkpoints)
        self.home_rows = {}
        self.home_matches = {}

    def snapshot(self, location):
        super().snapshot(location)
        stage = location.stem
        if stage not in self.home_checkpoints:
            return
        observed = read_homes(self, self.worlds[stage])
        self.home_matches[stage] = observed == self.home_rows.get(stage)
        self.home_rows[stage] = observed


class WorldHomeDriver(HomeReadback, legacy.DogpileWorldDriver):
    pass


class SeededHomeDriver(HomeReadback, seeded.SeededDogpileDriver):
    pass


def source_cases(path, input_path):
    suite, record = read_json(input_path), read_json(path)
    observations = validate_observations(record, suite)
    indexes = {row["id"]: index for index, row in enumerate(record["observations"])}
    return {case["id"]: (indexes[case["id"]], case) for case in suite["cases"]}, observations


def make_correction(world, rows, stage, pointer):
    corrected = {**world, "units": [{**unit, "home_slot": row["home_slot"]}
                                    for unit, row in zip(world["units"], rows, strict=True)]}
    correction = {
        "id": stage,
        "legacy_state_pointer": pointer,
        "legacy_world_sha256": contract.state_digest(world),
        "corrected_world_sha256": contract.state_digest(corrected),
        "changed_units": sum(row["legacy_byte_12"] != row["home_slot"] for row in rows),
        "units": rows,
    }
    if contract.corrected_world(world, correction) != corrected:
        raise ProtocolError("original Dogpile correction did not reproduce the measured home slots")
    return correction, corrected


def painted_home(frame, ocr, world, selected):
    prototype, owner, stage = selected
    with ocr.Image.open(frame / f"{stage}.png") as screenshot:
        view = legacy.round_probe.selected_unit(screenshot.convert("RGB"), ocr, owner == 5)
    x, y = view["tile_xy"]
    unit, = [row for row in world["units"] if (row["owner"], row["name"], row["x"], row["y"]) ==
             (owner, prototype, x, y)]
    observed = contract.resolve_home(world["bases"], unit["home_slot"])
    if observed is None or observed["name"].upper() != view["home"]["label"]:
        raise ProtocolError("original Dogpile home slot did not resolve to the painted unit home")
    return {"checkpoint": stage, "unit_id": unit["id"], "world_tile": [x, y],
            "home_slot": unit["home_slot"], "painted_home": view["home"]}


def capture(args, folder, spec):
    world_cases, worlds = source_cases(WORLD, legacy.CASES)
    source = WORLD
    cases, observations = world_cases, worlds
    if "seed" in spec:
        source = SEEDED
        cases, observations = source_cases(SEEDED, seeded.CASES)
    source_id = spec["legacy_case"]
    source_index, source_case = cases[source_id]
    expected = observations[source_id]
    points = spec["checkpoints"]
    if points != [point["id"] for point in expected["checkpoints"]]:
        raise ProtocolError("home correction must cover the exact legacy checkpoint inventory")
    if spec.get("seed") != source_case["input"].get("seed"):
        raise ProtocolError("original Dogpile correction is bound to a different legacy seed")

    with ExitStack() as close:
        ocr = legacy.round_probe.MenuVision()
        close.callback(ocr.close)
        if "seed" in spec:
            options, = validate_observations(read_json(legacy.PRIOR), read_json(legacy.round_probe.CASES)).values()
            confirmation, = [row["locations"]["ok"]["bounds"] for row in options["trace"]
                             if row["id"] == seeded.CONFIRMATION]
            windows_python = Path(os.environ["SMAC_UI_WINDOWS_PYTHON_ROOT"]).resolve() / "pythonw.exe"
            driver = SeededHomeDriver(args.assets, args.wine, folder, windows_python, spec["seed"],
                                      confirmation, home_checkpoints=points)
            expected_prefix = worlds[source_case["input"]["prefix"]]
        else:
            driver = WorldHomeDriver(args.assets, args.wine, folder, home_checkpoints=points)
            expected_prefix = expected
        close.callback(driver.close)

        (_, world_case), = world_cases.values()
        original_world = legacy.capture(driver, ocr, folder, world_case["input"])
        if canonical(original_world) != canonical(expected_prefix):
            raise ProtocolError("fresh original Dogpile world differs from the complete frozen legacy world")
        if set(driver.home_matches) != set(points) or not all(driver.home_matches.values()):
            raise ProtocolError("original Dogpile home fields did not settle at the measured checkpoints")
        if "seed" in spec and driver.seed_readback != expected["seed_input_readback"]:
            raise ProtocolError("fresh original Dogpile seed did not match its frozen input readback")

        corrections, corrected = [], {}
        for idx, (stage, prior) in enumerate(zip(points, expected["checkpoints"], strict=True)):
            current = driver.worlds[stage]
            if canonical(current) != canonical(prior["state"]):
                raise ProtocolError(f"fresh original Dogpile re-read differs outside the correction at {stage}")
            pointer = f"/observations/{source_index}/output/checkpoints/{idx}/state"
            correction, result = make_correction(current, driver.home_rows[stage], stage, pointer)
            corrections.append(correction)
            corrected[stage] = result

        selected = GARRISON if "seed" in spec else SPEEDER
        visible = painted_home(folder, ocr, corrected[selected[2]], selected)
        output = {"legacy": {"file": source.relative_to(HERE).as_posix(), "case": source_id,
                             "observation_sha256": digest(source), "full_original_match": True},
                  "scenario_sha256": original_world["scenario_sha256"],
                  "native_unit_fields": {"legacy": LEGACY_OFFSET, "home_slot": HOME_OFFSET},
                  "checkpoints": corrections, "painted_home_match": visible}
        if "seed" in spec:
            output["seed_readback"] = driver.seed_readback
        metadata = dict(driver.metadata, ocr_version=ocr.version, ocr_model_sha256=ocr.model_sha256)

    (folder / "corrected-worlds.json").write_text(json.dumps(corrected, indent=2) + "\n")
    (folder / "home-correction.json").write_text(json.dumps(output, indent=2) + "\n")
    return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--wine", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(CASES)):
        raise ProtocolError("expected all declared original Classic Dogpile home cases")
    checksum = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    reference, results = None, []
    for case in request["cases"]:
        folder = Path(tempfile.mkdtemp(prefix=f"{case['id']}-", dir=args.artifacts))
        print(f"Private original Dogpile home capture: {folder}", file=sys.stderr, flush=True)
        metadata, output = capture(args, folder, case["input"])
        metadata.update(adapter_sha256=checksum, contract=case["algorithm"])
        if reference is not None and reference != metadata:
            raise ProtocolError("original Dogpile home captures used mismatched runtimes")
        reference = metadata
        results.append({"id": case["id"], "status": "ok", "output": output})
    if fingerprint() != checksum:
        raise ProtocolError("original Dogpile home recorder or frozen sources changed during capture")
    write_response(reference, results)


if __name__ == "__main__":
    main()
