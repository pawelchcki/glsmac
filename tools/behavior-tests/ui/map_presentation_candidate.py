"""Replay mounted map controls and the frontend camera and mixer against clean measurements."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fast


def observations(name, directory=HERE):
    return [entry["output"] for entry in
            json.loads((directory / "observations" / (name + ".json")).read_text())["observations"]]


def replay(runtime):
    suite = next(s for s in fast.load_catalog(fast.DEFAULT_CATALOG)["suites"] if s["id"] == "map-presentation")
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        snapshot = work / "scripts.json"
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        result = fast.run_suite(suite, runtime.resolve(), snapshot, work, 120)
        output = (work / "map-presentation.log").read_text()
        if result["status"] != "passed":
            raise RuntimeError(output)

    def rows(tag):
        marker = "] " + tag + " "
        return [line.split(marker, 1)[1] for line in output.splitlines() if marker in line]

    pitches = {i: p for i, p in (map(int, row.split()) for row in rows("MAP_PITCH"))}
    steps = {(w, p): (x, y) for w, p, x, y in (map(int, row.split()) for row in rows("VIEW_STEPS"))}
    picks = {(x, y): [tx, ty] for x, y, tx, ty in (map(int, row.split()) for row in rows("WORLD_MAP_PICK"))}
    menu = {(w, i): bounds for w, i, *bounds in (map(int, row.split()) for row in rows("MAP_MENU_ROW"))}
    context = {(mode, int(i)): label for mode, i, label in (r.split(" ", 2) for r in rows("CONTEXT_ROW"))}
    gain = dict(map(int, row.split()) for row in rows("SFX_PERCENT"))

    compact = {t["id"]: t for t in observations("smacx-gog-2.0-crossfire-map-zoom")[0]["trace"]}
    cameras = [compact[key]["camera"] for key in ["map", "zoom-in", "zoom-zero", "zoom-out", "zoom-restored"]]
    state = HERE.parent / "state_trace"
    wide = observations("smacx-gog-2.0-map-zoom-locations", state)[0]["checkpoints"]
    for width, observed in [(800, cameras), (1024, [t["state"]["rendered_map"]["native_camera"] for t in wide])]:
        for i, camera in enumerate(observed):
            pitch = pitches[i]
            assert camera["pixels_per_tile_xy"] == [pitch, pitch // 2], camera
            expected = [n - d for n, d in zip(camera["target_tile_xy"], steps[width, pitch], strict=True)]
            assert camera["top_left_tile_xy"] == expected, camera

    pan = observations("smacx-gog-2.0-map-pan-locations", state)[0]["checkpoints"]
    east = list(map(int, rows("EDGE_PAN")[0].split()))
    recorded_pan = pan[1]["state"]["rendered_map"]["native_camera"]
    assert east == recorded_pan["target_tile_xy"]
    assert [n - d for n, d in zip(east, steps[1024, 96], strict=True)] == recorded_pan["top_left_tile_xy"]

    menus = observations("smac-gog-classic-menu-modes")
    detail = next(t for t in menus[0]["trace"] if t["action"]["id"] == "detailed-map")
    for width, cascade in [(1024, detail["locations"]["child"]), (800, compact["map-menu"]["menu"]["cascade"])]:
        for i in range(2, 8):
            assert menu[width, i] == cascade["rows"][i]["bounds"]
    minimap = observations("smacx-gog-2.0-crossfire-minimap-viewport")[0]["trace"]
    for step in (s for s in minimap if s["id"] in {"world-east", "world-north"}):
        assert picks[tuple(step["action"]["click"])] == step["camera"]["target_tile_xy"]
    assert len(picks) == 2
    frames = {(w, x, y): bounds for w, x, y, *bounds in
              (map(int, row.split()) for row in rows("MINIMAP_FRAME"))}
    wide_frames = observations("smacx-gog-2.0-minimap-pick-locations", state)[0]["trace"]
    frame_count = 0
    for width, trace in [(800, minimap), (1024, wide_frames)]:
        for step in trace:
            surface = step["surface"]
            if surface["measurement"] == "viewport-frame-pixels" and surface["painted_bounds"]:
                target = step["camera"]["target_tile_xy"]
                actual = frames[width, *target]
                assert actual == surface["painted_bounds"], (width, step["id"], actual, surface)
                frame_count += 1

    regions = {}
    for row in rows("REPORT_REGION"):
        width, key, *bounds = row.split()
        regions[int(width), key] = list(map(int, bounds))
    compact_report = next(t for t in observations("smacx-gog-2.0-crossfire-report-icons")[0]["trace"]
                          if t["id"] == "energy-banks")
    compact_bounds = {e["id"]: e["bounds"] for e in compact_report["locations"]["elements"]}
    wide_report = next(t for t in observations("smacx-gog-2.0-energy-banks-locations")[0]["trace"]
                       if t["id"] == "first-budget")
    wide_bounds = {k: v["bounds"] for k, v in wide_report["report"]["elements"].items()}
    for key, small, large in [("left","left-pane","expenditures-pane"),
                              ("middle","summary-pane","allocation-pane"),
                              ("right","right-pane","maintenance-pane")]:
        assert regions[800,key] == compact_bounds[small]
        assert regions[1024,key] == wide_bounds[large]

    tips = {key: list(map(int, coords.split())) for key, coords in
            (row.split(" ", 1) for row in rows("CITY_TIP"))}
    for t in observations("smacx-gog-2.0-first-city-tooltips")[0]["trace"]:
        if t["tooltip"]:
            assert tips[t["id"].split("-")[1].upper()] == t["tooltip"]["bounds"]

    lab_cards = {w: bounds for w, *bounds in (map(int, row.split()) for row in rows("LAB_CARD"))}
    lab_links = {(w, i): bounds for w, i, *bounds in (map(int, row.split()) for row in rows("LAB_LINK"))}
    compact_lab = next(t for t in observations("smacx-gog-2.0-crossfire-report-icons")[0]["trace"]
                       if t["id"] == "laboratory")
    small = {e["id"]: e["bounds"] for e in compact_lab["locations"]["elements"]}
    large = next(t["elements"] for t in observations("smacx-gog-2.0-laboratory-locations")[0]["trace"]
                 if t["id"] == "laboratory-open")
    assert lab_cards[800] == small["technology-card"]
    assert lab_cards[1024] == large["research-card"]["bounds"]
    for i, key in enumerate(["centauri-empathy", "ecological-engineering", "field-modulation"]):
        assert lab_links[800, i] == small[key], (key, lab_links[800, i], small[key])
    for i, key in enumerate(["secrets", "gene-splicing"]):
        assert lab_links[1024, i] == large[key]["bounds"]

    checked = set()
    for t in observations("smac-gog-classic-context-menu-locations")[0]["trace"]:
        loc = t["locations"]
        if "anchor" in loc and "rows" in loc:
            mode = "detailed" if len(loc["rows"]) == 24 else "simple"
            for row in loc["rows"]:
                if row.get("label") is not None:
                    key = (mode, row["index"])
                    assert context[key] == row["label"], (key, context[key], row["label"])
                    checked.add(key)
    assert checked == set(context) and len(checked) > 30

    rules = {key: value for key, value in (r.split() for r in rows("RULE_CHECKS"))}
    for t in observations("smac-gog-classic-custom-rules-locations")[0]["trace"]:
        if t["id"] in {"custom-rules-open", "survey-unchecked", "standard-rules-restored"}:
            actual = rules["reset" if t["id"] == "standard-rules-restored" else t["id"]]
            assert actual == "".join("1" if r["checked"] else "0" for r in t["locations"]["rows"])
    assert rules["reset"] == rules["custom-rules-open"]

    audio = observations("smacx-gog-2.0-sfx-gain")
    for record, level in zip(audio, [95, 23, 23, 0], strict=True):
        band = record["relative_peak_percent_band_start"]
        assert gain[level] // 10 * 10 == band
    print(f"{len(wide) + len(cameras)} camera pitch/origin checkpoints, 1 edge pan, 12 Map row bounds, "
          f"2 World Map picks, {frame_count} frame bounds, 6 report panes, 7 laboratory card/link bounds, 2 tooltip shells, {len(checked)} context rows, 4 mixer gain bands and 18 custom rules matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    replay(parser.parse_args().runtime)
