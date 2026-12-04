"""Compare live editor readbacks with the published, bounded Classic observations."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))
import fast


def recordings(name):
    cases = json.loads((DIRECTORY / f"cases/{name}.json").read_text())["cases"]
    original = json.loads((DIRECTORY / f"observations/smac-gog-{name}.json").read_text())["observations"]
    assert {row["id"] for row in original} == {case["id"] for case in cases}
    return [{(point["id"] if "id" in point else point["action"]["id"]):
             (point["paint"] if "paint" in point else point["locations"]) for point in row["output"]["trace"]}
            for row in original]


def replay(runtime):
    suite = next(row for row in fast.load_catalog(fast.DEFAULT_CATALOG)["suites"] if row["id"] == "scenario-editor")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        files = root / "scripts.json"
        files.write_text(json.dumps(fast.create_snapshot()))
        result = fast.run_suite(suite, runtime.resolve(), files, root, 120)
        output = (root / "scenario-editor.log").read_text()
        if result["status"] != "passed":
            raise ValueError(output[-6000:])

    def records(marker):
        return [json.loads(line.split(marker, 1)[1]) for line in output.splitlines() if marker in line]

    checked = 0
    expected = {}
    for case, ids in {
        "classic-scenario-edit-damage": ["damage-five-reread", "first-zero-reread", "damage-ten-reread",
                                         "damage-eleven-reread", "last-zero-reread"],
        "classic-scenario-edit-moves": ["moves-committed-reread", "moves-restored-reread"],
    }.items():
        trace, = recordings(case)
        for key in ids:
            expected[case, key] = [field["value"] for field in trace[key]["data"]["fields"]]
    actual = {(case, key): fields for case, key, fields in records("VEHICLE_READ ")}
    if actual != expected:
        raise ValueError(f"Vehicle data differ: {actual} != {expected}")
    checked += len(expected)
    expected = []
    for trace in recordings("classic-scenario-lurking"):
        expected.append([trace[key]["data"]["fields"][2]["value"]
                         for key in ("expiry-draft", "expiry-before-turn", "expiry-after-turn")])
    if records("LURKER_READ ") != expected:
        raise ValueError(f"Lurker countdown differs from {expected}")
    checked += len(expected)
    picker, = recordings("classic-movie-selector")
    expected = [[row["label"] for row in picker[key]["selector"]["rows"]]
                for key in ("ascent-focused", "next-page", "late-page", "list-end")]
    if records("MOVIE_PAGE ") != expected:
        raise ValueError("Visible movie names or page boundaries differ")
    checked += len(expected)
    def compare(marker, expected):
        actual = records(marker + " ")
        if actual != [expected]:
            raise ValueError(f"{marker}: candidate {actual} differs from {expected}")

    def mask(trace, checkpoint):
        return sum(1 << row["index"] for row in trace[checkpoint]["dialog"]["rows"] if row["checked"])

    creation, = recordings("classic-scenario-create-unit")
    compare("DESIGN_READ", [[row["label"] for row in creation[key]["design"]["rows"]]
                            for key in ("design-baseline", "design-page-down")])
    checked += 2
    morale, = recordings("classic-scenario-edit-unit")
    compare("MORALE_READ", [next(i for i, row in enumerate(morale[key]["morale"]["rows"]) if row["selected"])
                            for key in ("morale-applied-reread", "morale-baseline-reread")])
    checked += 2
    params, = recordings("classic-scenario-victory")
    rules, = recordings("classic-scenario-rules")
    values, = recordings("classic-scenario-values")
    compare("SETTING_READ", [mask(rules, "persist"), mask(params, "persist"),
                             params["persist-parameters"]["dialog"]["rows"][0]["entry"]["value"],
                             int(values["energy-final-gaia"]["dialog"]["value"]), int(values["year-final"]["dialog"]["value"])])
    checked += 5
    objectives, = recordings("classic-scenario-unit-objective")
    compare("OBJECTIVE_READ", [objectives[key]["objectives"]["achieved"]
                               for key in ("objectives-before-scout", "objectives-with-scout", "objectives-without-scout")])
    checked += 3
    minerals, = recordings("classic-scenario-base-minerals")
    population, = recordings("classic-scenario-base-population")
    compare("CITY_READ", [[int(minerals[key]["editor"]["value"]) for key in ("increase-reread", "restore-reread")],
                          [population[key]["population"]["population"] for key in ("population-increased", "population-restored")]])
    checked += 4
    rocky, = recordings("classic-map-rockiness")
    labels = {"FLAT & ARID": 1, "ROLLING & ARID": 2}
    compare("ROCKINESS_READ", [labels[rocky[key]["tile"]["conditions"]["label"]] for key in ("target", "after-place", "after-remove")])
    checked += 3
    terrain, = recordings("classic-map-file")
    loaded = terrain["load-ok"]["editor"]
    compare("MAP_READ", [int(loaded["mission_year"]["label"].split()[-1]), int("unit" in loaded)])
    checked += 2
    authored, = recordings("classic-scenario-file")
    compare("SCENARIO_FILE_READ", [mask(authored, "loaded-victory"), authored["loaded-count"]["dialog"]["rows"][0]["entry"]["value"]])
    checked += 2
    print(f"{checked}/{checked} editor checkpoint projections, {result['assertions']} candidate assertions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    replay(parser.parse_args().runtime)
