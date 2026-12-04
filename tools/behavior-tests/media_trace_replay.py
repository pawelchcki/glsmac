"""Replay the six media recordings with the production WASM UI, actors and mixer."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from fast import ROOT, create_snapshot
from protocol import fingerprint, probe_request

DIRECTORY = Path(__file__).resolve().parent
UI = DIRECTORY / "ui"
SCRIPT = "GLSMAC_data/tests/media_recording.gls.js"
NAMES = ("original-main-audio", "individual-audio", "technology-voice",
         "opening-movie-request", "title-credits", "whole-scout-blink")


def commands(name, data):
    if name == "opening-movie-request":
        disabled = str(data["opening_movie_disabled"]).lower()
        body = f"#print('MOVIE_EVENTS ' + test.opening_movie_events({disabled},true));"
        return body + (" replay.title('');" if data["opening_movie_disabled"] else "")
    if name == "title-credits":
        assert data["dismiss"] in {"escape", "mouse"}
        return f"replay.title('{data['dismiss']}');"
    if name == "technology-voice":
        actions = data["checkpoints"][:data["checkpoints"].index("accept-settings") + 1]
        return f"replay.research(replay.audio('voice',{actions!r}));"
    if name == "original-main-audio":
        return f"replay.audio('main',{['map-original', *data['actions']]!r});"
    return f"replay.audio('map',{data['checkpoints']!r});"


def execute(runtime, snapshot, directory, source):
    snapshot[SCRIPT] = "const replay = #include('./_media_replay');\n" + source
    frozen = directory / "scripts.json"
    frozen.write_text(json.dumps(snapshot))
    request = dict(runtime=str(runtime), script=SCRIPT, snapshot=str(frozen), prefix=str(directory / "game"))
    p = subprocess.run(["node", str(DIRECTORY / "gse-worker.cjs")], input=json.dumps(request),
                       text=True, capture_output=True, timeout=150, cwd=ROOT)
    if p.returncode or "All tests passed." not in p.stdout or "TEST FAILED" in p.stdout:
        raise RuntimeError((p.stdout + p.stderr)[-3000:])
    result = {}
    for line in p.stdout.splitlines():
        if "MEDIA_ROW {" in line:
            row = json.loads(line.split("MEDIA_ROW ", 1)[1])
            if row["id"] in result:
                raise ValueError(f"Duplicate candidate checkpoint {row['id']}")
            result[row["id"]] = row
        elif "MOVIE_EVENTS {" in line:
            result["movie"] = json.loads(line.split("MOVIE_EVENTS ", 1)[1])
    return result


class Comparisons:
    def __init__(self):
        self.passed = 0
        self.failed = []

    def eq(self, label, actual, expected):
        if actual == expected:
            self.passed += 1
        else:
            self.failed.append(f"{label}: got {actual!r}, expected {expected!r}")


def check_panel(c, tag, ref, live):
    c.eq(tag + "/visible", live is not None, ref is not None)
    if ref is None or live is None:
        return
    buttons = ref.get("buttons", ref)
    for name, button in buttons.items():
        key = button.get("label", name)
        actual = live["buttons"].get(key, {})
        c.eq(f"{tag}/{key}/rect", actual.get("bounds"), button["native_bounds"])
        c.eq(f"{tag}/{key}/selected", actual.get("active"), button["selected"])
    if "sliders" in ref:
        c.eq(tag + "/checks", live["checks"], [[r["label"], r["checked"]] for r in ref["checkbox_list"]["rows"]])
        wanted = [ref["sliders"][key] for key in ("MAIN", "VOICE", "SFX", "MUSIC")]
        c.eq(tag + "/sliders", live["sliders"], [dict(bounds=r["native_bounds"], range=r["range"], value=r["value"]) for r in wanted])


def check_world(c, tag, expected, actual):
    # Faction resource stems differ from candidate engine identifiers.
    ids = {"UNIV": "UNIVERSITY", "MORGAN": "MORGANITES", "BELIEVE": "BELIEVERS", "PEACE": "PEACEKEEPERS"}
    players = [[r["id"], r["is_human"], ids.get(r["faction_filename"], r["faction_filename"]),
                r["owned_tech_ids"], r["research_target"], r["research_accumulated"]] for r in expected["players"]]
    bases = [[r["owner"], r["x"], r["y"], r["population"]] for r in expected["bases"]]
    units = [[r["owner"], r["prototype_name"], r["x"], r["y"], r["movement_spent"], r["work"]]
             for r in expected["units"]]
    for key, rows in (("players", players), ("bases", bases), ("units", units)):
        c.eq(tag + "/" + key, sorted(actual[key]), sorted(rows))


def check_menu(c, tag, expected, actual):
    c.eq(tag + "/labels", actual["entries"], expected["entries"])
    c.eq(tag + "/selection", actual["selected"], expected["selected"])


def compare(c, name, output, actual):
    visited = set()
    sampled = 0
    for ref in output["trace"]:
        tag = ref["id"]
        if name == "opening-movie-request":
            events = actual["movie"]["events"]
            sampled += tag != "opening-runtime-fault"
            if tag in {"opening-file-lookup", "opening-file-found"}:
                i = 0 if tag.endswith("lookup") else 1
                if i == 0:
                    c.eq(tag + "/lookup-and-request", len(events), 2)
                event = events[i]
                c.eq(tag, [event["kind"], event["target"]], [["media.lookup", "media.request"][i], ref["path"]])
                if i == 1:
                    c.eq(tag + "/found", event["data"].get("found"), True)
            elif tag == "title-menu-without-lookup":
                c.eq(tag, len(events), ref["opening_file_lookup_count"])
                check_menu(c, tag, ref["surface"], actual["title"])
                visited.add("title")
            elif tag != "opening-runtime-fault":
                raise ValueError(f"Unexpected opening checkpoint {tag}")
            visited.add("movie")
            continue
        sampled += 1
        row = actual[tag]
        visited.add(tag)
        if name == "technology-voice":
            if "target" in row:
                world = ref["original_world"]
                human, = [player for player in world["players"] if player["is_human"]]
                c.eq(tag + "/research-turn", row["turn"], world["turn"])
                c.eq(tag + "/research-target", row["target"], human["research_target"])
                labels = [r["label"] for r in ref["locations"]["elements"]]
                if tag in {"research-goals", "next-goals", "choose-mobility", "monument-gallery"}:
                    observed = {label.upper() for label in row["labels"]}
                    for label in ("APPLIED PHYSICS", "DOCTRINE: MOBILITY", "BACK", "CLOSE"):
                        c.eq(tag + "/" + label, label in observed, label in labels)
            elif "locations" in ref and row["panel"] is not None:
                rows = ref["locations"]["elements"]
                c.eq(tag + "/checkboxes", row["panel"]["checks"],
                     [[r["label"], r["selected"]] for r in rows if r["role"] == "checkbox"])
        if "surface" in ref:
            check_menu(c, tag, ref["surface"], row)
        if "paint" in ref:
            paint = ref["paint"]
            ys = row["ys"]
            c.eq(tag + "/direction", "up" if all(b < a for a, b in zip(ys, ys[1:])) else "other", paint["direction"])
            crossed = [next((i for i,y in enumerate(ys) if x0 <= row["x"] < x1 and y0 <= y < y1), -1)
                       for x0,y0,x1,y1 in paint["heading_band_bounds"]]
            c.eq(tag + "/bands", 0 <= crossed[0] < crossed[1], True)
        if "world" in row:
            expected = ref.get("original_world", output.get("world"))
            if "world_state" in ref:
                expected = expected[ref["world_state"]]
            check_world(c, tag, expected, row["world"])
        if "panel_controls" in ref or "panel" in ref:
            check_panel(c, tag, ref.get("panel_controls", ref.get("panel")), row["panel"])
        if "whole_unit_blinks" in ref:
            c.eq(tag + "/whole", row["whole"], ref["whole_unit_blinks"])
            for key, value in row["camera"].items():
                c.eq(tag + "/camera/" + key, value, ref["camera"][key])
            frames = json.loads(row["frames"])
            for state, original, badge in zip(frames, ("common_frame", "alternate_frame"), (True, False), strict=True):
                c.eq(tag + "/" + original + "/body", state["body"], ref[original]["highlight_pixels"] > 0)
                c.eq(tag + "/" + original + "/badge", state["badge"], badge)
        if ref.get("virtual_output"):
            pcm = ref["virtual_output"]["pcm"]
            if name == "technology-voice":
                c.eq(tag + "/voice-request", "Applied Physics" in row["request"], pcm != "silence")
                c.eq(tag + "/voice-pcm", "signal" if row["peak"] >= 128 else "silence" if row["peak"] == 0 else "unclassified", pcm)
                c.eq(tag + "/report", row["surface"], {"ready-for-breakthrough":"", "physics-breakthrough":"research_breakthrough",
                     "next-goals":"research", "choose-mobility":"research_monument", "monument-gallery":"research_monument"}[tag])
            else:
                window = row["window"]
                n, active, peak = window["samples"], window["above_floor"], window["peak"]
                c.eq(tag + "/one-second-at-mixer-rate", n, 22050)
                if peak == 0:
                    measured = "silence"
                elif peak >= 128 and n // 2 <= active:
                    measured = "sustained-signal"
                elif peak >= 128 and 512 <= active < n // 5:
                    measured = "short-signal"
                else:
                    measured = "unclassified"
                if pcm == "signal" and measured.endswith("-signal"):
                    measured = "signal"
                c.eq(tag + "/pcm", measured, pcm)
    if visited != set(actual):
        raise ValueError(f"Unexpected candidate rows {set(actual) - visited}")
    return sampled, len(output["trace"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/wasm/bin/GLSMAC.js")
    parser.add_argument("--only", choices=NAMES)
    args = parser.parse_args()
    snapshot = create_snapshot()
    total = Comparisons()
    with tempfile.TemporaryDirectory(prefix="media-replay-") as tmp:
        for name in (NAMES if not args.only else (args.only,)):
            source = probe_request(json.loads((UI / "cases" / f"{name}.json").read_text()))
            observation = json.loads((UI / "observations" / f"smacx-gog-2.0-{name}.json").read_text())
            if fingerprint(source) != observation["suite_sha256"]:
                raise ValueError(f"Case suite mismatch {name}")
            c = Comparisons()
            measured = frames = 0
            for case, record in zip(source["cases"], observation["observations"], strict=True):
                if case["id"] != record["id"] or fingerprint(case) != record["case_sha256"]:
                    raise ValueError(f"Case mismatch {case['id']}")
                live = execute(args.runtime.resolve(), snapshot, Path(tmp), commands(name, case["input"]))
                matched, size = compare(c, name, record["output"], live)
                measured += matched
                frames += size
            total.passed += c.passed
            total.failed.extend(c.failed)
            print(f"{name}: {c.passed}/{c.passed + len(c.failed)} projection comparisons, {measured}/{frames} checkpoints sampled", flush=True)
            for message in c.failed[:15]:
                print("FAIL", message)
    print(f"{total.passed} passed, {len(total.failed)} failed")
    return int(bool(total.failed))


if __name__ == "__main__":
    raise SystemExit(main())
