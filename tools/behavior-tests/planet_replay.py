"""Replay bounded planetary projections against the candidate WASM runtime."""
import argparse
import json
import re
from pathlib import Path
import tempfile

from fast import create_snapshot, run_suite

EVIDENCE = Path(__file__).parent / "state_trace"


def literal(value):
    """Emit the data-only fragment understood by GSE."""
    if isinstance(value, dict):
        return "{" + ",".join(key + ":" + literal(item) for key, item in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(literal, value)) + "]"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n") + "'"
    if isinstance(value, int):
        return str(value) if value >= 0 else f"(0-{abs(value)})"
    raise TypeError(value)


def records(suite):
    cases = json.loads((EVIDENCE / "cases" / f"{suite}.json").read_text())["cases"]
    observations = json.loads((EVIDENCE / "observations" / f"smacx-gog-2.0-{suite}.json").read_text())["observations"]
    expected = {item["id"]: item["output"]["checkpoints"] for item in observations}
    for case in cases:
        yield case["id"], case["input"]["fixture"], expected[case["id"]]


def sea_row(suite, fixture, checkpoints):
    state = checkpoints[-1]["state"]
    prepared = next(cp["state"] for cp in checkpoints if cp["id"] == "prepared")
    city = suite == "flooded-city"
    shore = suite == "flooded-shore"
    focus = [19, 67] if city else [21, 67]
    schedule = state["sea_level"]
    # Prepared heights are measured independently of the settled climate return.
    # The fixture authors contour 60 on land and 59 in the shelf. Initialize
    # their observed native center metres using the candidate map importer rule.
    targets = (fixture.get("shelf_tiles") or fixture.get("lowland_tiles") or [focus])
    contour = fixture.get("test_contour", fixture.get("city_contour", fixture.get("contour")))
    tiles = [[x, y, 10 if contour == 60 else -50 + (113*x + 217*y) % 50] for x, y in targets]
    sample = state["lowland_tiles"]["records"]
    population = next(b["population"] for b in state["bases"] if [b["x"], b["y"]] == [19, 67])
    key = "base:player:1:19:67:0"
    if city:
        # The world projection stores terrain class; the HUD meter readout
        # is measured on the map checkpoint before the city popup opens.
        map_view = next(cp["state"]["sea_level_presentation"] for cp in checkpoints if cp["id"] == "settled-map")
        depth = next(v["label"] for v in map_view["elements"].values() if v.get("label", "").startswith("DEPTH:"))
        height = -int(re.search(r"\d+", depth)[0])
    else:
        entries = state["sea_level_presentation"]["elements"]
        name = "depth" if "depth" in entries else "elevation"
        height = int(re.search(r"\d+", entries[name]["label"])[0]) * (-1 if name == "depth" else 1)
    focused = next(r for r in sample if r[1:3] == focus)
    return dict(tiles=tiles, shore=shore, city=city, population=fixture.get("population", 1),
                nutrients=fixture.get("nutrients", 0), dome=fixture.get("pressure_dome_preinstalled", False),
                pending=prepared["sea_level"]["pending"], progress=fixture["initial_progress"],
                expected=dict(schedule=[schedule[k] for k in ("sea_level", "pending", "progress")],
                              tiles=[[r[1], r[2], r[3] >> 5 < 3] for r in sample],
                              occupants=sum([unit["x"], unit["y"]] == focus and unit["owner"] == "player:1"
                                            for unit in state["units"]),
                              height=height, farm=bool(focused[9] & 0x8000), road=bool(focused[9] & 4),
                              population=population, dome=26 in state["ecology"]["cities"][key]["facility_ids"],
                              notices=[schedule["sea_level"]] if schedule["sea_level"] else []))


