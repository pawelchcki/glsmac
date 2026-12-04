"""Replay seven Classic city contracts against native game state and mounted GSE controls."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))
import fast


# Require every named sample even when a candidate stops emitting one.
SAMPLES = {
    "queue-turn": "colony-pod-inserted two-waiting queued-city-ready queued-report-ready scout-completed promoted-city promoted-report",
    "queued-facility": "tanks-inserted facility-and-unit-waiting waiting-cities scout-report scout-finished promoted-tanks-city promoted-tanks-report facility-ready-report tanks-complete-popup facility-archive-detail facility-archives installed-city formers-report installed-support",
    "queue-tech-invalidation": "tanks-inserted facility-and-unit-waiting waiting-cities waiting-after-revocation unavailable-in-picker picker-cancel stock-before-turn scout-done-after-revocation formers-active formers-at-two",
    "governor-base-scope": "starting-report scope-test-grove single-settings single-off-draft single-off-applied reselect-test-grove select-all both-settings-shows-gaia both-off-draft both-off-applied both-off-reread both-on-draft both-on-applied focus-gaia-only gaia-active-reread gaia-reread-closed focus-test-grove-only test-grove-active-reread test-grove-reread-closed",
    "base-locator-preference": "basic-open tutorial-off locator-before zoom-before return-before advanced-open preference-enabled advanced-reopen locator-after zoom-after return-after",
    "military-nexus": "nexus-open scout-selected land-filter naval-filter air-filter non-combat-filter all-restored select-all cancel-ready-orders scout-double-click",
    "project-orbital-reports": "empty-projects satellite-summary orbital-attack-view empty-faction-target empty-satellite-target satellite-summary-restored weather-building weather-selected satellite-after-building weather-report-restored",
}


def check_queue(paint, actual):
    if "button" in actual:
        yield actual["button"], paint["button"]["glyph"]["label"]
        return
    if "queue" in paint and "queue" in actual:
        yield [s.replace("_", " ") for s in actual["queue"]], [r["item"] for r in paint["queue"]["rows"] if r["item"]]
    if "cards" in actual:
        yield actual["cards"], [c["option"]["label"] for c in paint["picker"]["cards"] if c.get("option")]
        return
    if "intake_changes" in actual:
        yield actual["intake_changes"], paint["intake_changes"]
        return
    if "notice" in actual:
        notice = paint.get("notice", paint.get("completion"))
        if isinstance(notice, list):
            expected = " ".join(line["label"] for line in notice)
            yield [v.upper() for v in actual["choices"]], [c["label"]["label"] for c in paint["choices"]]
            yield actual["ok"].upper(), paint["buttons"]["ok"]["glyph"]["label"]
            yield actual["hide"].upper(), paint["buttons"]["hide_popup"]["glyph"]["label"]
            yield actual["title"], paint["title"]["label"]
        else:
            expected = notice["label"]
            if "queue_notice" in paint:
                expected += " " + paint["queue_notice"]["label"]
        yield actual["notice"], expected
        return
    detail = paint.get("row", paint)
    yield actual["project"].replace("_", " "), detail["project"]["label"]
    yield actual["city"], detail.get("base", detail.get("city"))["label"]
    if "year" in paint:
        yield actual["year"], int(paint["year"]["label"].split()[-1])
    if "row" in paint:
        stock = detail.get("production", detail.get("stock"))
        yield actual["minerals"], stock.get("stock", stock.get("amount"))
        yield actual["cost"], stock["cost"]
        yield actual["governor"], detail["status"]["label"] != "GOVERNOR OFF"
    else:
        if "governor" in paint:
            yield actual["governor"], paint["governor"]["governor"]["enabled"]
        if "population" in paint:
            yield actual["population"], paint["population"]["population"]
        if "roster" in paint:
            yield actual["stationed"], len(paint["roster"]["stationed"])
            yield actual["supported"], paint["roster"]["supported_count"]
        if "facilities" in paint:
            yield sorted(actual["facilities"]), sorted(r["label"] for r in paint["facilities"]["rows"])
        if "stock_grid" in paint:
            yield actual["minerals"], sum(c["filled"] for c in paint["stock_grid"]["cells"])


def checks(route, expected, actual):
    if route in ("queued-facility", "queue-tech-invalidation", "queue-turn"):
        yield from check_queue(expected, actual)
    elif route == "governor-base-scope":
        yield len(actual["rows"]), len(expected["rows"])
        for have, want in zip(actual["rows"], expected["rows"], strict=True):
            yield have["city"], want["city"]["label"]
            yield have["selected"], want["selected"]
            if "label" in want["project"]:
                yield have["project"], want["project"]["label"]
            if "governor_active" in want:
                yield have["governor"], want["governor_active"]
        if "settings" in expected:
            setting = expected["settings"]
            yield actual["settings"], [setting["title"]["label"], setting["options"][0]["checked"]]
    elif route == "base-locator-preference":
        if "centered_city" in actual:
            yield actual["centered_city"], expected["base_label"]["label"]
            yield actual["year"], int(expected["campaign_year"]["label"].split()[-1])
        elif "checks" in actual:
            yield actual["checks"], [row["checked"] for row in expected["rows"]]
        elif "buttons" in actual:
            yield sorted(actual["buttons"]), sorted(b["label"] for b in expected["buttons"].values())
            yield actual["name"], expected["rows"][0]["name"]["text"]
            yield actual["selected"], expected["rows"][0]["selected"]
        else:
            yield actual["city"], expected["title"]["label"]
            yield actual["project"], expected["project"]["label"]
    elif route == "military-nexus":
        yield actual["title"], expected["title"]["label"]
        yield actual["filters"], [[f["label"]["label"], f["selected"], f["totals"]["label"]] for f in expected["filters"]["entries"]]
        yield len(actual["rows"]), len(expected["rows"])
        for have, want in zip(actual["rows"], expected["rows"], strict=True):
            yield have["name"], want["name"]["label"]
            yield have["role"], want["role"]["label"]
            yield have["selected"], want["selected"]
            active = int(want["counts"]["active"]["label"].split()[0])
            pending = int(want["counts"]["production"]["label"].split()[0])
            lost = int(want["counts"]["lost"]["label"].split()[0])
            yield have["counts"], f"{active} active, {pending} prod, {lost} lost"
    elif route == "project-orbital-reports":
        yield actual["title"], expected["title"]["label"]
        if "tabs" in expected:
            yield actual["tabs"], [t["selected"] for t in expected["tabs"]]
            if "spaceflight_prerequisite" in expected:
                yield actual["prerequisite"], expected["spaceflight_prerequisite"]["label"]
            else:
                yield actual["targets"], [expected["target_panels"][k]["title"]["label"] for k in ("faction", "satellite")]
                x1, y1, x2, y2 = expected["orbital_view"]["globe"]
                yield actual["globe"], [x2 - x1, y2 - y1]
        else:
            yield actual["rows"], [[r["title"]["label"], r["base"]["label"], r["status"]["label"], r["selected"]] for r in expected["rows"]]
            yield actual["lines"], len(expected["description"]["lines"])
            yield actual["marker"], expected["locator"].get("city_marker_observed", False)


def compare(log):
    samples = {}
    for line in log.splitlines():
        if "CLASSIC_CITY " in line:
            route, key, values = json.loads(line.split("CLASSIC_CITY ", 1)[1])
            if (route, key) in samples:
                raise ValueError(f"Duplicate candidate checkpoint {route}/{key}")
            samples[route, key] = values
    for route, keys in SAMPLES.items():
        name = f"classic-{route}"
        case = json.loads((DIRECTORY / f"cases/{name}.json").read_text())["cases"][0]
        observation = json.loads((DIRECTORY / f"observations/smac-gog-{name}.json").read_text())
        trace = next(r["output"]["trace"] for r in observation["observations"] if r["id"] == case["id"])
        rows = {r.get("id", r.get("action", {}).get("id")): r.get("paint", r.get("locations")) for r in trace}
        n = 0
        for key in keys.split():
            for value, reference in checks(route, rows[key], samples.pop((route, key))):
                if value != reference:
                    raise ValueError(f"{name}/{key}: {value!r} != {reference!r}")
                n += 1
        print(f"{name}: {n}/{n} projections at {len(keys.split())}/{len(trace)} recorded checkpoints")
    if samples:
        raise ValueError(f"Unexpected candidate checkpoints {list(samples)}")


def replay(runtime):
    suite = next(s for s in fast.load_catalog(fast.DEFAULT_CATALOG)["suites"] if s["id"] == "classic-city-reports")
    with tempfile.TemporaryDirectory() as work:
        snapshot = Path(work) / "scripts.json"
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        timeout = fast.timeout_budget(suite, None)["effective_seconds"]
        result = fast.run_suite(suite, runtime.resolve(), snapshot, Path(work), timeout)
        log = (Path(work) / (suite["id"] + ".log")).read_text()
        if result["status"] != "passed":
            raise ValueError(log[-8000:])
        compare(log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    replay(parser.parse_args().runtime)
