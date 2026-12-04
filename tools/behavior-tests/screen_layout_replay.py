"""Compare mounted candidate controls with twelve case-bound screen recordings.

Counts are individual rectangle, selection, text or state comparisons. A checkpoint
without a comparable mounted control is explicitly excluded from the checked total.
The mock display exposes widget configuration and actions; it does not rasterize.
"""
import argparse
import json
from pathlib import Path
import tempfile

from fast import ROOT, create_snapshot, run_suite
from protocol import canonical, fingerprint, probe_request

DIRECTORY = Path(__file__).resolve().parent
SCRIPT = "GLSMAC_data/tests/screen_layout.gls.js"
ROUTES = (
    "classic-city-production-locations", "classic-city-viewport", "crossfire-city-viewport",
    "classic-reports-viewport", "classic-social-locations", "classic-tutorial-preference",
    "audio-visual-locations", "crossfire-audio-visual-viewport", "base-locator-locations",
    "choose-production-locations", "production-queue-locations", "datalinks-locations",
)


def capture(runtime):
    with tempfile.TemporaryDirectory(prefix="screen-layout-") as directory:
        snapshot = Path(directory) / "snapshot.json"
        snapshot.write_text(canonical(create_snapshot()))
        suite = dict(id="screen-layout", domains=["ui"], evidence="glsmac-regression", script=SCRIPT)
        result = run_suite(suite, runtime.resolve(), snapshot, directory, 180)
        log = (Path(directory) / "screen-layout.log").read_text()
        if result["status"] != "passed":
            raise ValueError(log[-4000:])
    result = {}
    for line in log.splitlines():
        if " SCREEN_LAYOUT " in line:
            key, data = line.split(" SCREEN_LAYOUT ", 1)[1].split(" ", 1)
            if key in result:
                raise ValueError(f"duplicate capture {key}")
            result[key] = json.loads(data)
    return result


def compare_city(expected, actual):
    aliases = {"city-ok": "ok", "close-city": "ok"}
    for name in ("resource", "support", "psych"):
        aliases[name + "-tab"] = name
    for name in ("explore", "discover", "build", "conquer"):
        aliases["governor-" + name] = name
    for key, value in expected.items():
        name = aliases.get(key, key)
        if name in actual:
            bounds = value["bounds"] if isinstance(value, dict) else value
            yield key, bounds, actual[name]


def guide(expected, actual):
    for name, row in expected.items():
        bounds = row.get("bounds", row.get("plate_bounds"))
        yield name, bounds, actual[row["label"]]


def picker(cells, controls, selected, actual):
    yield "focus", selected, actual["focus"]
    if cells:
        yield "card count", len(cells), len(actual["cards"])
    for cell in cells:
        card = actual["cards"][cell["index"]]
        yield f"card {cell['index']}", cell["bounds"], card["bounds"]
        if cell.get("focus_outline"):
            yield "card focus outline", cell["focus_outline"], actual["outline"]
        option = cell.get("option") or cell
        yield f"title {cell['index']}", (option.get("label") or "").upper(), card["label"]
    for row in controls:
        name = row["label"]
        if isinstance(name, dict):
            name = name.get("text", name.get("label"))
        yield name, row["bounds"], actual["buttons"][name]