def projections():
    for suite in ("sea-level-turn", "sea-level-fall", "flooded-shore", "flooded-city"):
        for name, fixture, checkpoints in records(suite):
            yield name, "sea", sea_row(suite, fixture, checkpoints)
    for suite in ("ecology-compute", "ecology-positive"):
        for name, fixture, checkpoints in records(suite):
            state = checkpoints[-1]["state"]
            trace = state.get("ecology_computation_trace") or state["positive_ecology_trace"]
            events = trace["events"]
            calls = []
            for entry, write, result in zip(events, events[1:], events[2:]):
                if entry["kind"] != "minerals-entry":
                    continue
                calls.append(dict(raw=entry["mineral_intake"], rank=entry["tech_ranking"],
                                  worked=[bool(entry["worked_mask"] & (1 << bit)) for bit in range(21)],
                                  load=entry["damage"], expected=[write["adjusted_mineral_intake"], write["damage"], result["damage"]]))
            assert len(calls) == 4
            yield name, "minerals", dict(calls=calls, farms=[i in fixture["farm_bits"] for i in range(21)],
                                         preserve=fixture["centauri_preserve_installed"])
    for suite in ("ecology-bloom", "ecology-outbreak", "ecology-neutral-turn"):
        for name, fixture, checkpoints in records(suite):
            state = checkpoints[-1]["state"]
            history = state["ecology"]["faction_counters"]["player:1"]
            birth_state = checkpoints[0]["state"] if suite == "ecology-neutral-turn" else state
            births = sum(unit["owner"] == "player:0" for unit in birth_state["units"])
            followup = []
            if suite == "ecology-neutral-turn":
                for turn, cp in enumerate(checkpoints, start=2):
                    neutral = [u for u in cp["state"]["units"] if u["owner"] == "player:0"]
                    followup.append(dict(turn=turn, accumulator=cp["state"]["ecology"]["faction_counters"]["player:1"]["ecology_accumulator"], units=[[u["x"], u["y"], u["prototype_id"], u["movement_spent_thirds"]] for u in neutral]))
                fungus = True
            else:
                fungus = state["ecology_presentation"]["elements"].get("terrain", {}).get("label") == "XENOFUNGUS"
            yield name, "bloom", dict(tiles=[], shore=False, dome=False, population=1,
                                      clean=fixture.get("clean_minerals_input", 0), damage=fixture["ecological_damage_input"],
                                      births=births, followup=followup, fungus=fungus, expected_clean=history["clean_minerals_modifier"],
                                      accumulator=history["ecology_accumulator"])


    ui = EVIDENCE.parent / "ui"
    for suite in ("classic-coastal-elevation", "classic-natural-landmark"):
        case = json.loads((ui / "cases" / f"{suite}.json").read_text())["cases"][0]
        record = json.loads((ui / "observations" / f"smac-gog-{suite}.json").read_text())["observations"][0]["output"]
        rows = {r["id"]: r for r in record["trace"]}
        if suite == "classic-natural-landmark":
            staged = record["transitions"]["place"]
            yield case["id"], "landmark", dict(points=[[*r["xy"], 50 * (r["after"]["contour"] - 60) +
                                                         (10 if r["after"]["contour"] == 40 else (r["xy"][0] * 113 + r["xy"][1] * 217) % 50),
                                                         r["after"]["fungus"]] for r in staged], seed=case["input"]["seed"],
                                               center=case["input"]["target"], size=record["world"]["map_dimensions"])
        else:
            samples = []
            for key in ("initial-shelf", "target-raised-refreshed", "target-lowered-refreshed"):
                cells = rows[key]["neighborhood"]["tiles"]
                values = []
                for item in cells:
                    x, y = item["x"], item["y"]
                    band, contour = item["altitude_band"], item["contour"]
                    meters = 50 * (contour - 60) + (10 if contour <= band * 20 else (x * 113 + y * 217) % 50)
                    values.append([x, y, meters, 0 if band < 3 else item["rainfall"] + 1])
                samples.append(values)
            yield case["id"], "coast", dict(samples=samples, seed=case["input"]["seed"], center=case["input"]["target"], size=record["world"]["map_dimensions"])

    case = json.loads((ui / "cases" / "landmark-locations.json").read_text())["cases"][0]
    trace = json.loads((ui / "observations" / "smacx-gog-2.0-landmark-locations.json").read_text())["observations"][0]["output"]["trace"]
    named = {v["id"]: (v["native"]["landmarks"][0]["label"] if v["native"]["landmarks"] else "") for v in trace}
    ids = ("name-draft", "name-confirm", "erase-declined", "erase-confirmed", "reloaded")
    yield case["id"], "name_marker", dict(center=case["input"]["target"], name=case["input"]["label"], expected=[named[key] for key in ids])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--application", action="store_true", help="run application-only planetary checks")
    parser.add_argument("--match", default="", help="only run case IDs containing this text")
    args = parser.parse_args()
    sources = create_snapshot()
    script = "GLSMAC_data/tests/planet_projection.gls.js"
    lines = ["const probe = #include('./_planet_replay');", "const cases = [];"]
    selected = [("sunspot-duration-and-communications", "solar", {}), ("ecological-facility-unlocks", "facilities", {}),
                ("earned-research-and-eco-damage", "research_pressure", {})] if args.application else projections()
    for name, method, data in selected:
        if args.match not in name:
            continue
        lines.append(f"cases :+ {{name:'{name}',run:() => {{ probe.{method}({literal(data)}); }} }};")
    if len(lines) == 2:
        parser.error("no matching projections")
    lines.append("#include('./_behavior').group_staged(cases);")
    sources[script] = "\n".join(lines)
    suite = {"id": "planet-projection", "script": script, "domains": ["gameplay"], "evidence": "recorded projection"}
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / "scripts.json"
        snapshot.write_text(json.dumps(sources))
        result = run_suite(suite, args.runtime.resolve(), snapshot, tmp, 180)
    if result["status"] != "passed":
        raise SystemExit(result["log"] or result["reason"])
    print(f'{result["scenarios"]} planetary projections passed with {result["assertions"]} assertions')


if __name__ == "__main__":
    main()
