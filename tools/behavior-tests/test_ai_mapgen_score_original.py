"""Asset-free integrity, validation and behavioral witnesses for faction scoring."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ai_mapgen import score_original as adapter
from compare import validate_observations
from generate_ai_mapgen_score import generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/ai-mapgen-score.json"
RECORD = ROOT / "observations/smacx-gog-2.0-ai-mapgen-score.json"


class FactionScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = json.loads(CASES.read_bytes())
        cls.record = json.loads(RECORD.read_bytes())
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generator_and_complete_coverage(self):
        suite = generate()
        self.assertEqual(suite, generate())
        self.assertEqual((json.dumps(suite, separators=(",", ":"), sort_keys=True) + "\n").encode(), CASES.read_bytes())
        inputs = [adapter.validate_case(case) for case in suite["cases"]]
        self.assertEqual(len(set(map(fingerprint, inputs))), len(inputs))
        self.assertEqual(Counter(v["operation"] for v in inputs), {"score": 1019, "rankings": 194})

    def test_repeat_and_source_fingerprints(self):
        self.assertEqual(hashlib.sha256(RECORD.read_bytes()).hexdigest(),
                         "f7bee32cd34fc9c0a97872cd219735269eb2b0b4c049150bab212e399138bf27")
        self.assertEqual(self.record["suite_sha256"],
                         "1666a3df450d8670f72e8ed544518d8da8aceff646118b9de4bbda067edbfc97")
        self.assertEqual(fingerprint(self.record["observations"]),
                         "01d3241faf5e7b6364e0ab7b38d7a2379f80f8329247bdf7cfb2bb5e7aaec577")
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual((ref["engine"], ref["engine_version"]), ("unicorn", "2.1.4"))
        for key, path in (("adapter_sha256", Path(adapter.__file__)), ("oracle_sha256", ROOT / "original.py"),
                          ("runner_sha256", ROOT / "combat/trace_runner.py")):
            self.assertEqual(ref[key], hashlib.sha256(path.read_bytes()).hexdigest())

    def test_digest_check_before_optional_imports(self):
        script = """
import runpy, sys
class Forbidden:
    def find_spec(self, name, *args):
        if name.split('.')[0] in ('unicorn', 'pefile'):
            raise AssertionError('optional dependency imported before executable verification')