def checks(route, case_id, frame, captures):
    step = frame.get("id", frame.get("action"))
    if isinstance(step, dict):
        step = step["id"]
    loc = frame.get("locations", {})
    paint = frame.get("paint", {})
    size = 800 if route in {"classic-city-viewport", "crossfire-city-viewport"} else 1024
    city = captures[f"city-{size}"]
    if loc.get("view") == "map" and "buttons" in loc:
        for key in ("MENU", "COMMLINK"):
            yield key, loc["buttons"][key]["plate_bounds"], captures["map-1024"][key.lower()]
    if route in ("classic-reports-viewport", "classic-city-viewport") and step in ("map-loaded", "closed-map", "city-closed"):
        for el in loc["elements"]:
            if el["id"] in ("menu", "commlink"):
                button = captures["map-800"][el["id"]]
                if el["measurement"] == "glyph-pixels":
                    x, y, right, bottom = el["bounds"]
                    yield el["id"] + " contains caption", True, button[0] <= x < right <= button[2] and button[1] <= y < bottom <= button[3]
                else:
                    yield el["id"], el["bounds"], button
    if route == "classic-reports-viewport" and "headers" in loc:
        for row, (label, y) in zip(loc["headers"], captures["menu-headers"], strict=True):
            yield "header label", row["label"], label
            yield label + " top", row["bounds"][1], y
        if "child" in loc:
            yield "HQ cascade", loc["child"]["frame"], captures["menu-hq"]
    if route in {"classic-city-production-locations", "classic-city-viewport", "classic-tutorial-preference"}:
        if "selected_tab" in loc:
            transition = {"city-support": "0-1", "city-psych": "1-2", "city-resource": "2-0"}.get(step, "0-0")
            yield "displayed city tab", loc["selected_tab"].lower().removesuffix("-tab"), captures[f"tab-{size}-{transition}"]
        if loc.get("view") in ("city", "city-tour"):
            yield from compare_city(loc["controls"], city)
            if "guide" in loc:
                yield from guide(loc["guide"]["buttons"], captures[f"city-guide-{size}"])
        if "elements" in loc and route == "classic-city-viewport":
            yield from compare_city({e["id"]: e for e in loc["elements"] if e["role"] == "button"}, city)
        if "cards" in loc:
            name = "right" if step in ("production-key-right", "production-focus-energy") else "open"
            buttons = loc.get("buttons", {}).values() or [
                e for e in loc.get("elements", []) if e["id"] in {"help", "workshop", "confirm", "cancel"}]
            yield from picker(loc["cards"], buttons, loc["selected_index"], captures[f"choose-{size}-{name}"])
        if loc.get("view") == "basic":
            stage = {"preferences-open": "initial", "draft-disable": "draft",
                     "preferences-reopen": "canceled" if "cancel" in case_id else "applied"}[step]
            view = captures[f"game-1024-{stage}"]
            for name, control in loc["controls"].items():
                yield name, control["painted_bounds"], view["buttons"][name]
            for row in loc["rows"]:
                yield row["label"], row["checked"], view["checked"][row["label"]]
        if loc.get("view") in ("workshop", "workshop-guide"):
            for element in loc["elements"]:
                key = element["id"]
                if key.upper() in captures["workshop-ready"]:
                    yield key, element["bounds"], captures["workshop-ready"][key.upper()]
                elif key in ("tour-start", "tour-continue"):
                    yield key, element["bounds"], captures["workshop-guide"]["TOUR" if key == "tour-start" else "CONTINUE"]
        if route == "classic-tutorial-preference" and loc.get("view") == "map":
            if step == "workshop-done":
                yield "workshop closed", True, captures["workshop-done"]
            elif step in ("confirm-preferences", "cancel-preferences", "preferences-close"):
                phase = {"confirm-preferences": "apply", "cancel-preferences": "cancel", "preferences-close": "close"}[step]
                yield "preferences closed", False, captures["game-1024-" + phase]["shown"]
    elif route == "crossfire-city-viewport":
        if frame["view"] == "map":
            phase = "before" if step == "map" else "cancel"
            yield "queue visible", frame["native"]["queue_picker_visible"], captures["queue-800-" + phase]["shown"]
        if frame["view"] == "tutorial":
            yield from guide(paint["controls"], captures["city-guide-800"])
        if frame["view"] == "city":
            controls = paint["upper"]["controls"]
            yield from compare_city(controls, city)
            transition = {"city-support": "0-1", "city-psych": "1-2", "city-resource-restored": "2-0"}.get(step, "0-0")
            for name in ("resource", "support", "psych"):
                yield name + " tab", controls[name]["selected"], captures["tab-800-" + transition] == name
        if frame["view"] == "queue":
            queue = captures["queue-800-" + ("open" if step == "queue-open" else "scout")]
            yield from picker(paint["cards"], paint["controls"].values(), frame["native"]["picker"]["selected_index"], queue)
            yield "queue focus", [r["slot"] for r in paint["lower"]["queue_rows"] if r["selected"]], [queue["row"] + 1]
    elif route == "choose-production-locations" and frame["view"] == "picker":
        stage = {"open-picker": "open", "right": "right", "tab": "tab", "page-down": "page-down",
                 "pointer-scout": "scout", "reopen": "reopen"}[step]
        candidate = captures["choose-1024-" + stage]
        yield from picker(paint["cards"], paint["buttons"], frame["native"]["selected_index"], candidate)
        yield "option detail lines", [line for option in frame["native"]["options"] for line in option["details"]], candidate["details"]
    elif route == "production-queue-locations" and frame["view"] == "queue":
        stage = {"open-queue": "open", "select-scout": "scout", "insert-scout": "insert-scout",
                 "select-pod": "pod", "insert-pod": "insert-pod", "reopen-first-row": "reopen", "delete-first-row": "delete"}[step]
        queue = captures["queue-1024-" + stage]
        yield from picker([], frame["picker_paint"]["buttons"], frame["picker_native"]["selected_index"], queue)
        ids = {"SCOUT_PATROL": 2, "COLONY_POD": 0}
        yield "waiting projects", frame["queue"]["waiting"], [ids[k] for k in queue["waiting"]]
        yield "row focus", frame["queue_paint"]["focused_slot"], queue["row"] + 1
        yield "card focus", frame["picker_paint"]["card_focus_outline"], queue["outline"]
        expected = [line for option in frame["picker_native"]["options"] for line in option["details"]]
        yield "queue detail lines", expected, queue["details"]
    elif route in ("choose-production-locations", "production-queue-locations"):
        if route == "choose-production-locations":
            phase = {"initial-map": "before", "open-city": "before", "cancel": "cancel", "escape-picker": "escape", "escape-city": "escape"}[step]
            view = captures["choose-1024-" + phase]
            yield "picker visible", frame["native"]["visible"], view["shown"]
        else:
            phase = {"initial-map": "before", "open-city": "before", "accept-insertions": "accept-insertions",
                     "accept-deletion": "accept-deletion", "exit-city": "accept-deletion"}[step]
            view = captures["queue-1024-" + phase]
            yield "picker visible", frame["picker_native"]["visible"], view["shown"]
            ids = {"SCOUT_PATROL": 2, "COLONY_POD": 0}
            yield "committed queue", frame["queue"]["waiting"], [ids[k] for k in view["waiting"]]
    elif route == "classic-reports-viewport" and "report_icons" in loc:
        report = "headquarters" if step in ("energy-banks", "energy-returned") else "laboratories"
        for icon in loc["report_icons"]:
            i = icon["index"]
            yield f"icon {i}", icon["bounds"], captures[report]["icons"][i]
            yield f"selected {i}", icon["selected"], captures[report]["selected"][i]
        for el in loc["elements"]:
            if el["id"] in {"close", "datalinks"}:
                yield el["id"], el["bounds"], captures["report-footer"][el["id"].upper()]
    elif route == "classic-social-locations":
        view = captures["social-" + step]
        yield "shown", frame["view"] in ("tutorial", "social"), view["shown"]
        yield "save exists", frame["save_present"], view["saved"]
        if view["file"]:
            for el in loc.get("elements", loc.get("controls", [])):
                if el["id"] in {"ok", "cancel"}:
                    label = el["id"].upper()
                    if label == "OK" and step in ("save-open", "save-name"):
                        label = "SAVE"
                    yield el["id"], el["bounds"], view["file"]["buttons"][label]
                if el["id"] == "filename":
                    yield "filename field", el["bounds"], view["file"]["field"]
                if el["id"] == "filename-ink" and step in ("save-name", "load-open"):
                    yield "filename", el["label"], view["file"]["name"]
            if step == "load-summary":
                for key in ("year", "caption"):
                    yield key, True, loc[key]["label"] in view["file"]["labels"]
        for index, row in enumerate(loc.get("policies", [])):
            for cell in row["cells"]:
                selected = cell["selected_option"]
                if selected:
                    yield selected["label"], selected["plate_bounds"], view["buttons"][f"social-model-{index}-{cell['slot']}"]
        for row in loc.get("society", {}).get("ratings", []):
            key = row["label"]["label"].lower().strip(".")
            yield key, row["plate"], view["buttons"]["rating-" + key]
        for row in loc.get("controls", []) if frame["view"] == "tutorial" else []:
            yield row["label"], row["plate_bounds"], view["buttons"]["social-" + row["label"].lower()]
        for i, (name, row) in enumerate((n, loc["allocations"][n]) for n in ("economy", "psych", "labs") if "allocations" in loc):
            yield name, row["percent"], view["rates"][i]
            yield name + " locked", row["locked"], view["locks"][i]
            for action in ("increase", "decrease", "lock"):
                yield name + action, row[action], view["buttons"][f"social-{name}-{action}"]
        for row in loc.get("footer", []):
            yield row["label"], row["plate_bounds"], view["buttons"]["social-" + row["label"].lower()]
    elif route in {"audio-visual-locations", "crossfire-audio-visual-viewport"}:
        size = 800 if route.startswith("crossfire") else 1024
        stage = {"open": "initial", "toggle-blinks": "draft", "reopen": "canceled", "pending-cancel": "draft",
                 "reopen-canceled": "canceled", "pending-apply": "draft", "reopen-applied": "applied",
                 "pending-restore": "restore-draft", "reopen-restored": "restored"}.get(step)
        if frame["panel"] is not None:
            view = captures[f"audio-{size}-{stage}"]
            panel = frame["panel"]
            yield "window", panel["native_window_bounds"], view["window"]
            if "native_whole_unit_blinks" in frame:
                yield "committed blink", frame["native_whole_unit_blinks"], view["blink"]
            for key, row in panel["buttons"].items():
                label = row.get("label", key)
                yield key + " logical bounds", row["native_bounds"], view["buttons"][label]
            for row in panel["checkbox_list"]["rows"]:
                yield row["label"], row["checked"], view["checked"][row["label"]]
            for name, row in panel["sliders"].items():
                yield name + " slider", row["native_bounds"], view["sliders"][name]["bounds"]
                yield name + " gain", row["value"], view["sliders"][name]["value"]
        else:
            phase = {"initial": "before", "cancel": "cancel", "apply": "apply", "restore": "restore", "close": "close"}[step]
            view = captures[f"audio-{size}-{phase}"]
            yield "preferences closed", False, view["shown"]
            if "native_whole_unit_blinks" in frame:
                yield "committed blink", frame["native_whole_unit_blinks"], view["blink"]
    elif route == "base-locator-locations":
        navigation = captures["locator-camera-" + step]
        yield "camera target", frame["camera"]["target_tile_xy"], navigation["tile"]
        yield "locator visible", frame["view"] == "locator", navigation["locator"]
        if frame["view"] == "locator":
            for key, row in paint["buttons"].items():
                yield key, row["bounds"], captures["locator-controls"][row["label"]]
            stage = {"sort-size": "Size", "sort-distance": "Dist"}.get(step, "Name")
            row, = paint["rows"]
            yield "row bounds", row["bounds"], captures["locator-" + stage]["bounds"]
            yield "row label", row["name"]["text"] + " " + row["range_label"]["text"], " ".join(captures["locator-" + stage]["label"].split())
        if frame["view"] == "city":
            yield from compare_city(paint["elements"], city)
    elif route == "datalinks-locations" and frame["panel"] is not None:
        stage = {"datalinks-open": "open", "technologies": "technologies", "adaptive-economics": "economics",
                 "back-to-doctrine": "back1", "back-to-zone": "back2"}[step]
        view = captures["links-" + stage]
        panel = frame["panel"]
        for row in panel["category_controls"]:
            name = row["label"]
            yield name, row["bounds"], view["buttons"][name]
            yield name + " active", row["selected"], view["active"][name]
        for row in panel["footer"].values():
            yield row["label"], row["bounds"], view["buttons"][row["label"]]
        yield "article", panel["article"]["title"], view["title"]
        yield "article bounds", panel["article"]["bounds"], view["panes"][1]
        yield "library bounds", panel["library"]["bounds"], view["panes"][0]
    elif route == "datalinks-locations":
        yield "Datalinks closed", False, captures["links-before" if step == "first-city-map" else "links-close"]



