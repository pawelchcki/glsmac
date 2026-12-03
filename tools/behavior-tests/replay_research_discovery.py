#!/usr/bin/env python3
"""Replay measured research inputs through the WASM host events without game assets."""
import argparse
import json
from pathlib import Path
import re
import tempfile

from fast import ROOT, create_snapshot, run_suite
from protocol import canonical


HERE = Path(__file__).parent
OBS = HERE / "state_trace/observations"
TRANSFERS = [
    ("probe-research-data", "files-extracted", "acquired-doctrine-loyalty", [1, 0, 43, -1]),
    ("ai-hive-gift-pact", "all-research-selected", "gift-received", [0, 1, 6, -1]),
    ("ai-hive-joint-attack", "transmit-selected", "hive-accepts-request", [0, 1, 6, -1]),
    ("first-contact-active-channel", "select-technology-exchange", "acquired-doctrine-loyalty", [0, 1, 6, 43]),
    ("first-contact-tech-expenses", "free-transfer-highlighted", "treaty-offer", [0, 1, 6, -1]),
    ("first-contact-tech-for-truce", "transmit-highlighted", "blood-truce-offer", [0, 1, 6, -1]),
]
COMPLETIONS = ["ai-research-completion", "ai-university-physics-completion", "ai-university-social-completion"]


def research_inputs():
    def read(name):
        return json.loads((OBS / f"smacx-gog-2.0-{name}.json").read_text())["observations"][0]["output"]["checkpoints"]

    def roster(research):
        return [research[f"player:{player}"] for player in range(1, 8)]

    cases = []
    for name, start, end, transfer in TRANSFERS:
        checkpoints = {row["id"]: row["state"]["research"] for row in read(name)}
        before = roster(checkpoints[start])
        after = roster(checkpoints[end])
        cases.append((name, [[r["owned_tech_ids"], r["target_id"], r["accumulated"]] for r in before],
                      transfer, after))
    for name in COMPLETIONS:
        rows = read(name)
        for index, row in enumerate(rows):
            event = next((v for k, v in row["state"].items() if k.startswith("university_") and
                          isinstance(v, dict) and "base_labs_contribution" in v), None)
            if event:
                break
        else:
            raise ValueError(f"{name} missing completion")
        entry = event["events"][0]["research"]
        final = event["events"][-1]["research"]
        before = roster(rows[index - 1]["state"]["research"])
        before[2] = entry
        # The host contribution and threshold are observed boundary inputs.
        # Only the ownership delta and discarded overflow are under comparison.
        replay = [entry["target_id"], event["base_labs_contribution"], event["required_labs"]]
        cases.append((name, [[r["owned_tech_ids"], r["target_id"], r["accumulated"]] for r in before],
                      replay, {"owned_tech_ids": final["owned_tech_ids"], "accumulated": final["accumulated"]}))
    return cases


def integers(value):
    if isinstance(value, list):
        return "[" + ",".join(integers(x) for x in value) + "]"
    if type(value) is not int:
        raise ValueError("expected integer input")
    return str(value) if value >= 0 else f"(0 - {-value})"


def datalinks_inputs():
    ui = HERE / "ui/observations"
    cases = []
    for name, compact, sweep in [("crossfire-datalinks-viewport", True, False), ("datalinks-crossrefs", False, False),
                                 ("crossfire-datalinks-compact-sweep", True, True), ("datalinks-category-sweep", False, True)]:
        path = ui / f"smacx-gog-2.0-{name}.json"
        steps = json.loads(path.read_text())["observations"][0]["output"]["trace"]
        expected = []
        for step in steps:
            view = step.get("native") or step.get("dialog")
            if not view or view.get("article") is None:
                continue
            panel = step.get("panel") or step.get("paint") or step
            title = panel["article"]["title"]
            geometry = dict(library=panel["library"]["bounds"], article=panel["article"]["bounds"],
                            back=panel["footer"]["back"]["bounds"], exit=panel["footer"]["exit"]["bounds"])
            buttons = sorted(panel["category_controls"], key=lambda b: b["row"] if not b["column"] else 15-b["row"])
            expected.append(dict(article=view["article"], category=view["category"], history=view["history"],
                                 capacity=view["list"].get("visible_rows", view["list"].get("visible_row_slots")),
                                 title=title if isinstance(title, str) else title["label"], geometry=geometry,
                                 buttons=[{k: b[k] for k in ("label", "selected", "bounds")} for b in buttons]))
        setup = f"const compact = {'true' if compact else 'false'}; const sweep = {'true' if sweep else 'false'};\n"
        cases.append((name, setup, expected))
    return cases