sys.meta_path.insert(0, Forbidden())
runpy.run_module('ai_mapgen.score_original', run_name='__main__')
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wrong.exe"
            with path.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            request = dict(version=1, cases=self.suite["cases"][:1])
            run = subprocess.run([sys.executable, "-S", "-c", script, "--exe", str(path)], cwd=ROOT,
                                 input=json.dumps(request), text=True, capture_output=True)
        self.assertEqual(run.returncode, 1)
        self.assertIn("unsupported executable SHA-256", run.stderr)
        self.assertEqual(run.stdout, "")

    def test_invalid_inputs(self):
        cases = self.suite["cases"]
        changes = (
            (cases[0], {"operation": "other", "player_flags": True, "relations": [], "ascent": 2,
                        "faction_difficulty": 6, "native_life": -1, "home_pop": 128, "rival_pop": False,
                        "threshold": 0, "projects": 33, "owned_prefix": 90, "objective": None,
                        "cheated": 1, "extra": 0}),
            (cases[-1], {"human": 8, "alive": 0, "population": [0] * 8, "unit_counts": [0] * 6 + [256],
                         "tech_owners": 1, "sort": 1, "turn": 1, "offense": True, "extra": 0}),
        )
        for row, fields in changes:
            for field, value in fields.items():
                with self.subTest(field=field), self.assertRaises(ProtocolError):
                    adapter.validate_case(dict(row, input=dict(row["input"], **{field: value})))
            with self.assertRaises(ProtocolError):
                adapter.validate_case(dict(row, input={}))
            with self.assertRaises(ProtocolError):
                adapter.validate_case(dict(row, algorithm="other.v1"))
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(cases[-1], input=dict(cases[-1]["input"], alive=254)))

    def test_score_ledger_and_selected_base(self):
        for case in self.suite["cases"]:
            if case["input"]["operation"] != "score":
                continue
            with self.subTest(case=case["id"]):
                out = self.outputs[case["id"]]
                self.assertEqual(out["selected_base"], 0)
                self.assertEqual(set(out["components"]), set(adapter.COMPONENTS))
                self.assertEqual(sum(out["components"].values()), out["total"])
                self.assertEqual(len(out["bonus_population_slots"]), 8)
                self.assertEqual(out["components"]["reserved"], 0)
        for turn in (0, 499, 500, 501, 849, 850):
            for life in range(3):
                observations = [self.outputs[f"d{d}-life{life}-conquest-t{turn}"] for d in range(6)]
                self.assertEqual(observations, [observations[0]] * 6)

    def test_score_and_victory_witnesses(self):
        for case, component, value in (
            ("ascent-rival-pact-t849-p7-11", "objectives_or_ascent", 72),
            ("ascent-home-none-t1000-p1-127", "objectives_or_ascent", 300),
            ("conquest-pact-t250-p7-11", "victory", 194),
            ("conquest-submitted-t250-p7-11", "victory", 500),
            ("flags131072-pact-coop1-turn501", "victory", 200),
            ("flags1048576-none-coop0-turn851", "victory", 300),
            ("objective-credits-need17-w3-mark0", "victory", 375),
            ("objective-credits-need18-w3-mark0", "victory", 0),
            ("projects32-f7-sanctions0", "projects", 800),
            ("projects32-f7-sanctions0", "commerce", 23),
            ("projects32-f7-sanctions1", "commerce", 0),
            ("life0-normal-tech1", "native_life", -2),
            ("life1-normal-tech89", "technology", 88),
        ):
            self.assertEqual(self.outputs[case]["components"][component], value, case)
        self.assertEqual(self.outputs["ascent-rival-pact-t849-p7-11"]["bonus_population_slots"],
                         [29, 7, 22, 0, 0, 0, 0, 0])
        self.assertEqual([self.outputs[f"life2-{mode}-tech87"]["stored_score"]
                          for mode in ("normal", "ironman", "cheated", "scenario")],
                         [117, 234, 117, 94])

    def test_might_and_ranking_observations(self):
        for case in self.suite["cases"]:
            v = case["input"]
            if v["operation"] != "rankings":
                continue
            with self.subTest(case=case["id"]):
                out = self.outputs[case["id"]]
                if v["turn"] == 1000:
                    self.assertEqual(out["history_slots"], [-3] * 8)
                if v["sort"]:
                    for slot in range(1, 8):
                        if v["alive"] & (1 << slot):
                            self.assertEqual(out["factions_by_rank"][out["rank_by_faction"][slot]], slot)
                    self.assertEqual(out["might_slots"], [0] + [-1] * 7)
                else:
                    self.assertEqual(out["rank_by_faction"], [-2] * 8)
                    if v["turn"] < 1000:
                        self.assertEqual(out["history_slots"][1:], out["might_slots"][1:])
        self.assertEqual(self.outputs["rank-tied-all-all-t0"]["factions_by_rank"], [0, 7, 6, 5, 4, 3, 2, 1])
        odd = self.outputs["rank-up-odd-all-t0"]
        self.assertEqual((odd["first_human"], odd["last_human"]), (7, 1))
        self.assertEqual(odd["history_slots"], [-3, 10, 0, 30, 0, 50, 0, 70])
        for case, might in (("force250-off8", 1254), ("force251-off8", 4),
                            ("force1-off-1", 6), ("force1-off0", 5)):
            self.assertEqual(self.outputs[f"rank-{case}-sort0"]["might_slots"][1], might)


if __name__ == "__main__":
    unittest.main()
