"""Replay six native widget traces through the display-free production handlers.

Base Window and Datalinks share the declared 40 x 80 world that supplies their
UI game object. At each checkpoint check the complete player, city and unit
inventory exposed by world_view, including research, locations and population.
The projection omits faction prose, city stores and worked masks, native record
IDs, damage and order codes. Paint checks here compare logical control geometry.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from fast import ROOT, create_snapshot
from media_trace_replay import check_world
from protocol import fingerprint, probe_request

DIRECTORY = Path(__file__).resolve().parent
ROUTES = ("base-window", "datalinks", "lower-hud", "map", "preferences", "social-engineering")
GEOMETRY = ("id", "kind", "parent", "local_bounds", "viewport_bounds")


def reference(route):
    name = route + "-widget-tree"
    cases = json.loads((DIRECTORY / "ui/cases" / (name + ".json")).read_text())
    suite = probe_request(cases)
    record = json.loads((DIRECTORY / "ui/observations" / ("smacx-gog-2.0-" + name + ".json")).read_text())
    case, = suite["cases"]
    observation, = record["observations"]
    if (record["suite_sha256"], observation["id"], observation["case_sha256"]) != (
            fingerprint(suite), case["id"], fingerprint(case)):
        raise ValueError(f"{name}: case binding mismatch")
    return observation["output"]


def capture(runtime, directory):
    snapshot = directory / "scripts.json"
    snapshot.write_text(json.dumps(create_snapshot()))
    request = {"runtime": str(runtime.resolve()), "script": "GLSMAC_data/tests/_widget_registry_replay.gls.js",
               "snapshot": str(snapshot), "prefix": str(directory / "game")}
    run = subprocess.run(["node", str(DIRECTORY / "gse-worker.cjs")], input=json.dumps(request),
                         text=True, capture_output=True, timeout=120, cwd=ROOT)
    if run.returncode or "All tests passed." not in run.stdout:
        raise RuntimeError(run.stdout[-3000:] + run.stderr[-3000:])
    return run.stdout


def aliases(rows, route):
    """The captures use different naming scopes for the same retained objects."""
    ids = {None: None}
    kinds = {}
    for w in rows:
        key, owner = w["id"], w["parent"]
        name = key
        kind = w["kind"]
        if route == "map":
            if key in ("city", "datalinks", "social-engineering") or (
                    owner is not None and ids[owner].startswith("map/child-")):
                name = f"{ids[owner]}/child-{w['registry_index']}"
                kind = "native-win"
        elif route in ("base-window", "preferences", "social-engineering", "datalinks") and owner != "lower-hud":
            for prefix in ("city/", "preferences/", "social/", "datalinks/"):
                name = name.removeprefix(prefix)
        if route == "lower-hud" and (key.startswith("category-") or key.endswith("-lock")):
            name = f"lower-hud/child-{w['registry_index']}"
            kind = "native-win" if key.endswith("-lock") else "flat-button"
        if route == "datalinks" and (key.startswith("lower-hud/") or key.endswith("-lock")):
            name = f"{ids[owner]}/child-{w['registry_index']}"
            if key.endswith("-lock"):
                kind = "native-win"
        ids[key], kinds[key] = name, kind
    return ids, kinds


def normalized(rows, route, stable=None):
    ids, kinds = aliases(rows, route) if stable is None else stable
    result = []
    for w in rows:
        key, owner = w["id"], w["parent"]
        row = dict(w, id=ids.get(key, key), parent=ids.get(owner, owner), kind=kinds.get(key, w["kind"]))
        if route == "lower-hud":
            for prop in ("selected", "column", "row", "label"):
                row.pop(prop, None)
        if route == "datalinks" and rows[0]["id"] == "datalinks":
            row["registry_bounds"] = row.pop("viewport_bounds")
        result.append(row)
    return result


class Checks:
    def __init__(self):
        self.passed = 0
        self.failures = []

    def eq(self, name, actual, expected):
        if actual == expected:
            self.passed += 1
        else:
            self.failures.append(name)
            print(f"  FAIL {name}: actual {str(actual)[:280]}, expected {str(expected)[:280]}")



def compare(route, frames, output):
    checks = Checks()
    catalog = {}
    expected_geometry = {n["id"]: n for n in output.get("widgets", [])}
    stable = None
    trace = output["trace"]
    checks.eq("checkpoints", list(frames), [s.get("id", s.get("action")) for s in trace])
    for step in trace:
        name = step.get("id", step.get("action"))
        frame = frames[name]
        trees = frame["trees"]
        root = {"lower-hud": "lower-hud", "map": "map", "preferences": "preferences", "datalinks": "datalinks",
                "base-window": "city", "social-engineering": "social-engineering"}[route]
        raw = trees[root]
        if stable is None and route in ("lower-hud", "map"):
            stable = aliases(raw, route)
        nodes = normalized(raw, route, stable)
        by_id = {n["id"]: n for n in nodes}
        def eq(field, actual, expected):
            checks.eq(name + "/" + field, actual, expected)
        def compare_nodes(label, actual, expected):
            eq(label + "/order", [n["id"] for n in actual], [n["id"] for n in expected])
            for i, (a, b) in enumerate(zip(actual, expected)):
                eq(f"{label}/{i}/{b['id']}", a, b)
        if route in ("base-window", "datalinks"):
            world = frame["details"]["world"]
            check_world(checks, name + "/world", output["world"], world)
            eq("world map", world["map"], output["world"]["map"])
            eq("world turn", world["turn"], output["world"]["turn"])
        if "modal_state" in step:
            eq("modal", int(frame["status"]["modal"]), step["modal_state"])
        if route in ("map", "lower-hud"):
            for node in nodes:
                geometry = {key: node[key] for key in GEOMETRY}
                catalog.setdefault(node["id"], geometry)
                eq("geometry/" + node["id"], geometry, expected_geometry.get(node["id"]))
            eq("order", list(by_id), step["registry_order"])
            for state, field in (("locally_visible", "local_visible"), ("subtree_visible", "subtree_visible")):
                eq(state, [n["id"] for n in nodes if n[field]], step[state])
            render = step.get("render_checks", step.get("painted_controls"))
            for key, rect in render.items():
                if key != "screen-label":
                    eq("paint bounds " + key, by_id[key]["viewport_bounds"], rect)
            if step.get("surface_paint", {}).get("id") == "detail-map":
                eq("detail grid", by_id["detail-map"]["viewport_bounds"], step["surface_paint"]["bounds"])
        elif route == "datalinks":
            registry = step["registry"]
            dialog = step["dialog"]
            details = frame["details"]
            eq("dialog visibility", details["visible"], dialog["visible"])
            if dialog["visible"]:
                for key in ("article", "category", "history"):
                    eq("dialog " + key, details[key], dialog[key])
                eq("library rows", details["visible_rows"], dialog["list"]["visible_rows"])
            eq("modal", int(frame["status"]["modal"]), registry["modal_state"])
            compare_nodes("content", nodes, registry["content"]["widgets"])
            hud = normalized(trees["lower-hud"], route)
            compare_nodes("hud", hud, registry["lower_hud_widgets"])
            if step["paint"]:
                for hit in step["paint"]["category_controls"]:
                    button = next(n for n in hud if n["id"] == f"category-{hit['column']}-{hit['row']}")
                    eq("category " + button["id"], [button[k] for k in ("viewport_bounds", "selected", "label")],
                       [hit[k] for k in ("bounds", "selected", "label")])
                for key, hit in step["paint"]["footer"].items():
                    eq("paint " + key, by_id[key]["registry_bounds"], hit["bounds"])
                graph = step["paint"]["article"]["graph"]
                if graph:
                    eq("paint links", sorted(n["registry_bounds"] for n in nodes if n["kind"] == "technology-link"),
                       sorted(graph["left_controls"] + graph["right_controls"]))
        else:
            compare_nodes("subtree", nodes, step.get("widgets", step.get("nodes")))
            if route == "base-window":
                eq("map slot", frame["status"]["slots"][root], step["map_owner_slot"])
                eq("picker", frame["status"]["picker"], step["picker_visible"])
                eq("city project", frame["details"]["project"], {1: "FORMERS"}.get(step["production"]["project_id"]))
                for key in ("name", "queue_size"):
                    eq("city " + key, frame["details"][key], step["production"][key])
                for key, expected in step["paint"].items():
                    rect = by_id[key]["viewport_bounds"]
                    if key in ("governor", "governor-explore", "governor-discover", "governor-build", "governor-conquer"):
                        rect = [rect[0]+1, rect[1]+1, rect[2]-1, rect[3]-1]
                    eq("button face " + key, rect, expected)
            elif route == "preferences":
                for key, rect in step["painted_button_bounds"].items():
                    eq("paint " + key, by_id[key]["viewport_bounds"], rect)
            else:
                eq("policy draft", frame["details"]["draft"], step["draft"])
                eq("allocation locks", dict(zip(("economy", "psych", "labs"), frame["details"]["locks"])), step["allocation_locks"])
                hud = trees["lower-hud"]
                eq("allocation owner count", len(hud), step["allocation_owner_entry_count"])
                eq("allocation owner", hud[0], step["allocation_owner"])
                eq("map slot", frame["status"]["slots"][root], step["map_registry_index"])
                allocation = [n for n in hud if n["id"].endswith(("-lock", "-increase", "-decrease"))]
                compare_nodes("allocation", allocation, step["allocation_widgets"])
                eq("selected models", frame["status"]["selected"], step["selected_policies"])
                if step["paint"]:
                    for key, hit in step["paint"]["buttons"].items():
                        eq("paint " + key, by_id[key]["viewport_bounds"], hit["bounds"])
                        if "highlighted" in hit:
                            eq("highlight " + key, key in frame["status"]["selected"], hit["highlighted"])
                    for n in allocation:
                        channel, role = n["id"].split("-")
                        eq("paint " + n["id"], n["viewport_bounds"], step["paint"]["allocation"][channel][role])
    if catalog:
        checks.eq("catalog ordering", list(catalog), [n["id"] for n in output["widgets"]])
        for node in output["widgets"]:
            checks.eq("catalog/" + node["id"], catalog[node["id"]], node)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/wasm/bin/GLSMAC.js")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="widget-registry-") as directory:
        stdout = capture(args.runtime, Path(directory))
    return verify(stdout)


def verify(stdout):
    routes = {}
    for line in stdout.splitlines():
        if "WIDGET_REGISTRY {" in line:
            frame = json.loads(line.split("WIDGET_REGISTRY ", 1)[1])
            group = routes.setdefault(frame["route"], {})
            if frame["step"] in group:
                raise ValueError("Duplicate candidate frame")
            group[frame["step"]] = frame
    if set(routes) != set(ROUTES):
        raise ValueError(f"Incomplete candidate routes: {list(routes)}")
    failures = 0
    for route in ROUTES:
        result = compare(route, routes[route], reference(route))
        failures += len(result.failures)
        print(f"{route}: {len(routes[route])} checkpoints, {result.passed} comparisons passed, {len(result.failures)} failed")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
