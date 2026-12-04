"""Reopen native GLSMAC queue archives in the writing and in a new WASM process."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))
import fast


def expected_rows(case_name):
    case = json.loads((DIRECTORY / f"cases/{case_name}.json").read_text())["cases"][0]
    records = json.loads((DIRECTORY / f"observations/smac-gog-{case_name}.json").read_text())["observations"]
    original = next(row["output"] for row in records if row["id"] == case["id"])
    return {row["id"]: row["paint"] for row in original["trace"]}


def compare(output, mode, snapshots):
    if f"QUEUE_ARCHIVES {mode}" not in output:
        raise ValueError(f"{mode} process did not execute its archive route")
    cities = {}
    slots = {}
    for line in output.splitlines():
        if "SAVED_CITY " in line:
            key, name, project, waiting, governor, year = json.loads(line.split("SAVED_CITY ", 1)[1])
            cities[key] = (name.upper(), project.replace("_", " "), [item.replace("_", " ") for item in waiting], governor, year)
        if "SAVED_SLOTS " in line:
            key, names = json.loads(line.split("SAVED_SLOTS ", 1)[1])
            slots[key] = names
    pairs = snapshots["classic-queue-template"]
    persistence = snapshots["classic-queue-persistence"]
    checks = [
        (persistence, ["pre-save-city", "post-save-city", "post-save-template-applied"]),
        (pairs, ["recipient-edit-persisted"]),
    ]
    if mode == "writer":
        checks.extend([
            (persistence, ["source-template-saved", "source-cleared"]),
            (pairs, ["source-template-saved", "recipient-empty", "recipient-sentinel", "recipient-load-dismissed",
                     "recipient-reopened", "recipient-first-removed", "source-unchanged"]),
        ])
    n = 0
    for trace, keys in checks:
        for key in keys:
            paint = trace[key]
            expected = (paint["base"]["label"], paint["project"]["label"],
                        [r["item"] for r in paint["queue"]["rows"] if r["item"]],
                        paint["governor"]["governor"]["enabled"], int(paint["year"]["label"].split()[-1]))
            if cities[key] != expected:
                raise ValueError(f"{mode} {key}: {cities[key]} != {expected}")
            n += 1
    for key in ("pre-save-template-slots", "post-save-template-slots"):
        names = [r["label"]["label"] for r in persistence[key]["menu"]["rows"]]
        if slots[key] != names:
            raise ValueError(f"{key}: {slots[key]} != {names}")
        n += 1
    return n


def replay(runtime):
    script = "GLSMAC_data/tests/base_queue_persistence.gls.js"
    traces = {name: expected_rows(name) for name in ("classic-queue-persistence", "classic-queue-template")}
    with tempfile.TemporaryDirectory() as work:
        profile = Path(work)
        snapshot = profile / "scripts.json"
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        args = dict(runtime=str(runtime.resolve()), prefix=str(profile), snapshot=str(snapshot), script=script)
        hashes = {}
        for mode in ("write", "read"):
            proc = subprocess.run(["node", str(DIRECTORY / "queue_persistence_worker.cjs"),
                                   str(runtime.resolve()), str(profile), mode], input=json.dumps(args), capture_output=True,
                                  text=True, timeout=180)
            output = proc.stdout + proc.stderr
            if proc.returncode:
                raise ValueError(output[-4000:])
            summary = fast.parse_output(output)
            role = "writer" if mode == "write" else "reader"
            count = compare(output, role, traces)
            print(f"{role}: {count}/{count} original queue, governor and template-list projections; {summary['assertions']} native assertions")
            files = {path.name: path.read_bytes() for path in (profile / "saves").glob("*.SAV")}
            if set(files) != {"TRCQT.SAV", "TRCQZ.SAV", "PAIR.SAV"}:
                raise ValueError("Missing or unexpected candidate archive")
            if b"Twin Queue" in files["TRCQT.SAV"] or b"Twin Queue" not in files["TRCQZ.SAV"] or b"Grove Queue" not in files["PAIR.SAV"]:
                raise ValueError("Native archive names do not follow the saved slot history")
            current = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
            if mode == "read" and current != hashes:
                raise ValueError("Reading the independent profile changed a saved archive")
            hashes = current
        print("Three actual candidate archive hashes preserved across two independent WASM processes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    replay(parser.parse_args().runtime)
