from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import run_traced_replays as runner


class TracedReplayTests(unittest.TestCase):
    def test_inventory(self):
        runner.validate()
        self.assertEqual(len(runner.PASSING_REPLAYS), 43)
        all_paths = [(runner.HERE / r.script).resolve()
                     for r in (*runner.PASSING_REPLAYS, *runner.DIAGNOSTIC_PROBES)]
        self.assertTrue(all(path.is_file() for path in all_paths))
        self.assertEqual(len(all_paths), len(set(all_paths)))

    def test_shards_cover_each_passing_replay_once(self):
        for count in range(1, len(runner.PASSING_REPLAYS) + 1):
            with self.subTest(count=count):
                shards = runner.partition(runner.PASSING_REPLAYS, count)
                self.assertEqual(len(shards), count)
                self.assertTrue(all(shards))
                self.assertCountEqual([entry for shard in shards for entry in shard], runner.PASSING_REPLAYS)

    def test_diagnostics_are_strictly_separate(self):
        red = {entry.script for entry in runner.DIAGNOSTIC_PROBES}
        self.assertEqual(red, {
            "state_trace/ai_economy_candidate.py", "state_trace/ai_world_round_candidate.py",
            "state_trace/ai_opening_variant_candidate.py", "ui/dogpile_transfer_candidate.py",
        })
        self.assertTrue(red.isdisjoint(entry.script for entry in runner.PASSING_REPLAYS))
        dogpile = next(r for r in runner.DIAGNOSTIC_PROBES if r.script == "ui/dogpile_transfer_candidate.py")
        self.assertIn("--require-exact-ai", dogpile.command(Path("GLSMAC.js")))

    def test_list_selects_diagnostics_only_on_request(self):
        for flags, inventory in (([], runner.PASSING_REPLAYS), (["--diagnostic"], runner.DIAGNOSTIC_PROBES)):
            output = io.StringIO()
            with patch.object(sys, "argv", ["runner", "--list", *flags]), redirect_stdout(output):
                self.assertEqual(runner.main(), 0)
            self.assertCountEqual(output.getvalue().splitlines(), [entry.script for entry in inventory])

    def test_commands_use_real_entry_points(self):
        runtime = Path("/candidate/GLSMAC.js")
        commands = {r.script: r.command(runtime)[1:] for r in runner.PASSING_REPLAYS}
        for script, (driver, *args) in commands.items():
            with self.subTest(script=script):
                if script == "diplomacy/editor_replay.py":
                    self.assertEqual(driver, str(runner.HERE / "diplomacy/replay.py"))
                    self.assertEqual(args, ["--runtime", str(runtime), "--case", "editors"])
                else:
                    self.assertEqual(driver, str(runner.HERE / script))
                    if script == "combat/replay_strengths.py":
                        self.assertEqual(args, [])
                    elif script == "ui/council_candidate.py":
                        self.assertEqual(args, ["--wasm", str(runtime)])
                    elif script == "diplomacy/replay.py":
                        self.assertEqual(args, ["--runtime", str(runtime), "--skip-editors"])
                    else:
                        self.assertEqual(args, ["--runtime", str(runtime)])

    def test_failed_process_is_reported_without_skipping_other_replays(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            runtime = directory / "engine.js"
            runtime.touch()
            runtime.with_suffix(".wasm").touch()
            report = directory / "reports/shard.json"
            for name, code in (("bad.py", 3), ("good.py", 0)):
                (directory / name).write_text(f"raise SystemExit({code})")
            entries = (runner.Replay("bad.py", 1), runner.Replay("good.py", 1))
            argv = ["runner", "--runtime", str(runtime), "--report", str(report)]
            with (patch.object(runner, "HERE", directory), patch.object(runner, "PASSING_REPLAYS", entries),
                  patch.object(runner, "DIAGNOSTIC_PROBES", ()), patch.object(sys, "argv", argv),
                  redirect_stdout(io.StringIO())):
                self.assertEqual(runner.main(), 1)
            data = json.loads(report.read_text())
            self.assertEqual((data["passed"], data["failed"]), (1, 1))
            self.assertEqual([r["exit_code"] for r in data["results"]], [3, 0])


if __name__ == "__main__":
    unittest.main()
