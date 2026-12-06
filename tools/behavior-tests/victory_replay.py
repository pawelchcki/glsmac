"""Compare live victory state with bounded projections of the recorded games."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fast import create_snapshot, run_suite
from protocol import canonical


UI = Path(__file__).resolve().parent / "ui"
FACTIONS = ["GAIANS", "HIVE", "UNIVERSITY", "MORGANITES", "SPARTANS", "BELIEVERS", "PEACEKEEPERS"]


def trace(name):
    (path,) = (UI / "observations").glob("*-" + name + ".json")
    return json.loads(path.read_text())["observations"][-1]["output"]["trace"]


def main(runtime):
    suite = dict(id="victory-conditions", script="GLSMAC_data/tests/victory_conditions.gls.js",
                 domains=["gameplay"], evidence="glsmac-regression")
    with TemporaryDirectory() as directory:
        snapshot = Path(directory) / "scripts.json"
        snapshot.write_text(canonical(create_snapshot()))
        result = run_suite(suite, runtime.resolve(), snapshot, directory, 120)
        output = (Path(directory) / "victory-conditions.log").read_text()
        if result["status"] != "passed":
            raise RuntimeError(output[-6000:])
    checks = {}
    for line in output.splitlines():
        if "VICTORY_CHECK " in line:
            name, value = line.split("VICTORY_CHECK ", 1)[1].split(" ", 1)
            checks.setdefault(name, []).append(json.loads(value))
    years = trace("energy-market-victory")
    samples = [r for r in years if r["id"] == "market-approved" or r["id"].startswith("year-") or r["id"] == "victory-notice"]
    by_turn = {r["world"]["turn"]: r for r in samples}
    assert sorted(by_turn) == list(range(1, 22)) and len(checks["market"]) == 21
    for actual in checks["market"]:
        r = by_turn[actual["turn"]]
        expected = [r["markets"]["player:" + str(slot)] for slot in range(1, 8)]
        assert actual["markets"] == [[m["deadline_turn"], m["stake"]] for m in expected]
        assert actual["kind"] == ("economic" if r["id"] == "victory-notice" else "")
    election = next(r for r in trace("planetary-supreme-leader-success") if r["id"] == "victory-notice")["native"]["election"]
    assert checks["council"] == [dict(weights=election["vote_weights"], votes=election["faction_votes"],
                                       winner=election["candidate_slot"] - 1)]
    deadline = next(r for r in trace("classic-conquer-time-limit") if r["id"] == "objectives-after-continuation")
    assert checks["deadline"] == [dict(year=int(deadline["locations"]["campaign"]["year"]["label"].split()[-1]),
                                        count=deadline["locations"]["counter"]["amount"])]
    explore = trace("classic-stock-scenario")
    opening = next(r["locations"] for r in explore if r["id"] == "playable")
    objectives = next(r["locations"]["counts"] for r in explore if r["id"] == "objectives-key")
    x, y = opening["tile"]["tile_xy"]
    assert checks["explore"] == [dict(year=int(opening["campaign"]["year"]["label"].split()[-1]),
                                       credits=int(opening["campaign"]["energy"]["label"].split()[-1]),
                                       count=objectives["achieved"], required=objectives["victory"], x=x, y=y)]
    launch = next(r["world"] for r in trace("classic-autosave-slots") if r["id"] == "opening-map")
    expected = [[b["name"], FACTIONS[b["owner"] - 1], b["x"], b["y"], b["population"],
                 b["production"]["design_name"].upper().replace(" ", "_"), b["production"]["minerals"]] for b in launch["bases"]]
    assert sorted(checks["explore_actors"][0]["cities"]) == sorted(expected)
    expected = [[u["name"] or "", FACTIONS[u["owner"] - 1] if u["owner"] else "PLANET", u["x"], u["y"],
                 launch["bases"][u["home_slot"]]["name"] if u["home_slot"] >= 0 else "", u["order"] == 2] for u in launch["units"]]
    assert sorted(checks["explore_actors"][0]["units"]) == sorted(expected)
    initial = next(r["world"] for r in trace("classic-conquer-capture") if r["id"] == "stock-world")
    expected = [[b["name"], FACTIONS[b["owner"] - 1], *b["xy"], b["population"], b["production"]["minerals"]] for b in initial["bases"]]
    assert sorted(checks["stock"][0]["cities"]) == sorted(expected)
    expected = [[u["name"], FACTIONS[u["owner"] - 1], *u["xy"], initial["bases"][u["home_slot"]]["name"]] for u in initial["units"]]
    assert sorted(checks["stock"][0]["units"]) == sorted(expected)
    final = next(r for r in trace("classic-conquer-eradication") if r["id"] == "objectives-after-last-capture")
    assert checks["eradication"][0]["count"] == final["locations"]["counter"]["value"]
    expected = [[FACTIONS[r["slot"] - 1], len(r["base_slots"]), len(r["unit_slots"])] for r in final["world"]["players"]]
    assert sorted(checks["eradication"][0]["counts"]) == sorted(expected)
    print("Matched 21 seven-faction market states, Supreme Leader votes, deadline, Explore opening, six cities, nine units and final eradication rosters.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    main(parser.parse_args().runtime)
