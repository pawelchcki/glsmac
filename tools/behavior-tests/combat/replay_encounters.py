#!/usr/bin/env python3
"""Compare bounded live WASM projections to the frozen combat and probe records."""

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile
import wave

DIRECTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DIRECTORY))
import fast


def observations(domain, name):
    path = DIRECTORY / domain / "observations" / f"smacx-gog-2.0-{name}.json"
    return json.loads(path.read_text())["observations"]


def states(name):
    for row in observations("state_trace", name):
        yield {step["id"]: step["state"] for step in row["output"]["checkpoints"]}


def xy(row):
    return [row["x"], row["y"]]


def expected():
    values = {}
    paths = [
        ("direct", "scout-patrol-waypoint", 0, ["outbound-first-step", "far-endpoint", "return-first-step", "home-endpoint"]),
        ("waypoint", "scout-patrol-waypoint", 1, ["outbound-first-step", "waypoint-arrival", "final-first-step", "far-endpoint"]),
        ("encounter", "scout-patrol-encounter", 0, ["hive-call"]),
    ]
    for route, name, index, checkpoints in paths:
        trace = observations("ui", name)[index]["output"]["trace"]
        scout = {step["id"]: xy(u) for step in trace for u in step["world"]["units"]
                 if u["owner"] == 1 and u["prototype_name"] == "Scout Patrol"}
        values[route] = [scout[key] for key in checkpoints]

    final = observations("ui", "scout-patrol-encounter")[0]["output"]["trace"][-1]["world"]
    values["seizure"] = dict(alive=[p["alive"] for p in final["players"]], bases=len(final["bases"]),
                             scout=any(u["owner"] == 1 for u in final["units"]))

    for key, name in [("drain", "probe-drain-energy"), ("infiltrate", "probe-infiltration")]:
        end = next(states(name))["resolved"]
        relations = end["diplomacy"]["relationships"]
        values[key] = dict(credits=[relations[f"player:{i}"]["energy"] for i in range(1, 8)],
                           forward=relations["player:1"]["status"][2], reverse=relations["player:2"]["status"][1],
                           team=any(u["owner"] == "player:1" and u["prototype"] == "probe-team" for u in end["units"]))

    end = next(states("probe-research-data"))["resolved"]
    values["procure"] = dict(actor=43 in end["research"]["player:1"]["owned_tech_ids"],
                             donor=43 in end["research"]["player:2"]["owned_tech_ids"],
                             team=any(u["owner"] == "player:1" and u["prototype"] == "probe-team" for u in end["units"]))
    end = next(states("probe-sabotage"))["resolved"]
    donor = next(b for b in end["bases"] if b["name"] == "The Hive")
    values["sabotage"] = dict(credits=[end["diplomacy"]["relationships"][f"player:{i}"]["energy"] for i in range(1,8)],
                              stock=donor["resources"]["minerals"],
                              team=any(u["owner"] == "player:1" and u["prototype"] == "probe-team" for u in end["units"]))

    for key, name in [("guard", "ai-hive-probe-guard"), ("protected", "ai-hive-probe-hunter-seeker")]:
        end = next(states(name))["settled"]
        team = next(u for u in end["units"] if u["prototype"] == "probe-team")
        hive = next(b for b in end["bases"] if b["name"] == "The Hive")
        guard = next(u for u in end["units"] if u["owner"] == "player:1" and u["prototype"] == "scout-patrol")
        values[key] = dict(morale=end["probe_native"]["team"]["morale"], tile=xy(team),
                           cities=[[int(b["owner"].split(":")[-1]), *xy(b), b["population"]] for b in end["bases"]],
                           at_home=xy(team) == xy(hive),
                           technology=6 in end["research"]["player:2"]["owned_tech_ids"], guard_held=guard["order_code"] == 2)

    for trace in states("ai-hive-psi-attack"):
        end = trace["resolved"]
        committed = end["ai_psi_attack"]["committed"]
        worm = next(u for u in end["units"] if u["prototype"] == "mind-worms")
        target = next(u for u in trace["prepared"]["units"] if u["owner"] == "player:1")
        values["psi-attack" if committed else "psi-return"] = dict(committed=committed, destination=xy(target if committed else worm))

    for trace in states("ai-hive-artillery"):
        end = trace["settled"]
        actions = end["artillery_route"]["actions"]
        far = actions[0]["option"] == 1
        gun = next(u for u in end["units"] if u["prototype"] == "laser-artillery")
        values["gun-range" if far else "gun-return"] = dict(committed=False, destination=actions[0]["target_tile"] if far else xy(gun))
        if far:
            values["artillery-actions"] = [action["target_tile"] for action in actions]

    end = next(states("ai-rival-attack"))["resolved"]
    events = end["ai_attack"]["round_events"]
    commit = next(event for event in events if event["kind"] == "battle-fight" and event["option"] == 1)
    combatants = next(event for event in events[events.index(commit)+1:] if event["kind"] == "battle-compute")
    attacker, defender = combatants["attacker"], combatants["defender"]
    values["scout-attack-entry"] = [[commit["turn"], attacker["owner"], defender["owner"], *xy(attacker),
                                     *commit["target"], attacker["damage"], defender["damage"]]]
    scout = next(u for u in end["units"] if u["owner"] == "player:1")
    values["promotion"] = dict(morale=scout["native_morale"], damage=scout["damage"],
                               attacker=any(u["id"] == end["ai_attack"]["attacker"] for u in end["units"]))

    cards = next(states("ai-hive-psi-presentation"))["remove-entry"]["presentation"]["painted"]["elements"]
    values["psi-hud"] = [int(cards[key]["label"].split()[-1])
                         for key in ("attacker-psi", "attacker-power", "defender-psi", "defender-power")]
    values["psi-hud"] += [cards[key]["label"].split()[-1] for key in ("attacker-strength", "defender-strength")]
    scout_ui = observations("ui", "live-scout-combat")[0]["output"]["trace"]
    values["quote"] = next(s for s in scout_ui if s["id"] == "first-odds")["dialog"]["odds"]

    # Compare enabled UI notifications and PCM supplied by an individual native sound actor.
    for row in observations("ui", "scout-combat-audio"):
        windows = {s["id"]: s["virtual_output"]["pcm"] for s in row["output"]["trace"] if s.get("virtual_output")}
        values["audio-" + row["id"].split("-")[-1]] = [windows[k] == "signal" for k in ("cancelled-incoming-call", "promotion")]
        values["pcm-" + row["id"].split("-")[-1]] = [windows[k] == "signal" for k in ("quiet-map", "promotion")]
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=fast.ROOT / "build/wasm/bin/GLSMAC.js")
    runtime = parser.parse_args().runtime.resolve()
    wasm = runtime.with_suffix(".wasm").read_bytes()
    for cue in ("conventional", "amphibious", "artillery"):
        asset = fast.ROOT / "GLSMAC_data/default/sounds" / (cue + ".wav")
        with wave.open(str(asset), "rb") as sound:
            if (sound.getframerate(), sound.getnchannels(), sound.getsampwidth()) != (22050, 1, 2):
                raise SystemExit(f"{cue}: unexpected mixer format")
            samples = sound.readframes(sound.getnframes())
            if not any(samples) or asset.read_bytes() not in wasm:
                raise SystemExit(f"{cue}: missing embedded PCM or silent clip")
    wanted = expected()
    actual = {}
    with tempfile.TemporaryDirectory(prefix="combat-replay-") as tmp:
        snapshot = Path(tmp) / "scripts.json"
        snapshot.write_text(fast.canonical(fast.create_snapshot()))
        catalog = fast.load_catalog(fast.DEFAULT_CATALOG)["suites"]
        for suite in (s for s in catalog if s["id"] in {"wave5-combat", "wave5-patrol", "wave5-probe"}):
            result = fast.run_suite(suite, runtime, snapshot, tmp, 120)
            log = (Path(tmp) / (suite["id"] + ".log")).read_text()
            if result["status"] != "passed":
                raise SystemExit(log)
            for key, payload in re.findall(r"WAVE5_(?:PATROL|TRACE)\|([^|\n]+)\|([^\n]+)", log):
                if key in actual:
                    raise SystemExit(f"Duplicate observation {key}")
                actual[key] = json.loads(payload)
    if actual.keys() != wanted.keys():
        raise SystemExit(f"Unexpected or missing observations: {actual.keys() ^ wanted.keys()}")
    for key, value in wanted.items():
        if actual[key] != value:
            raise SystemExit(f"{key}: observed {actual[key]!r}, expected {value!r}")
    print(f"{len(wanted)} projections matched across 14 recorded contracts; 3 embedded PCM cues checked")


if __name__ == "__main__":
    main()