def science_inputs():
    ui = HERE / "ui"
    cases = []
    for name in ("early-science-variants", "early-science-difficulty-timing"):
        declarations = json.loads((ui / "cases" / f"{name}.json").read_text())["cases"]
        records = json.loads((ui / "observations" / f"{name}.json").read_text())["observations"]
        for declaration, record in zip(declarations, records, strict=True):
            assert declaration["id"] == record["id"]
            faction, level = record["id"].split("-")[:2]
            compare_cost = name == "early-science-variants"
            expected = []
            for state in record["output"]["trace"]:
                row = {k: state[k] for k in ("turn", "goal_id", "accumulated", "owned_ids")}
                row["per_turn"] = (state.get("report") or state)["per_turn"]
                if compare_cost:
                    row["cost"] = state["report"]["cost"]
                expected.append(row)
            target = declaration["input"]["target_id"]
            setup = (f"const faction = '{faction.upper()}'; const difficulty = '{level.title()}'; "
                     f"const starting = {43 if faction == 'hive' else 6}; const target = {target}; "
                     f"const compare_cost = {'true' if compare_cost else 'false'};\n")
            cases.append((record["id"], setup, expected))
    return cases


def editor_input():
    ui = HERE / "ui"
    record = json.loads((ui / "observations/smac-gog-classic-scenario-technology.json").read_text())
    steps = {step["id"]: step for step in record["observations"][0]["output"]["trace"]}
    phases = ["gaian-inventory", "player-canceled", "hive-inventory", "gaian-inventory-return",
              "grant-acknowledged", "grant-reread", "physics-revoked", "revoked-reread"]
    result = []
    for phase in phases:
        rows = steps[phase]["paint"]["inventory"]["rows"]
        result.append({r["name"]["label"]: r["status"]["label"] for r in rows
                       if r["name"]["label"] in ("CENTAURI ECOLOGY", "APPLIED PHYSICS")})
    return "classic-scenario-technology", (ui / "technology_editor_probe.gls.js").read_text(), result


def score_input():
    ui = HERE / "ui"
    record = json.loads((ui / "observations/smacx-gog-2.0-score-datalinks.json").read_text())
    steps = record["observations"][0]["output"]["trace"]
    world = steps[0]["native"]["world"]
    owned = [p["owned_tech_ids"] for p in world["players"]]
    cities = [[b["owner"], b["population"]] for b in world["bases"]]
    rows = steps[0]["paint"]["rows"]
    adjustments = [int(row["value"]["label"]) for row in rows[2:-1]]
    total = int(rows[-1]["value"]["label"])
    expected = []
    for step in steps:
        native = step["native"]
        assert native["world"] == world
        state = dict(depth=native["diplomacy"]["modal"], turn=world["turn"], score=total)
        if "list" in native:
            view = native["list"]
            state.update(article=view["article"], category=view["category"], history=view["history"],
                         controls=len(step["paint"]["category_controls"]))
        expected.append(state)
    setup = (f"const turn = {world['turn']}; const owned = {integers(owned)}; "
             f"const cities = {integers(cities)}; const adjustments = {integers(adjustments)};\n")
    return "score-datalinks", setup + (ui / "score_datalinks_probe.gls.js").read_text(), expected