def verify(captures):
    failures = 0
    for route in ROUTES:
        profile = "smac-gog-" if route.startswith("classic-") else "smacx-gog-2.0-"
        ui = DIRECTORY / "ui"
        cases = probe_request(json.loads((ui / "cases" / f"{route}.json").read_text()))
        evidence = json.loads((ui / "observations" / f"{profile}{route}.json").read_text())
        if evidence["suite_sha256"] != fingerprint(cases):
            raise ValueError(f"Case suite mismatch for {route}")
        total = count = checked = failed = 0
        for case, record in zip(cases["cases"], evidence["observations"], strict=True):
            if case["id"] != record["id"] or fingerprint(case) != record["case_sha256"]:
                raise ValueError(f"Case digest mismatch for {route}")
            for frame in record["output"]["trace"]:
                total += 1
                comparisons = list(checks(route, case["id"], frame, captures))
                if not comparisons:
                    raise ValueError(f"{route}/{frame.get('id', frame.get('action'))}: no candidate comparison")
                checked += 1
                for label, expected, actual in comparisons:
                    count += 1
                    if expected != actual:
                        failed += 1
                        print(f"FAIL {route} {frame.get('id', frame.get('action'))} {label}: {expected!r} != {actual!r}")
        if not count:
            raise ValueError(f"No candidate comparisons for {route}")
        print(f"{profile}{route}: {count-failed}/{count} fields, controls sampled at {checked}/{total} checkpoints")
        failures += failed
    return bool(failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/wasm/bin/GLSMAC.js")
    raise SystemExit(verify(capture(parser.parse_args().runtime)))
