"""Replay turn recipients, masking and persistent Scout orders against the recorded Hotseat checkpoints."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

TRACE = Path(__file__).resolve().parent
TOOLS = TRACE.parent
ROOT = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
from fast import create_snapshot, parse_output
from protocol import fingerprint, probe_request


def checkpoints(group, stem, release):
    source = probe_request(json.loads((group / "cases" / f"{stem}.json").read_text()))
    recorded = json.loads((group / "observations" / f"{release}-{stem}.json").read_text())
    case, = source["cases"]
    row, = recorded["observations"]
    if recorded["suite_sha256"] != fingerprint(source) or row["case_sha256"] != fingerprint(case):
        raise ValueError(f"{stem} source and reference differ")
    return row["output"]["trace"]


def compare(runtime):
    with tempfile.TemporaryDirectory(prefix="hotseat-replay-") as directory:
        snapshot = Path(directory) / "scripts.json"
        snapshot.write_text(json.dumps(create_snapshot(ROOT)))
        request = dict(script="GLSMAC_data/tests/wave7_hotseat.gls.js", runtime=str(runtime.resolve()),
                       prefix=directory, snapshot=str(snapshot))
        worker = subprocess.run(["node", str(TOOLS / "gse-worker.cjs")], input=json.dumps(request),
                                capture_output=True, text=True, timeout=180, cwd=ROOT, check=True)
    output = worker.stdout + worker.stderr
    try:
        parse_output(output)
    except ValueError as exc:
        raise RuntimeError(output[-3000:]) from exc
    records = [line[line.index("HOTSEAT_"):].split() for line in output.splitlines() if "HOTSEAT_" in line]
    actual = [r[1:] for r in records if r[0] == "HOTSEAT_CP"]
    expected = []
    for checkpoint in checkpoints(TRACE, "hotseat-first-round", "smacx-gog-2.0"):
        if "world" in checkpoint:
            world = checkpoint["world"]
            units = {unit["faction"]: unit for unit in world["units"] if unit["prototype"] == 2 and unit["faction"] < 3}
            expected.append([checkpoint["id"], str(world["active_faction"]), str(world["year"]),
                             str(checkpoint.get("handoff", {}).get("upper_viewport_black", False)).lower(),
                             *[{0: "NO_ORDERS", 2: "HOLD"}[units[seat]["order"]] for seat in (1, 2)]])
    if actual != expected:
        raise ValueError(f"Hotseat state checkpoints differ\n{actual}\n{expected}")
    factions = {"UNIV": "UNIVERSITY", "MORGAN": "MORGANITES", "BELIEVE": "BELIEVERS", "PEACE": "PEACEKEEPERS"}
    projects = {0: "COLONY_POD", 1: "FORMERS", 2: "SCOUT_PATROL"}
    prototypes = {2: "ScoutPatrol", 320: "ScoutRover"}
    players, units = [], []
    for cp in checkpoints(TRACE, "hotseat-first-round", "smacx-gog-2.0"):
        if "world" not in cp:
            continue
        world = cp["world"]
        for p, b in zip(world["players"], world["bases"], strict=True):
            players.append([cp["id"], str(p["slot"]), factions.get(p["faction"], p["faction"]),
                            "human" if p["human"] else "computer", str(p["research_target"]), str(p["science"]),
                            "".join(f"{i}," for i in p["technology_ids"]), projects[b["project"]], str(b["population"])])
        for u in world["units"]:
            units.append([cp["id"], str(u["faction"]), prototypes[u["prototype"]],
                          {0: "NO_ORDERS", 2: "HOLD"}[u["order"]], str(u["movement_spent"])])
    for tag, expected_rows in (("HOTSEAT_PLAYER", players), ("HOTSEAT_UNIT", units)):
        live = [r[1:] for r in records if r[0] == tag]
        if live != expected_rows:
            diff = next(((a, b) for a, b in zip(live, expected_rows) if a != b), (len(live), len(expected_rows)))
            raise ValueError(f"{tag}: {diff}")
    print(f"PASS {len(players)} player/capital/research and {len(units)} unit/order/movement comparisons")
    classic_round = checkpoints(TOOLS / "ui", "classic-hotseat-first-round", "smac-gog")
    expected_setup = []
    for cp in classic_round:
        paint = cp["paint"]
        if cp["view"] == "roster":
            for row in paint["rows"]:
                expected_setup.append(["HOTSEAT_ROSTER", cp["id"], str(row["selected"]).lower(), *row["label"].split()])
        elif cp["view"] == "name":
            expected_setup.append(["HOTSEAT_NAME", cp["id"], paint["selected_name"]])
        elif cp["view"] == "seats":
            adding = str(next(row["selected"] for row in paint["options"] if row["label"] == "YES")).lower()
            for seat in paint["participants"]:
                expected_setup.append(["HOTSEAT_SEATS", cp["id"], adding, *seat["label"].split()])
        elif cp["view"] == "duplicate":
            expected_setup.append(["HOTSEAT_DUPLICATE", *paint["message"]["label"].split()])
    actual_setup = [r for r in records if r[0] in {"HOTSEAT_ROSTER", "HOTSEAT_NAME", "HOTSEAT_SEATS", "HOTSEAT_DUPLICATE"}]
    if actual_setup != expected_setup:
        raise ValueError(f"Classic roster, duplicate or confirmation dialog differs\n{actual_setup}\n{expected_setup}")
    print(f"PASS {len(actual_setup)} Classic roster rows, names, duplicates and add-player selections")
    by_id = {cp["id"]: cp for cp in classic_round}
    for step, seat, turn, cover, gaian, hive in actual:
        cp = by_id[step.replace("-map", "-active")]
        if cp["view"] == "handoff":
            if cover != str(cp["paint"]["campaign_values_hidden"]).lower() or str(int(turn) + 2100) != cp["paint"]["year"]["label"].split()[-1]:
                raise ValueError(f"Classic handoff year or cover differs at {step}")
        else:
            order = (gaian if seat == "1" else hive).replace("_", " ")
            if order != cp["paint"]["scout"]["order"]["label"] or str(int(turn) + 2100) != cp["paint"]["campaign"]["year"]["label"].split()[-1]:
                raise ValueError(f"Classic map year or Scout order differs at {step}")
    print("PASS 7 Classic map orders and protected years")
    mineral_rows = [r[1:] for r in records if r[0] == "HOTSEAT_MIN"]
    expected_minerals = [
        [cp["id"], *[str(base["minerals"]) for base in cp["world"]["bases"]]]
        for cp in checkpoints(TRACE, "hotseat-first-round", "smacx-gog-2.0") if "world" in cp
    ]
    if mineral_rows != expected_minerals:
        raise ValueError(f"Capital minerals differ\n{mineral_rows}\n{expected_minerals}")
    print(f"PASS {len(actual)} native recipient/cover/orders and 49 all-faction capital stock comparisons")

    warning = []
    for cp in checkpoints(TOOLS / "ui", "classic-first-turn-warning", "smac-gog"):
        view = cp["locations"]
        selected = str(view["choices"]["yes"]["selected"]).lower() if "choices" in view else str(view["year"])
        warning.append([cp["action"]["id"], view["view"], selected])
    actual = [r[1:] for r in records if r[0] == "HOTSEAT_WARNING"]
    if actual != warning:
        raise ValueError(f"Classic turn warning differs\n{actual}\n{warning}")
    print(f"PASS {len(actual)} Classic first-turn dialog selection and year checkpoints")

    actual = [r[1:] for r in records if r[0] == "HOTSEAT_PAUSE"]
    supported = {"game-open", "game-draft", "cancel", "game-reopen-canceled", "apply", "game-reopen-applied", "restore"}
    expected = []
    for cp in checkpoints(TOOLS / "ui", "crossfire-game-map-preferences", "smacx-gog-2.0"):
        if cp["id"] in supported:
            rows = cp["panel"]["rows"] if cp["panel"] else []
            checked = next((str(r["checked"]).lower() for r in rows if r["label"] == "PAUSE AT END OF TURN."), "-")
            expected.append([cp["id"], str(cp["committed"]["pause_at_end"]).lower(), checked])
    if actual != expected:
        raise ValueError(f"Pause at end preference differs\n{actual}\n{expected}")
    print(f"PASS {len(actual)} draft and committed Pause at End comparisons")

    classic = checkpoints(TOOLS / "ui", "classic-hotseat-save-resume", "smac-gog")
    protected = next(cp["paint"] for cp in classic if cp["id"] == "wrong-password-reselected")
    masked = [str(protected["campaign_values_hidden"]).lower(), str(protected["password"]["selected"]).lower()]
    observed_mask, = [r[1:] for r in records if r[0] == "HOTSEAT_PASSWORD"]
    if masked != observed_mask:
        raise ValueError(f"Wrong-password selection differs: {observed_mask} != {masked}")
    expected = []
    for seat, cp in enumerate((c for c in classic if c["view"] == "resumed-map"), start=1):
        paint = cp["paint"]
        expected.append([str(seat), paint["campaign"]["year"]["label"].split()[-1], paint["scout"]["order"]["label"]])
    actual = [r[1:] for r in records if r[0] == "HOTSEAT_RESUMED"]
    if actual != expected:
        raise ValueError(f"Resumed Scout state differs\n{actual}\n{expected}")
    print("PASS wrong-password cover and selection, both restored years and Scout orders")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/wasm/bin/GLSMAC.js")
    compare(parser.parse_args().runtime)
