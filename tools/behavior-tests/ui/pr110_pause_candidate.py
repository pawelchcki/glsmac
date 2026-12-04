"""Compare both Pause at End of Turn choices on the live, seeded seven-player world."""

import json
from pathlib import Path

from pr110_replay import Checkpoint, read_cases, run_suite


def replay(runtime: Path):
    traces = {}
    marker = "] PAUSE_REPLAY "
    for line in run_suite(runtime, "automatic-end-turn").splitlines():
        if marker in line:
            row = json.loads(line.split(marker, 1)[1])
            traces.setdefault(row["action"], []).append(row)

    cases = read_cases("crossfire-pause-at-turn-end")
    if set(traces) != {case["input"]["preferences_action"] for case, _ in cases}:
        raise ValueError("Missing or unexpected pause replay branch")
    counts = {}
    for case, output in cases:
        action = case["input"]["preferences_action"]
        rows = traces[action]
        expected_points = output["trace"]
        if [row["point"] for row in rows] != [p["id"] for p in expected_points]:
            raise ValueError(f"{case['id']} emitted the wrong checkpoint sequence")
        checkpoints = {}
        for row, point in zip(rows, expected_points, strict=True):
            check = Checkpoint(case["id"], point["id"])
            check.equal("committed", row["committed"], point["committed"])
            panel = point.get("panel")
            if panel is not None:
                check.equal("window_bounds", row["panel"]["bounds"], panel["native_window_bounds"])
                check.equal("active_tab", row["panel"]["active_tab"], panel["active_tab"])
                check.equal("rows", row["panel"]["rows"], [
                    {"label": r["label"], "checked": r["checked"], "bounds": r["checkbox_paint"]}
                    for r in panel["rows"]
                ])
                expected_buttons = {b["label"]: {"bounds": b["native_bounds"], "selected": b["selected"]}
                                    for b in panel["buttons"].values()}
                check.equal("buttons", row["panel"]["buttons"], expected_buttons)
            else:
                check.equal("panel", row["panel"], None)
                surface = point.get("map", point)
                check.equal("controls", row["controls"], {k: v["label"] for k, v in surface["controls"].items()})
                if "map" in point:
                    for label in ("base_label", "production_label"):
                        check.equal(label, row[label], point["map"][label])
                if point["id"] == "map":
                    opening = output["opening"]
                    check.equal("viewport", row["viewport"], case["input"]["viewport"])
                    check.equal("selection", row["selection"], {k: v for k, v in opening.items() if k != "world"})
                    check.equal("world", row["world"], opening["world"])
                    check.equal("energy_reserves", row["energy_reserves"], output["opening_energy_reserves"])
                if "world" in point:
                    for field in ("selection", "world", "energy_reserves"):
                        check.equal(field, row[field], point[field])
                    check.equal("year", row["year"], point["year"]["label"])
            checkpoints[point["id"]] = check.count
        counts[case["id"]] = checkpoints
    return counts
