"""Replay the score, Archives, Replay year, and paired Stockpile city projections."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))
import fast


def original(name):
    (path,) = (DIRECTORY / "observations").glob("*-" + name + ".json")
    return json.loads(path.read_text())["observations"][-1]["output"]


def replay(runtime):
    catalog = {s["id"]: s for s in fast.load_catalog(fast.DEFAULT_CATALOG)["suites"]}
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        scripts = root / "scripts.json"
        scripts.write_text(json.dumps(fast.create_snapshot()))
        def run(suite):
            result = fast.run_suite(catalog[suite], runtime.resolve(), scripts, root, 120)
            output = (root / f"{suite}.log").read_text()
            if result["status"] != "passed":
                raise RuntimeError(output[-6500:])
            return output
        scores = run("endgame-routes")
        records = [json.loads(l.split("ENDGAME_RECORD ", 1)[1]) for l in scores.splitlines() if "ENDGAME_RECORD " in l]
        assert len(records) == 2
        for record in records:
            name = {"retirement": "resign-locations", "economic": "energy-market-ending"}[record["ending"]]
            paint = {r["id"]: r["paint"] for r in original(name)["trace"]}
            assert record["score"] == int(paint["score"]["rows"][-1]["value"]["label"])
            assert paint["archives"]["rating"]["label"].endswith(f" {record['rating']}%")
            if record["ending"] == "economic":
                assert "REPLAY_YEAR " + paint["replay"]["title"]["label"].title() in scores
        city = run("stockpile-save")
        frozen = original("classic-stockpile-energy")
        trace = {r["id"]: r["paint"] for r in frozen["trace"]}
        rows = [json.loads(l.split("STOCKPILE_BRANCH ", 1)[1]) for l in city.splitlines() if "STOCKPILE_BRANCH " in l]
        assert len(rows) == 2
        for (project, year, stock, bonus), branch in zip(rows, ["control", "stockpile"], strict=True):
            view = trace[branch + "-after-city"]
            assert year == int(view["year"]["label"].split()[-1])
            assert project.replace("_", " ") == view["project"]["label"]
            assert bonus == view["economy"]["bonus"]["amount"]
            amount = trace["stored-minerals"]["field"]["value"] if branch == "stockpile" else trace["control-after-report"]["row"]["stock_display"]["amount"]
            assert stock == amount
        assert "STOCKPILE_DELTA " + str(frozen["paired"]["additional_treasury_credit"]) in city
    print("Both score totals and Archives ratings, the settled Replay year, and both saved city branches matched (14 projections).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    replay(parser.parse_args().runtime)