def monument_input():
    path = OBS / "smacx-gog-2.0-ai-university-social-completion.json"
    steps = json.loads(path.read_text())["observations"][0]["output"]["checkpoints"]
    phases = ["research_breakthrough", "research", "research_monument", "research_monument", "map"]
    expected = []
    for row, phase, stage in zip(steps[-5:], phases, [1, 2, 3, 4, 0], strict=True):
        expected.append(dict(row["state"]["research"]["player:1"], dialog=phase, stage=stage))
    source = (HERE / "state_trace/research_monument_probe.gls.js").read_text()
    return "ai-university-social-completion-human", source, expected


def first_difference(expected, actual, path="state"):
    if type(expected) != type(actual):
        return f"{path}: expected {type(expected).__name__}, observed {type(actual).__name__}"
    if isinstance(expected, (dict, list)):
        if len(expected) != len(actual):
            return f"{path}: expected {len(expected)} items, observed {len(actual)}"
        for key in expected if isinstance(expected, dict) else range(len(expected)):
            if isinstance(expected, dict) and key not in actual:
                return f"{path}: missing {key}"
            if expected[key] != actual[key]:
                return first_difference(expected[key], actual[key], f"{path}.{key}")
    return f"{path}: expected {expected!r}, observed {actual!r}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--case", action="append", help="run a named comparison (repeatable)")
    args = parser.parse_args()
    probe = (HERE / "state_trace/research_discovery_probe.gls.js").read_text()
    cases = [(name, f"const initial = {integers(before)};\nconst action = {integers(inputs)};\n" + probe, expected)
             for name, before, inputs, expected in research_inputs()]
    navigation = (HERE / "ui/datalinks_navigation_probe.gls.js").read_text()
    cases.extend((name, setup + navigation, expected) for name, setup, expected in datalinks_inputs())
    timing = (HERE / "ui/research_turn_probe.gls.js").read_text()
    cases.extend((name, setup + timing, expected) for name, setup, expected in science_inputs())
    cases.append(editor_input())
    cases.append(score_input())
    cases.append(monument_input())
    if args.case:
        unknown = set(args.case) - {name for name, _, _ in cases}
        if unknown:
            parser.error(f"unknown comparison(s): {sorted(unknown)}")
        cases = [case for case in cases if case[0] in args.case]
    observed = {}
    with tempfile.TemporaryDirectory(prefix="glsmac-discovery-") as directory:
        tmp = Path(directory)
        snapshot = create_snapshot()
        script = "GLSMAC_data/tests/replay_discovery_inputs.gls.js"
        # Isolate each native seven-player game. No selector data or full-world
        # reference is passed to the mechanics under test.
        for name, source, expected in cases:
            snapshot[script] = source
            path = tmp / "snapshot.json"
            path.write_text(canonical(snapshot))
            result = run_suite(dict(id=name, script=script, domains=["research"], evidence="candidate"),
                               args.runtime.resolve(), path, tmp, 90)
            output = (tmp / (name + ".log")).read_text()
            if result["status"] != "passed":
                raise SystemExit(output[-3000:])
            matches = re.findall(r"DISCOVERY_STATE\|(\{.*\}|\[.*\])", output)
            if len(matches) != 1:
                raise SystemExit(f"{name}: missing or duplicate candidate state")
            actual = json.loads(matches[0])
            if actual != expected:
                raise SystemExit(f"{name}: {first_difference(expected, actual)}")
            if name == "ai-university-social-completion-human":
                observed[name] = "five saved discovery, priorities, monument, gallery and map checkpoints"
            elif name == "score-datalinks":
                observed[name] = "five score report, retained context and overlay checkpoints"
            elif "datalinks" in name:
                observed[name] = f"{len(expected)} article, category, history and row capacity checkpoints"
            elif name == "classic-scenario-technology":
                observed[name] = "eight mounted editor inventory checkpoints"
            elif "first-five" in name:
                observed[name] = "six live science checkpoints"
            else:
                observed[name] = "seven-player research" if isinstance(expected, list) else "ownership and post-award labs"
            print(f"PASS {name} ({observed[name]})", flush=True)
    print(f"{len(observed)} bounded comparisons passed")


if __name__ == "__main__":
    main()
