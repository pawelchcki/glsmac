"""Replay the recorded compact Social Engineering clicks against mounted candidate controls."""

import argparse
import json
from pathlib import Path
import tempfile

from fast import create_snapshot, run_suite
from protocol import canonical
from ui.headless import gse_literal


UI = Path(__file__).resolve().parent / "ui"
SCRIPT = "GLSMAC_data/tests/social_compact_replay.gls.js"


def replay(runtime, contract, record):
    case, = json.loads((UI / "cases" / f"{contract}.json").read_text())["cases"]
    original, = json.loads((UI / "observations" / f"{record}.json").read_text())["observations"]
    assert original["id"] == case["id"]
    trace = {row["id"]: row for row in original["output"]["trace"]}
    steps = [{"id": row["id"], "action": row.get("action", ""), "view": row["view"]}
             for row in case["input"]["steps"]]
    scripts = create_snapshot()
    scripts[SCRIPT] = (UI / "_social_compact_replay.gls.js").read_text().replace("__STEPS__", gse_literal(steps))
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "snapshot.json"
        path.write_text(canonical(scripts))
        result = run_suite(dict(id=contract, domains=["ui"], evidence="glsmac-regression",
                                script=SCRIPT), runtime.resolve(), path, temporary, 90)
        log = (Path(temporary) / f"{contract}.log").read_text()
        if result["status"] != "passed":
            raise RuntimeError(log[-8000:])
    checks = [line.split("SOCIAL_CHECK|", 1)[1].split("|")
              for line in log.splitlines() if "SOCIAL_CHECK|" in line]
    if [row[0] for row in checks] != [row["id"] for row in steps]:
        raise ValueError("Incomplete candidate checkpoint sequence")
    compared = 0
    for step, (key, *values) in zip(steps, checks, strict=True):
        row = trace[key]
        if step["view"] == "social":
            display = row.get("paint", row.get("locations", {}))["allocations"]
            rates = [display[name]["percent"] for name in ("economy", "psych", "labs")]
            locked = display["labs"]["locked"]
        elif "allocations" in row:
            rates = [row["allocations"]["1"][name] for name in ("economy", "psych", "labs")]
            locked = False
        else:
            continue
        if [int(v) for v in values[:3]] != rates or (values[3] == "true") != locked:
            raise ValueError(f"{contract} {key}: got {values}, expected {rates}, lock={locked}")
        compared += 1
    print(f"{contract}: {len(steps)} controls/checkpoints, {compared} allocation comparisons, "
          f"{result['assertions']} GSE assertions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    args = parser.parse_args()
    for title, record in [("classic-social-viewport", "smac-gog-classic-social-viewport"),
                          ("crossfire-social-viewport", "smacx-gog-2.0-crossfire-social-viewport")]:
        replay(args.runtime, title, record)
