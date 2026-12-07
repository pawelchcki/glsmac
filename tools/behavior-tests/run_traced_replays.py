#!/usr/bin/env python3
"""Run the recorded candidate trace comparisons on an already staged engine."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT_RUNTIME = ROOT / "build/wasm/bin/GLSMAC.js"


@dataclass(frozen=True)
class Replay:
    script: str
    seconds: int
    flag: str = "--runtime"
    driver: str = ""
    args: tuple[str, ...] = ()

    def command(self, runtime):
        command = [sys.executable, str(HERE / (self.driver or self.script))]
        if self.flag:
            command.extend([self.flag, str(runtime)])
        return [*command, *self.args]


# Weights are rounded seconds from a complete four-shard local run. The editor generates
# cases for diplomacy/replay.py and uses that driver's existing case selector.
PASSING_REPLAYS = (
    Replay("ai_land_orders_candidate.py", 115),
    Replay("combat/replay_encounters.py", 51),
    Replay("combat/replay_strengths.py", 1, flag=""),
    Replay("diplomacy/editor_replay.py", 35, driver="diplomacy/replay.py", args=("--case", "editors")),
    Replay("diplomacy/replay.py", 212, args=("--skip-editors",)),
    Replay("intelligence_replay.py", 11),
    Replay("media_trace_replay.py", 60),
    Replay("planet_replay.py", 24),
    Replay("replay_research_discovery.py", 129),
    Replay("screen_layout_replay.py", 36),
    Replay("social_compact_replay.py", 10),
    Replay("state_trace/ai_late_economy_candidate.py", 81),
    Replay("state_trace/base_facility_candidate.py", 14),
    Replay("state_trace/crawler_posting_candidate.py", 12),
    Replay("state_trace/hotseat_candidate.py", 19),
    Replay("state_trace/pact_maps_replay.py", 5),
    Replay("state_trace/probe_research_replay.py", 13),
    Replay("state_trace/probe_sabotage_candidate.py", 7),
    Replay("state_trace/research_channel_replay.py", 44),
    Replay("state_trace/rival_colony_replay.py", 31),
    Replay("state_trace/social_policy_replay.py", 11),
    Replay("ui/base_governor_candidate.py", 58),
    Replay("ui/base_production_candidate.py", 45),
    Replay("ui/base_reports_candidate.py", 47),
    Replay("ui/classic_city_reports_candidate.py", 104),
    Replay("ui/council_candidate.py", 153, flag="--wasm"),
    Replay("ui/dogpile_home_candidate.py", 2),
    Replay("ui/editor_compact_candidate.py", 65),
    Replay("ui/ending_candidate.py", 19),
    Replay("ui/hotseat_resume_candidate.py", 28),
    Replay("ui/map_presentation_candidate.py", 31),
    Replay("ui/multiplayer_trace_candidate.py", 5),
    Replay("ui/pr110_candidate.py", 75),
    Replay("ui/queue_persistence_candidate.py", 14),
    Replay("ui/scenario_editor_candidate.py", 31),
    Replay("ui/social_dialog_candidate.py", 21),
    Replay("ui/stock_pod_candidate.py", 8),
    Replay("ui/world_archive_candidate.py", 19),
    Replay("unit_domains_candidate.py", 245),
    Replay("victory_replay.py", 32),
    Replay("widget_registry_candidate.py", 27),
    Replay("workshop_geometry_candidate.py", 14),
    Replay("world_layout_replay.py", 43),
)

DIAGNOSTIC_PROBES = (
    Replay("state_trace/ai_economy_candidate.py", 30),
    Replay("state_trace/ai_world_round_candidate.py", 20),
    Replay("state_trace/ai_opening_variant_candidate.py", 25),
    Replay("ui/dogpile_transfer_candidate.py", 8, args=("--require-exact-ai",)),
)


def validate():
    seen = set()
    for entry in (*PASSING_REPLAYS, *DIAGNOSTIC_PROBES):
        if entry.script in seen or entry.seconds <= 0:
            raise ValueError(f"Duplicate replay or invalid weight: {entry.script}")
        seen.add(entry.script)
        for script in (entry.script, entry.driver or entry.script):
            if not (HERE / script).is_file():
                raise ValueError(f"Missing replay script: {script}")


def partition(entries, count):
    shards = [[] for _ in range(count)]
    loads = [0] * count
    for entry in sorted(entries, key=lambda e: -e.seconds):
        shard = min(range(count), key=loads.__getitem__)
        shards[shard].append(entry)
        loads[shard] += entry.seconds
    return shards


def execute(entry, runtime, env):
    start = time.monotonic()
    process = subprocess.run(entry.command(runtime), cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    result = dict(script=entry.script, status="failed" if process.returncode else "passed",
                  exit_code=process.returncode, elapsed_ms=round((time.monotonic() - start) * 1000))
    return result, process.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--shard", default="1/1", metavar="K/N")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--diagnostic", action="store_true", help="select only the strict diagnostic probes")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    validate()
    inventory = DIAGNOSTIC_PROBES if args.diagnostic else PASSING_REPLAYS
    try:
        index, count = map(int, args.shard.split("/"))
    except ValueError:
        parser.error("--shard must be K/N")
    if not 1 <= index <= count <= len(inventory):
        parser.error(f"--shard requires 1 <= K <= N <= {len(inventory)}")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    selected = partition(inventory, count)[index - 1]
    if args.list:
        print("\n".join(entry.script for entry in selected))
    if args.validate_only:
        print(f"Validated {len(PASSING_REPLAYS)} passing replay entries and {len(DIAGNOSTIC_PROBES)} diagnostic probes")
    if args.list or args.validate_only:
        return 0

    runtime = args.runtime.resolve()
    wasm = runtime.with_suffix(".wasm")
    for path in (runtime, wasm):
        if not path.is_file():
            parser.error(f"Missing runtime file: {path}")
    mode = "diagnostic" if args.diagnostic else "passing"
    report = dict(mode=mode, shard=args.shard, inventory_size=len(inventory),
                  selected=[entry.script for entry in selected], runtime=str(runtime),
                  runtime_sha256=hashlib.sha256(runtime.read_bytes()).hexdigest(),
                  wasm_sha256=hashlib.sha256(wasm.read_bytes()).hexdigest())
    env = dict(os.environ, PYTHONPATH=str(HERE), WASM_APP_DIR=str(runtime.parent))
    start = time.monotonic()
    results = {}
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(execute, entry, runtime, env) for entry in selected]
        for future in as_completed(futures):
            result, output = future.result()
            results[result["script"]] = result
            print(f"{result['status'].upper()} {result['script']} ({result['elapsed_ms']} ms)\n{output}", flush=True)
    report["elapsed_ms"] = round((time.monotonic() - start) * 1000)
    report["results"] = [results[entry.script] for entry in selected]
    failed = sum(r["status"] == "failed" for r in results.values())
    report["passed"] = len(selected) - failed
    report["failed"] = failed
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{mode} shard {args.shard}: {report['passed']} passed, {failed} failed")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
