"""Compare live WASM patrol edges and Former turns to the recorded opening worlds."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from fast import ROOT, create_snapshot
from protocol import fingerprint, probe_request
from unit_domains_candidate import literal

DIRECTORY = Path(__file__).resolve().parent
SCRIPT = "GLSMAC_data/tests/ai_land_orders_replay.gls.js"
SUITES = ("ai-rival-movement", "ai-later-opening-turns", "ai-rival-former",
          "ai-rival-mine", "ai-rival-infrastructure", "ai-hive-guard-second", "ai-hive-battle-plans")
DEFINITIONS = {"scout-patrol": "ScoutPatrol", "scout-rover": "ScoutRover", "formers": "Formers"}
IMPROVEMENTS = (4, 0x8000, 0x10, 0x40, 0x200000)


def owner(entity):
    return int(entity["owner"].split(":")[1]) - 1


def program(case, output):
    states = [checkpoint["state"] for checkpoint in output["checkpoints"]]
    fixture = case["input"]["fixture"]
    if "diplomacy" in states[-1]:
        # Exercise the next round from the accepted Battle Plans map-exchange
        # prefix. Its preceding UI and sharing transaction have separate probes.
        states = [next(cp["state"] for cp in output["checkpoints"] if cp["id"] == "map-my2101"), states[-1]]
    initial = states[0]
    roster = initial["units"]
    setup = dict(cities=[[owner(base), base["x"], base["y"]] for base in initial["bases"]],
                 units=[[owner(unit), DEFINITIONS[unit["prototype"]], unit["x"], unit["y"], unit["order_code"]] for unit in roster],
                 farms=fixture["terrain"] == "flat-farm-resource", first=initial["turn"], last=states[-1]["turn"])
    if "capital_guard_native" in initial:
        rel = initial["capital_guard_native"]["relations"]
        setup["relations"] = [[0, 1, rel["1:2"]], [1, 0, rel["2:1"]]]
    if "diplomacy" in initial:
        setup["human_ready"] = True
        rel = initial["diplomacy"]["relationships"]
        # These are the measured two-way war, treaty and contact flags.
        setup["relations"] = [[a, b, rel[f"player:{a + 1}"]["status"][b + 1] & 30]
                              for a in range(7) for b in range(7)
                              if a != b and rel[f"player:{a + 1}"]["status"][b + 1] & 30]
    if "former_work_tile" in initial:
        site = initial["former_work_tile"]
        setup["worksite"] = [site["x"], site["y"]]
    lines = [f"const result = #include('./_ai_land_replay')({literal(setup)});"]
    checks = []

    for index, state in enumerate(states[1:]):
        if index + initial["turn"] + 1 != state["turn"]:
            raise ValueError("This replay requires consecutive settled years")
        actors = {u["id"]: u for u in state["units"]}
        for actor_index, initial_unit in enumerate(roster):
            u = actors[initial_unit["id"]]
            expected = [owner(u), u["x"], u["y"], u["order_code"], u["movement_spent_thirds"], u.get("work_counter", 0)]
            checks.append((f"result.rounds[{index}].roster[{actor_index}]", expected))
        if "worksite" in setup:
            items = state["former_work_tile"]["items"]
            checks.append((f"result.rounds[{index}].improvements", [bool(items & bit) for bit in IMPROVEMENTS]))
    if "rival_movement_trace" in states[-1]:
        edges = [event for event in states[-1]["rival_movement_trace"]["events"] if event["kind"] == "unit-action-return"]
        if len(edges) != 7:
            raise ValueError("Missing original vehicle action returns")
        checks.append(("result.route", [[owner(event), event["x"], event["y"]] for event in edges]))
    for expression, expected in checks:
        lines.append(f"test.assert({expression} == {literal(expected)},'{case['id']} {expression} ' + #to_string({expression}));")
    return "\n".join(lines), len(checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/wasm/bin/GLSMAC.js")
    args = parser.parse_args()
    snapshot = create_snapshot()
    total = 0
    with tempfile.TemporaryDirectory(prefix="land-orders-") as work:
        for name in SUITES:
            source = probe_request(json.loads((DIRECTORY / f"state_trace/cases/{name}.json").read_text()))
            observation = json.loads((DIRECTORY / f"state_trace/observations/smacx-gog-2.0-{name}.json").read_text())
            if fingerprint(source) != observation["suite_sha256"]:
                raise ValueError(f"{name}: source fingerprint differs")
            for case, record in zip(source["cases"], observation["observations"], strict=True):
                if case["id"] != record["id"] or fingerprint(case) != record["case_sha256"]:
                    raise ValueError(f"{name}: case mismatch")
                snapshot[SCRIPT], count = program(case, record["output"])
                path = Path(work) / "scripts.json"
                path.write_text(json.dumps(snapshot))
                request = dict(runtime=str(args.runtime.resolve()), script=SCRIPT, snapshot=str(path), prefix=f"{work}/game")
                run = subprocess.run(["node", str(DIRECTORY / "gse-worker.cjs")], input=json.dumps(request),
                                     capture_output=True, text=True, cwd=ROOT, timeout=120)
                if run.returncode or "All tests passed." not in run.stdout:
                    raise RuntimeError(run.stdout[-8000:] + run.stderr[-2500:])
                print(f"PASS {case['id']} ({count} comparisons)", flush=True)
                total += count
    print(f"{total} matching settled actor records, improvement sets and ordered paths")


if __name__ == "__main__":
    main()
