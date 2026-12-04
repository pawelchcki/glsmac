"""Compare home-bound and unbound convoy intake deltas to the recorded city ledger."""

import argparse
import json
from pathlib import Path
import tempfile

import fast


def replay(runtime):
    directory = Path(__file__).parent
    suite = next(row for row in fast.load_catalog(fast.DEFAULT_CATALOG)["suites"]
                 if row["id"] == "base-unit-logistics")
    with tempfile.TemporaryDirectory() as work:
        snapshot = Path(work) / "scripts.json"
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        result = fast.run_suite(suite, runtime.resolve(), snapshot, Path(work), 120)
        log = (Path(work) / "base-unit-logistics.log").read_text()
        if result["status"] != "passed":
            raise ValueError(log)
    actual = {}
    support = {}
    routes = {}
    editor_choices = []
    editor_rosters = []
    menu = []
    for line in log.splitlines():
        if "EDITOR_HOME " in line:
            editor_choices.append(json.loads(line.split("EDITOR_HOME ", 1)[1]))
        if "EDITOR_ROSTER " in line:
            editor_rosters.append(int(line.split("EDITOR_ROSTER ", 1)[1]))
        if "ROSTER_MENU " in line:
            menu = [label.upper() for label in json.loads(line.split("ROSTER_MENU ", 1)[1])]
        if "SUPPORT_SAMPLE " in line:
            step, units, consumption, stationed = line.split("SUPPORT_SAMPLE ", 1)[1].split()
            support[step] = int(units), int(consumption), int(stationed)
        if "CRAWLER_ROUTE " in line:
            resource, year, x, y, movement, order = line.split("CRAWLER_ROUTE ", 1)[1].split()
            # This native test world starts at (2,2). Compare route offsets
            # because the recorded original Hive capital starts at (1,3).
            routes[resource, int(year)] = int(x) - 2, int(y) - 2, 3 - round(float(movement) * 3), order
        if "CRAWLER_POST " in line:
            resource, bound, nutrients, minerals = line.split("CRAWLER_POST ", 1)[1].split()
            actual[resource, bound == "true"] = int(nutrients), int(minerals)
    ui = directory.parent / "ui"
    editor_case = json.loads((ui / "cases/classic-scenario-edit-home.json").read_text())["cases"][0]
    editor_record = json.loads((ui / "observations/smac-gog-classic-scenario-edit-home.json").read_text())["observations"]
    original = next(row["output"]["trace"] for row in editor_record if row["id"] == editor_case["id"])
    paints = {row["id"]: row["paint"] for row in original}
    expected_choices = []
    for key in ("home-open", "home-committed-reread", "home-restored-reread"):
        rows = paints[key]["home"]["rows"]
        expected_choices.append([*(row["label"] for row in rows), next(i for i, row in enumerate(rows) if row["selected"])])
    expected_rosters = [len(paints[key]["roster"]["supported_icons"]) for key in ("support-independent", "support-assigned", "support-restored")]
    expected_menu = [row["glyph"]["label"] for row in paints["supported-scout-open"]["unit_menu"]["rows"] if "glyph" in row]
    if (editor_choices, editor_rosters, menu) != (expected_choices, expected_rosters, expected_menu):
        raise ValueError(f"Scenario Home/Forces Supported projection differs: {editor_choices}, {editor_rosters}, {menu}")
    print("7/7 original Scenario Home selection, roster and unit menu checkpoints match")
    home_case = json.loads((ui / "cases/classic-home-transfer.json").read_text())["cases"][0]
    home_records = json.loads((ui / "observations/smac-gog-classic-home-transfer.json").read_text())["observations"]
    trace = next(row["output"]["trace"] for row in home_records if row["id"] == home_case["id"])
    expected_support = {
        row["id"]: (len(row["paint"]["support"]["units"]), row["paint"]["mineral_flow"]["consumption"],
                    len(row["paint"]["stationed"]["units"]))
        for row in trace if row["id"].endswith("-support")
    }
    if expected_support != support:
        raise ValueError(f"Rehoming support, mineral consumption and stationing: {support} != {expected_support}")
    print(f"{len(support)}/{len(expected_support)} original home transfer city support checkpoints match")
    count = 0
    route_matches = 0
    for name in ("ai-supply-crawler", "ai-crawler-minerals"):
        cases = json.loads((directory / f"cases/{name}.json").read_text())["cases"]
        records = json.loads((directory / f"observations/smacx-gog-2.0-{name}.json").read_text())["observations"]
        for case in cases:
            record = next(row for row in records if row["id"] == case["id"])
            state = next(cp["state"] for cp in record["output"]["checkpoints"] if cp["id"] == "year-5")
            unit = next(unit for unit in state["units"] if unit["prototype"] == "supply-crawler")
            selector = state["convoy_resource"]["selector"] if "convoy_resource" in state else 0
            resource = ("NUTRIENTS", "MINERALS", "ENERGY")[selector]
            bound = unit["home_native_slot"] >= 0
            city = state["hive_resources"]
            expected = tuple(city[f"{res}_intake_2"] - city[f"{res}_intake"] for res in ("nutrient", "mineral"))
            opening = record["output"]["checkpoints"][0]["state"]
            start = next(unit for unit in opening["units"] if unit["prototype"] == "supply-crawler")
            for year in (2, 3, 4):
                step = next(cp["state"] for cp in record["output"]["checkpoints"] if cp["id"] == f"year-{year}")
                actor = next(unit for unit in step["units"] if unit["prototype"] == "supply-crawler")
                dx, dy, spent, order = routes[resource, year]
                if (dx, dy, spent) != (actor["x"] - start["x"], actor["y"] - start["y"], actor["movement_spent_thirds"]):
                    raise ValueError(f"{case['id']}, year {year}: Crawler movement differs")
                if (actor["order_code"] == 3) != order.startswith("CONVOY_") or (actor["order_code"] == 3 and order != f"CONVOY_{resource}"):
                    raise ValueError(f"{case['id']}, year {year}: Crawler convoy selection differs")
                route_matches += 1
            if actual[resource, bound] != expected:
                raise ValueError(f"{case['id']}: {actual[resource, bound]} != {expected}")
            count += 1
    print(f"{route_matches}/{route_matches} relative Hive route, movement expenditure and convoy activation checkpoints match")
    print(f"{count}/{count} settled original Hive convoy nutrient and mineral intake deltas match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    replay(parser.parse_args().runtime)
