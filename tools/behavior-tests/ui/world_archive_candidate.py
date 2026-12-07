"""Compare the candidate's archive boundaries with bounded original projections."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))
import fast


def observation(name):
    case = json.loads((DIRECTORY / f"cases/{name}.json").read_text())["cases"][0]
    path, = (DIRECTORY / "observations").glob(f"*-{name}.json")
    rows = json.loads(path.read_text())["observations"]
    return next(row["output"] for row in rows if row["id"] == case["id"])


def actor_projection(step):
    world = step["world"]
    factions = {1: "GAIANS", 5: "SPARTANS", 7: "PEACEKEEPERS"}
    cities = [[b["name"], factions[b["owner"]], b["x"], b["y"], b["population"], b["minerals"]]
              for b in world["bases"]]
    home = {b["slot"]: b["name"] for b in world["bases"]}
    units = [[u["prototype_name"], factions[u["owner"]], u["x"], u["y"], home[u["home_slot"]]]
             for u in world["units"]]
    return sorted(cities), sorted(units)


def compare_conquer(output, reader):
    actual = {}
    for line in output.splitlines():
        if "CONQUER_ARCHIVE " in line:
            key, cities, units, year, credits, moves = json.loads(line.split("CONQUER_ARCHIVE ", 1)[1])
            actual[key] = (sorted(cities), sorted(units), year, credits, moves)
    comparisons = [
        ("classic-save-overwrite", "declined-save-loaded", "decline"),
        ("classic-save-overwrite", "replaced-save-loaded", "replace"),
        ("classic-conquer-save-resume", "fresh-save-restored", "decline"),
        ("classic-map-viewport", "map-loaded", "decline"),
    ]
    if reader:
        comparisons += [
            ("classic-conquer-save-resume", "same-move-after-reload", "continued"),
            ("classic-map-viewport", "rover-moved", "continued"),
        ]
    for case, checkpoint, key in comparisons:
        row = next(item for item in observation(case)["trace"] if item["id"] == checkpoint)
        if actual[key][:2] != actor_projection(row):
            raise ValueError(f"{case}/{checkpoint} actor readback differs: {actual[key][:2]}")
        campaign = row["locations"].get("campaign")
        if campaign:
            year = int(campaign["year"]["label"].split()[-1])
            if actual[key][2:4] != (year, campaign["energy"]["amount"]):
                raise ValueError(f"{case}/{checkpoint} mission year or treasury differs")
            if key == "decline" and actual[key][4] != int(row["locations"]["moves"]["label"].split()[-1]):
                raise ValueError(f"{case}/{checkpoint} Rover movement differs")
    if set(actual) != {key for _, _, key in comparisons}:
        raise ValueError(f"Unexpected checkpoint coverage: {sorted(actual)}")
    return len(comparisons)


def compare_rotation(output):
    original = observation("classic-autosave-slots")
    expected = {}
    for step in original["trace"]:
        if step["id"] in {"auto-written", "second-autosave-written"}:
            years = [value for value in step["slot_years"] if value is not None]
            files = [Path(p).name for p in step["saved_paths"]]
            expected[step["id"]] = [files, years]
    actual = {}
    editions = []
    for line in output.splitlines():
        if "AUTOSAVE_BOUNDARY " in line:
            key, files, years = json.loads(line.split("AUTOSAVE_BOUNDARY ", 1)[1])
            actual[key] = [files, years]
        if "ARCHIVE_EDITION " in line:
            editions.append(json.loads(line.split("ARCHIVE_EDITION ", 1)[1]))
    if expected != actual:
        raise ValueError(f"Autosave filenames/mission years differ: {actual} != {expected}")
    accepts = [observation(case)["result"]["accepted"] for case in
               ["classic-to-crossfire-load", "crossfire-to-classic-load"]]
    if editions != [accepts]:
        raise ValueError(f"Candidate archive edition decisions differ: {editions} != {[accepts]}")
    print("2/2 observed autosave slot histories and 2/2 candidate edition decisions")


def replay(runtime):
    script = "GLSMAC_data/tests/world_archive.gls.js"
    saves = ["TRACE.SAV", "TRACECOLD.SAV", "AUTOWITNESS.SAV", "auto/Alpha Centauri Autosave 1.SAV", "auto/Alpha Centauri Autosave 2.SAV"]
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        snapshot = root / "scripts.json"
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        args = {"runtime": str(runtime.resolve()), "prefix": str(root), "snapshot": str(snapshot), "script": script}
        previous = {}
        for mode in ("write", "read"):
            result = subprocess.run(["node", str(DIRECTORY / "queue_persistence_worker.cjs"),
                                     str(runtime.resolve()), str(root), mode, *saves],
                                    input=json.dumps(args), capture_output=True, text=True, timeout=180)
            output = result.stdout + result.stderr
            if result.returncode:
                raise ValueError(output[-6000:])
            summary = fast.parse_output(output)
            count = compare_conquer(output, mode == "read")
            data = {filename: (root / "saves" / filename).read_bytes() for filename in saves}
            if mode == "write":
                compare_rotation(output)
                if data["auto/Alpha Centauri Autosave 2.SAV"] != data["AUTOWITNESS.SAV"]:
                    raise ValueError("Rotated slot two differs from independent first-turn bytes")
                if data["TRACE.SAV"] == data["TRACECOLD.SAV"]:
                    raise ValueError("Replacement failed to change the Rover archive")
                previous = data
            elif data != previous or "COLD_AUTOSAVES 2" not in output:
                raise ValueError("Cold recovery did not preserve both generations")
            print(f"{mode}: {count}/{count} Conquer actor checkpoints, {summary['assertions']} native assertions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    replay(parser.parse_args().runtime)
