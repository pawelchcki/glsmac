"""Compare live GSE Workshop rectangles and labels with the bound original recordings."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from fast import ROOT, create_snapshot
from protocol import fingerprint, probe_request

UI = Path(__file__).parent / "ui"
SCRIPT = "GLSMAC_data/tests/workshop_geometry_candidate.gls.js"
# Identifiers name the settled checkpoint, so a recorder adding a step cannot
# silently change which frame is compared.
ROUTES = [
    ("classic-workshop-locations", 1024, "continue-to-workshop"),
    ("classic-workshop-viewport", 800, "continue-to-workshop"),
    ("crossfire-workshop-viewport", 800, "workshop"),
    ("crossfire-workshop-roster", 800, "workshop"),
    ("design-workshop-geometry", 1024, "open"),
    ("design-workshop-nested-locations", 1024, "open"),
    ("design-workshop-widget-tree", 1024, "open"),
]
CONTROLS = {
    "chassis": "CHASSIS", "weapon": "WEAPON", "weapon-slot": "WEAPON",
    "armor": "SHIELDING", "reactor": "REACTOR",
    "ability-1": "SPECIAL ABILITY 1", "ability-2": "SPECIAL ABILITY 2",
    **{name: name.upper() for name in ("apply", "cancel", "done", "obsolete", "rename", "retire", "upgrade")},
}

# Real editor commands leading to settled original screenshots. Only the
# explicitly measured, transcribed labels are comparable, not generic OCR
# placeholders such as "HIGH MORALE detail".
TEXT_ROUTES = {
    "design-workshop": {"open": "stock", "select-stock-formers": "former",
                        "choose-hand-weapons": "former-changed", "apply": "scout"},
    "design-workshop-creation": {"open": "laser-draft-8", "apply": "laser-8"},
    "design-workshop-persistence": {"apply-design": "laser-8"},
    "design-workshop-fusion-reactor": {"open-workshop": "fusion", "choose-fission": "fission", "apply": "fusion-committed"},
    "design-workshop-second-ability-eligibility": {"choose-first-morale": "morale", "choose-second-police": "two-abilities", "clear-first": "only-second"},
    "classic-workshop-laser": {"apply": "laser-10"},
    "classic-workshop-stock-apply": {"examine-formers": "classic-former", "choose-colony-module": "classic-colony-draft", "apply": "classic-colony"},
}
TEXT_KEYS = {
    "draft-name", "preview-name", "material-quote", "draft-quote", "prototype-quote", "prototype-status",
    "status", "preview-stats", "design-stats", "usage-stats", "chassis-name", "chassis-value",
    "weapon-name", "weapon-value", "armor-name", "armor-value", "reactor-name", "reactor-value",
    "ability-1-name", "ability-2-name",
}



def candidate(runtime, frozen_snapshot):
    with tempfile.TemporaryDirectory(prefix="workshop-geometry-") as directory:
        snapshot = frozen_snapshot
        if snapshot is None:
            snapshot = Path(directory) / "scripts.json"
            snapshot.write_text(json.dumps(create_snapshot()))
        request = {"runtime": str(runtime.resolve()), "script": SCRIPT, "snapshot": str(snapshot),
                   "prefix": str(Path(directory) / "game")}
        result = subprocess.run(["node", str(UI.parent / "gse-worker.cjs")], cwd=ROOT, timeout=120,
                                input=json.dumps(request), text=True, capture_output=True, check=True)
    if "All tests passed." not in result.stdout:
        raise RuntimeError(result.stdout + result.stderr)
    captures, text_states = {}, {}
    for line in result.stdout.splitlines():
        if "WORKSHOP_GEOMETRY {" in line:
            data = json.loads(line.split("WORKSHOP_GEOMETRY ", 1)[1])
            captures[data["width"]] = data
        elif "WORKSHOP_TEXT {" in line:
            data = json.loads(line.split("WORKSHOP_TEXT ", 1)[1])
            text_states[data["step"]] = data
    if set(captures) != {800, 1024}:
        raise ValueError(f"Incomplete candidate captures: {list(captures)}")
    return captures, text_states


def reference(name, step):
    source = json.loads((UI / "cases" / f"{name}.json").read_text())
    prefix = "smac-gog-" if name.startswith("classic-") else "smacx-gog-2.0-"
    record = json.loads((UI / "observations" / f"{prefix}{name}.json").read_text())
    if record["suite_sha256"] != fingerprint(probe_request(source)):
        raise ValueError(f"{name}: case suite binding mismatch")
    case, = probe_request(source)["cases"]
    observation, = record["observations"]
    if observation["id"] != case["id"] or observation["case_sha256"] != fingerprint(case):
        raise ValueError(f"{name}: case binding mismatch")
    frame, = [e for e in observation["output"]["trace"] if e.get("id", e.get("action")) == step]
    return frame


def rectangles(frame, view):
    rows = view["rows"]
    for action, bounds in frame.get("painted_button_bounds", {}).items():
        yield action, bounds, rows[CONTROLS[action]]
    for key, entry in frame.get("controls", {}).items():
        yield key, entry["painted_bounds"], rows[CONTROLS[key]]
    for preset in frame.get("presets", []):
        yield preset["label"], preset["bounds"], rows[preset["label"]]
    for cell in frame.get("roster", []):
        yield f"roster-{cell['column']}", cell["bounds"], view["roster"][cell["column"]]
    for item in frame.get("locations", frame.get("paint", {})).get("elements", []):
        key = item["id"]
        if key in CONTROLS:
            yield key, item["bounds"], rows[CONTROLS[key]]
        elif re.fullmatch(r"preset-\d-\d", key):
            yield key, item["bounds"], rows[item["label"]]
        elif re.fullmatch(r"roster-\d", key):
            yield key, item["bounds"], view["roster"][int(key[-1])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/wasm/bin/GLSMAC.js")
    parser.add_argument("--snapshot", type=Path, help="Reuse a frozen GSE/standard-JS snapshot")
    args = parser.parse_args()
    views, text_states = candidate(args.runtime, args.snapshot)
    matches = total = unexpected = 0
    for name, width, step in ROUTES:
        passed = count = 0
        for key, expected, actual in rectangles(reference(name, step), views[width]):
            count += 1
            if actual == expected:
                passed += 1
            else:
                # The game exposes installation distribution, but no edition
                # switch. Two compact Classic painted faces differ from the
                # otherwise common controls. Report these as gaps, never passes.
                known = name == "classic-workshop-viewport" and (
                    (key == "done" and actual == [131, 347, 236, 367] and expected == [136, 347, 236, 367])
                    or (key == "cancel" and actual == [563, 347, 668, 367] and expected == [563, 347, 667, 367]))
                print(f"{'GAP' if known else 'FAIL'} {name}/{key}: original {expected}, candidate {actual}")
                unexpected += not known
        if not count:
            raise ValueError(f"{name}: no measured controls")
        print(f"{name}: {passed}/{count} matching rectangles")
        matches += passed
        total += count
    print(f"{matches}/{total} matched, {total-matches-unexpected} known differences, {unexpected} unexpected differences")
    label_count = label_matches = 0
    for name, steps in TEXT_ROUTES.items():
        local_checks = local_matches = 0
        for step, candidate_step in steps.items():
            frame = reference(name, step)
            captured = text_states[candidate_step]
            actual = captured["labels"]
            render = frame.get("render") or {}
            expected = [(k, render[k]) for k in ("preview_name", "status") if k in render]
            if "cost_minerals" in render:
                expected.append(("material-quote", f"COST: {render['cost_minerals']}"))
            for entry in (frame.get("locations") or {}).get("elements", []):
                if entry["id"] in TEXT_KEYS and isinstance(entry.get("label"), str):
                    expected.append((entry["id"], entry["label"]))
            if not expected:
                raise ValueError(f"{name}/{step}: no trace labels")
            for key, label in dict(expected).items():
                local_checks += 1
                if key in ("ability-1-name", "ability-2-name"):
                    match = captured["ability"][int(key[8])-1] == label
                else:
                    match = label in actual
                if match:
                    local_matches += 1
                else:
                    print(f"FAIL {name}/{step}/{key}: missing original label {label!r}")
        print(f"{name}: {local_matches}/{local_checks} matching labels")
        label_count += local_checks
        label_matches += local_matches
    print(f"{label_matches}/{label_count} labels matched across {sum(map(len, TEXT_ROUTES.values()))} checkpoints")
    return int(bool(unexpected or label_matches != label_count))


if __name__ == "__main__":
    raise SystemExit(main())
