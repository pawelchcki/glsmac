"""Compare Wave 12 world locations and UI layout with headless GLSMAC output.

The candidate worker receives scripts and a declared starting map. The Python
comparator alone reads the clean reference. Each counted comparison is one
tile triple, entity record, rectangle, point, order, or presence flag.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile

from fast import ROOT, create_snapshot, parse_output
from protocol import fingerprint, probe_request

DIRECTORY = Path(__file__).resolve().parent
SCRIPT = "GLSMAC_data/tests/w12_world_locations.gls.js"
STATE = ("base-operations-locations", "rendered-world-anchors", "world-locations")
UI = ("first-city-locations", "seeded-pod-landing-locations", "scout-patrol-locations",
      "map-grid-locations", "map-hud-locations", "ingame-menu-locations", "save-load-locations",
      "classic-landing-locations", "classic-menu-viewport", "crossfire-menu-viewport",
      "classic-random-map-setup-locations", "classic-faction-identity-locations")


def candidate(runtime, snapshot):
    with tempfile.TemporaryDirectory(prefix="world-layout-") as directory:
        if snapshot is None:
            snapshot = Path(directory) / "scripts.json"
            snapshot.write_text(json.dumps(create_snapshot()))
        request = {"runtime": str(runtime.resolve()), "script": SCRIPT, "snapshot": str(snapshot.resolve()),
                   "prefix": str(Path(directory) / "game")}
        result = subprocess.run(["node", str(DIRECTORY / "gse-worker.cjs")], cwd=ROOT, timeout=150,
                                input=json.dumps(request), text=True, capture_output=True, check=True)
    if "All tests passed." not in result.stdout:
        raise RuntimeError(result.stdout[-3000:] + result.stderr[-1000:])
    parse_output(result.stdout)
    rows = {}
    for line in result.stdout.splitlines():
        if "] WORLD_LAYOUT " in line:
            key, raw = line.split("] WORLD_LAYOUT ", 1)[1].split(" ", 1)
            if key in rows:
                raise ValueError(f"duplicate capture {key}")
            rows[key] = json.loads(raw)
    return rows


def reference(name):
    directory = DIRECTORY / ("state_trace" if name in STATE else "ui")
    suite = probe_request(json.loads((directory / "cases" / f"{name}.json").read_text()))
    edition = "smac-gog-" if name.startswith("classic-") else "smacx-gog-2.0-"
    record = json.loads((directory / "observations" / f"{edition}{name}.json").read_text())
    case, = suite["cases"]
    obs, = record["observations"]
    if (fingerprint(suite) != record["suite_sha256"] or obs["case_sha256"] != fingerprint(case)
            or obs["id"] != case["id"]):
        raise ValueError(f"{name}: case binding mismatch")
    return obs["output"]


def box(b, origin=(0, 0)):
    x = b.get("left", b.get("x")) + origin[0]
    y = b.get("top", b.get("y")) + origin[1]
    return [x, y, x + b["width"], y + b["height"]]


def sliding(c, r):
    locations = r["locations"]
    width = locations["size"][0]
    aliases = {"planet-size":"size-default","difficulty":"difficulty-default"}
    key = aliases.get(r["id"], r["id"])
    live = c[f"sliding{width}{key}"]
    for row, expected in zip(live,locations["buttons"],strict=True):
        yield "mounted menu face", row["bounds"],expected["plate_bounds"]
        yield "menu focus and label",(row["label"],row["selected"]),(expected["label"],expected["selected"])


def order(value):
    return {"NO_ORDERS": 0, "AUTOMATE": 24, "HOLD": 2}[value]


def comparisons(name, o, c, at):
    if name == "world-locations":
        # Tiles are immutable coordinate/address triples for this fixed map.
        tiles = [t for row in range(80) for t in c[f"tiles{row}"]]
        for r, k in zip(o["checkpoints"], ("ready", "held", "next"), strict=True):
            at(r)
            state = r["state"]
            for actual, ref in zip(tiles, state["world_locations"]["tiles"], strict=True):
                yield "tile address", actual, ref[:3]
            for group in ("bases", "units"):
                for actual, ref in zip(c[k][group], state[group], strict=True):
                    expected = [int(ref["owner"].split(":")[1]), ref["x"], ref["y"], ref["tile_offset_bytes"]]
                    yield group, actual[:4], expected
                    if group == "units":
                        yield "order", order(actual[4]), ref["order_code"]
    elif name == "rendered-world-anchors":
        for r, k in zip(o["checkpoints"], ("ready", "east"), strict=True):
            at(r)
            painted = r["state"]["rendered_map"]
            camera = painted["native_camera"]
            yield "camera pitch", c["projection"]["half"], camera["pixels_per_half_tile_xy"]
            target = c[k]["bases"][0][1:3]
            yield "camera view origin", [v-d for v,d in zip(target,c["projection"]["steps"])],camera["top_left_tile_xy"]
            for entity, group in zip(painted["elements"], ("bases", "units"), strict=True):
                live = c[k][group][0]
                yield "anchor tile and address", live[1:4], entity["tile_xy"] + [entity["tile_offset_bytes"]]
        before, after = [q["state"]["rendered_map"] for q in o["checkpoints"]]
        half_pitch = c["projection"]["half"]
        for i, group in enumerate(("bases", "units")):
            start, end = c["ready"][group][0], c["east"][group][0]
            displacement = [(end[axis+1]-start[axis+1])*half_pitch[axis] for axis in (0, 1)]
            yield "paint displacement with candidate pitch", displacement, [
                after["elements"][i]["bounds"][axis] - before["elements"][i]["bounds"][axis] for axis in (0, 1)]
    elif name == "base-operations-locations":
        g = c["reportLayout1024"]
        for live,r in zip(c["reportStates"],o["checkpoints"],strict=True):
            at(r)
            report = r["state"]["base_operations"]
            yield "visible",live["visible"],report["visible"]
            if report["visible"]:
                row = report["production_row"]
                yield "row selected",live["selected"],row["selected"]
                rgb = ",".join(str(k) for k in row["outline_rgb"])
                yield "row outline",live["border"],f"rgb({rgb}),1"
                yield "title",live["title"],report["title"]["text"]
                yield "city",live["city"],row["city"]["text"]
                yield "project",live["project"],row["project"]["text"]
                for key, region in (("heading-and-tabs", "title"), ("production-list", "list"), ("footer-inset", "footer")):
                    yield key, box(g[region]), report["panes"][key]
                for i, control in enumerate(report["controls"]):
                    if i < 3:
                        actual = box(g["tabs"][i], box(g["title"])[:2])
                    else:
                        actual = box(g["buttons"][i-3], box(g["footer"])[:2])
                    yield control["id"], actual, control["bounds"]
                row = report["production_row"]
                yield "row face", box(g["row"], box(g["list"])[:2]), row["outline_bounds"]
                yield "linked city tile", c["ready"]["bases"][0][1:3], row["tile_xy"]
    elif name == "first-city-locations":
        for r in o["trace"]:
            at(r)
            live = c["citizen-" + r["id"]]
            yield "current screen", live["screen"], r["screen"]
            yield "city title", live["title"], r["base_title"]
            yield "citizen draft", live["chooser"], r["chooser"]
            b = r["elements"]
            if r["screen"] == "city":
                layout = c["city1024"]
                for key, ids in (("tabs", ["resource-tab","support-tab","psych-tab"]),
                                 ("controls", ["governor-explore","governor-discover","governor-previous","governor",
                                               "governor-next","governor-build","governor-conquer"]),
                                 ("footer", ["rename","ok"])):
                    for item, id_ in zip(layout[key], ids, strict=True):
                        yield id_, box(item), b[id_]["bounds"]
            elif r["screen"] == "citizen":
                g = c["citizenChooser1024"]
                origin = box(g["window"])[:2]
                for id_, key in (("chooser-title-panel","title"),("chooser-message-panel","message"),
                                 ("job-ok","ok"),("job-cancel","cancel")):
                    yield id_, box(g[key], origin), b[id_]["bounds"]
                x, y, right, bottom = box(g["choices"], origin)
                yield "worker", [x,y,right,y+20], b["worker"]["bounds"]
                yield "doctor", [x,bottom-20,right,bottom], b["doctor"]["bounds"]
    elif name == "seeded-pod-landing-locations":
        for frame in o["trace"]:
            at(frame)
            if "asset_index" in frame:
                x,y,w,h = c[f"pod-frame-{frame['asset_index']}"]
                yield "frame origin", [x,y], frame["asset_origin"]
                yield "canvas", [x,y,x+w,y+h], frame["asset_rectangle"]
            elif "native_turn" in frame:
                turn = c["pod-native-turn" if frame["id"] == "planetfall" else "pod-first-city-turn"]
                yield "opening turn", turn, frame["native_turn"]
            elif "follows_all_samples" in frame:
                yield "prompt follows frames", c["pod-name-after-frames"], frame["follows_all_samples"]
            if "native_tile" in frame:
                yield "HQ tile", c["ready"]["bases"][0][1:3], frame["native_tile"]
    elif name == "scout-patrol-locations":
        for i, r in enumerate(o["trace"]):
            at(r)
            if "menu" in r:
                yield "action menu", c["menus"][4], r["menu"]["child"]["bounds"]
            if i < 3:
                scout = c["ready"]["units"][0]
                xy, native_order = scout[1:3], order(scout[4])
            else:
                x,y,value = c[f"patrol{i-3}"]
                xy, native_order = [x,y], order(value)
            scout, = [u for u in r["world"]["units"] if u["owner"] == 1]
            yield "patrol", xy+[native_order], [scout["x"],scout["y"],scout["order_code"]]
    elif name == "map-grid-locations":
        phases = iter([[False,False],[False,False],*c["grid"]])
        for r in o["trace"]:
            at(r)
            if "menu" in r:
                menu = c["menus"][3]
                yield "map menu", menu, r["menu"]["child"]["bounds"]
                for button in r["grid_controls"]:
                    y = menu[1]+20*button["index"]
                    yield "grid toggle", [menu[0],y,menu[2],y+20],button["bounds"]
            else:
                regular,bases = next(phases)
                yield "grid present",regular or bases,r["paint"]["changed"]["pixel_count"] > 0
                yield "base border present",bases,r["paint"]["red"]["pixel_count"] > 0
    elif name == "map-hud-locations":
        for i, r in enumerate(o["checkpoints"]):
            at(r)
            elems = {e["id"]:e for e in r["locations"]["elements"]}
            for key, item in c["hudButtons1024"].items():
                yield key, box(item), elems[key]["bounds"]
            value = c[("ready","held")[i]]["units"][0][4]
            yield "Scout order", value.replace("_"," "),elems["order"]["label"]
    elif name == "ingame-menu-locations":
        for headers,r in zip(c["headers"],o["trace"],strict=True):
            at(r)
            yield "visible header count", len(headers),len(r["headers"])
            for h,e in zip(headers,r["headers"],strict=True):
                yield "header",(h["bounds"],h["active"],h["label"]),(e["bounds"],e["active"],e["label"])
            if r["child"]:
                child = r["child"]
                rect = c["menus"][child["parent_index"]]
                yield "child plate",rect,child["bounds"]
                key = "left_menu_" + ("editor" if r["id"] == "edit-map" else r["id"])
                for actual,row in zip(c[key],child["rows"],strict=True):
                    yield "child row", actual, row["bounds"]
    elif name == "save-load-locations":
        g = c["fileSelector1024"]
        for r in o["checkpoints"]:
            at(r)
            elems = {e["id"]:e["bounds"] for e in r["locations"]["elements"]}
            if r["screen"] in ("save","load"):
                yield "file selector",box(g["outline"]),elems["visible-outline"]
                for key in ("filename","ok","cancel"):
                    yield key,box(g[key], box(g["outline"])[:2]),elems[key]
            else:
                summary = c["loadSummary1024"]
                origin = box(summary["outline"])[:2]
                yield "summary outline",box(summary["outline"]),elems["visible-outline"]
                for key, element in (("title","title-panel"),("portrait","portrait"),("details","summary-info")):
                    yield element,box(summary[key],origin),elems[element]
                for item,key in zip(summary["buttons"],("ok","cancel"),strict=True):
                    yield key,box(item,origin),elems[key]
    elif name in ("classic-random-map-setup-locations","classic-menu-viewport"):
        for r in o["trace"]:
            at(r)
            yield from sliding(c,r)
    elif name == "classic-faction-identity-locations":
        g = c["identityLayout1024"]
        for r in o["route"]:
            at(r)
            yield from sliding(c,r)
        for r in o["trace"]:
            at(r)
            l = r["locations"]
            if "faction_frame" in l:
                state = {"faction-gaian":"gaian","faction-hive":"hive","faction-gaian-restored":"gaian-up","identity-canceled":"gaian-back"}[r["id"]]
                yield "faction frame",c[state]["bounds"],l["faction_frame"]
                yield "selected faction row",c[state]["selected_index"],next(i for i,row in enumerate(l["rows"]) if row["selected"])
                yield "faction label",c[state]["selected"],[row["label"] for row in l["rows"] if row["selected"]]
                x,y,right,bottom = box(g["row"],box(g["faction"])[:2])
                for i,row in enumerate(l["rows"]):
                    yield "faction row", [x,y+i*g["rowPitch"],right,bottom+i*g["rowPitch"]],row["row_bounds"]
            else:
                yield "identity frame",c["identity-name"]["bounds"],l["identity_frame"]
                yield "native name",c["identity-name"]["value"],l["selected_name"]
    elif name == "classic-landing-locations":
        for r in o["route"]:
            at(r)
            places = r["locations"]
            if "faction_frame" in places:
                yield "Gaian roster", c["gaian"]["bounds"],places["faction_frame"]
                yield "selected faction",c["gaian"]["selected"],[row["label"] for row in places["rows"] if row["selected"]]
            elif "identity_frame" in places:
                yield "name panel", c["identity-name"]["bounds"],places["identity_frame"]
                yield "leader name",c["identity-name"]["value"],places["selected_name"]
            else:
                yield from sliding(c,r)
        for r in o["trace"]:
            at(r)
            l = r["locations"]
            if r["id"] == "map-after-close":
                for key, rect in c["hudButtons1024"].items():
                    yield key,box(rect),l["buttons"][key.upper()]["plate_bounds"]
            else:
                phase = "tour" if r["id"] == "guided-tour-offer" else r["id"]
                g = c[phase+"1024"]; origin = box(g["window"])[:2]
                if "frame" in l:
                    yield "dialog",box(g["window"]),l["frame"]
                for b in l["buttons"]:
                    key = "tour" if b["label"] == "TOUR" else "ok"
                    yield b["label"],box(g[key],origin),b["plate_bounds"]
    elif name == "crossfire-menu-viewport":
        for r in o["checkpoints"]:
            at(r)
            if r["state"]["kind"] != "sliding-menu":
                role = r["state"]["kind"] == "host-or-join"
                g = c["multi800"+str(role).lower()]
                x,y = (800-g["width"])//2,(600-g["height"])//2
                window, = [e for e in r["locations"]["elements"] if e["id"] == "window"]
                yield "multiplayer window",[x,y,x+g["width"],y+g["height"]],window["bounds"]
            elif r["id"] == "hotseat-submenu":
                heading,*rows = c["sliding800hotseat-submenu"]
                yield "submenu caption",heading["label"],r["state"]["caption"]
                for row,entry in zip(rows,r["locations"]["elements"][1:],strict=True):
                    yield "submenu choice",(row["label"],row["selected"]),(entry["label"],entry["selected"])
            else:
                k = "main" if r["id"] == "title" else "multi-focus"
                for row,e in zip(c[f"sliding800{k}"],r["locations"]["elements"],strict=True):
                    yield "title button",(row["label"],row["selected"]),(e["label"],e["selected"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT/"build/wasm/bin/GLSMAC.js")
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    c = candidate(args.runtime,args.snapshot)
    total = failed = 0
    for name in STATE+UI:
        tally = Counter()
        record = reference(name)
        frames = [r for key in ("route","trace","checkpoints") for r in record.get(key, [])]
        labels = {}
        for frame in frames:
            label = frame.get("id") or frame.get("checkpoint")
            if label is None:
                label = frame["action"]["id"]
            labels[id(frame)] = label
        current = None
        seen = set()
        def at(frame):
            nonlocal current
            current = id(frame)
        for prop, actual, expected in comparisons(name,record,c,at):
            if current is None:
                raise ValueError(f"{name}: unlabeled checkpoint")
            seen.add(current)
            tally["checks"] += 1
            if actual != expected:
                tally["failed"] += 1
                if tally["failed"] <= 4:
                    print(f"FAIL {name}/{prop}: {actual!r} != {expected!r}")
        if not tally["checks"]:
            raise ValueError(f"No candidate comparisons for {name}")
        missing = ", ".join(label for key,label in labels.items() if key not in seen)
        print(f"{name}: {tally['checks']-tally['failed']}/{tally['checks']} properties, "
              f"{len(seen)}/{len(frames)} checkpoints" + (f" (unverified: {missing})" if missing else ""))
        if missing:
            raise ValueError(f"{name}: candidate did not sample {missing}")
        total += tally["checks"]; failed += tally["failed"]
    print(f"{total-failed}/{total} headless properties; {failed} mismatches")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
