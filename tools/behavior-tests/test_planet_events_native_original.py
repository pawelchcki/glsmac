"""Asset-free integrity, boundary and matrix checks for SMAX native capture."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat import trace_runner
from compare import read_json, validate_observations
from generate_planet_events_native import generate
import original
from planet_events import native_original as native
from protocol import ProtocolError, canonical


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/planet-events-native.json"
RECORD = ROOT / "observations/smacx-gog-2.0-planet-events-native.json"


class NativeCaptureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.results = validate_observations(cls.record, cls.suite)

    def test_exact_generation_unique_fixtures_and_output_shapes(self):
        self.assertEqual(CASES.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        seen = set()
        for case in self.suite["cases"]:
            values = native.validate_case(case)
            seen.add(canonical(values))
            out = self.results[case["id"]]
            self.assertEqual(set(out), {"checkpoint", "targets", "random_draws", "final_seed"})
            self.assertEqual(len(out["targets"]), len(values["stack"]))
            self.assertIn(out["checkpoint"], native.STOPS.values())
            self.assertLessEqual(len(out["random_draws"]), 3)
            for draw in out["random_draws"]:
                self.assertIs(type(draw), int)
                self.assertIn(draw, range(32768))
            for target in out["targets"]:
                self.assertEqual(set(target), {"owner", "morale", "moves_spent", "home", "flags"})
                self.assertTrue(all(type(v) is int for v in target.values()))
                self.assertIn(target["morale"], range(7))
            if not out["random_draws"]:
                self.assertEqual(out["final_seed"], values["seed"])
        self.assertEqual(len(seen), len(self.results))
        self.assertEqual(len(seen), 1720)
        self.assertEqual(Counter(k.split("-")[0] for k in self.results), {
            "odds": 384, "crowded": 128, "turn": 165, "gate": 251, "movement": 216,
            "agitation": 252, "stack": 228, "project": 96,
        })

    def test_record_provenance(self):
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["kind"], "original-executable")
        self.assertEqual(ref["contract"], native.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual((ref["engine"], ref["engine_version"]), ("unicorn", "2.1.4"))
        for key, module in (("adapter_sha256", native), ("runner_sha256", trace_runner),
                            ("oracle_sha256", original)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_random_paths_and_pressure(self):
        cases = [
            ("odds-s0-p2-n0", "capture_failed", [38], 2531011),
            ("odds-s0-p3-n5", "stack_transferred", [38, 7719], 505908858),
            ("odds-s0-p3-n10", "capture_failed", [38, 7719, 21238], 3539360597),
        ]
        for key, exit_point, draws, seed in cases:
            self.assertEqual(self.results[key]["checkpoint"], exit_point)
            self.assertEqual(self.results[key]["random_draws"], draws)
            self.assertEqual(self.results[key]["final_seed"], seed)
        crowded = [v for k, v in self.results.items() if k.startswith("crowded-")]
        self.assertEqual({len(v["random_draws"]) for v in crowded}, {3})
        self.assertEqual({v["checkpoint"] for v in crowded}, {"capture_failed", "stack_transferred"})

    def test_gates_agitation_and_prior_attempt(self):
        pairs = [
            ("gate-unit7-o0-tr0-p1-m2", "ordinary_combat"),
            ("gate-unit19-o0-tr0-p1-m2", "ordinary_combat"),
            ("gate-unit10-o0-tr2-p1-m2", "ordinary_combat"),
            ("gate-unit9-o4-tr1-p1-m2", "ordinary_combat"),
            ("gate-unit9-o0-tr1-p1-m0", "alternate_combat"),
            ("agitation-f1-o1-eco1-a0-flags0", "agitated"),
            ("agitation-f7-o1-eco0-a7-flags0", "agitated"),
            ("agitation-f7-o1-eco0-a0-flags8192", "capture_failed"),
        ]
        for key, stage in pairs:
            self.assertEqual(self.results[key]["checkpoint"], stage, key)
            self.assertEqual(self.results[key]["random_draws"], [], key)
        self.assertEqual(self.results["movement-p0-n1-spent1-m5-tr0"]["checkpoint"], "ordinary_combat")
        self.assertEqual(self.results["movement-p0-n1-spent1-m6-tr0"]["random_draws"], [41])
        self.assertEqual(self.results["movement-p1-n0-spent255-m0-tr0"]["checkpoint"], "stack_transferred")

    def test_stack_traversal_home_population_and_movement(self):
        for slot in range(1, 6):
            expected = self.results[f"stack-l5-slot{slot}-o1-pop3-t250"]
            self.assertEqual(expected["checkpoint"], "stack_transferred")
            targets = expected["targets"]
            self.assertEqual([x["morale"] for x in targets], [4, 4, 5, 4, 4])
            self.assertEqual([x["moves_spent"] for x in targets], [3, 3, 9, 3, 3])
            self.assertEqual({(x["owner"], x["home"]) for x in targets}, {(1, 1)})
            for owner, pop in ((1, 2), (6, 4)):
                key = f"stack-l5-slot{slot}-o{owner}-pop{pop}-t250"
                self.assertEqual({x["home"] for x in self.results[key]["targets"]}, {-1})

    def test_independent_project_and_facility_controls(self):
        stages = set()
        for seed in (0, 8, 14):
            reference = self.results[f"project-mask0-s{seed}-flags0"]
            stages.add(reference["checkpoint"])
            for mask in range(16):
                for flags in (0, 32768):
                    self.assertEqual(self.results[f"project-mask{mask}-s{seed}-flags{flags}"], reference)
        self.assertEqual(stages, {"stack_transferred", "capture_failed"})
        failed = self.results["project-mask0-s0-flags0"]["targets"]
        self.assertEqual([x["flags"] for x in failed], [24, 8216])

    def test_rejects_malformed_and_unsupported_fixtures(self):
        sample = self.suite["cases"][0]
        for delta in ({"stack": []}, {"stack": [8] * 9}, {"stack": [8, 19]}, {"stack": [True]},
                      {"stack": [20]}, {"target_slot": 0}, {"target_slot": 2}, {"target_owner": 1},
                      {"planet": True}, {"triad": -1}, {"agitation_owner": 8}, {"active": 256},
                      {"faction_flags": -1}, {"installations": 16}, {"seed": 2**32},
                      {"moves_spent": 999}, {"unexpected": True}):
            with self.subTest(delta=delta), self.assertRaises(ProtocolError):
                native.validate_case(sample | {"input": sample["input"] | delta})
        for case in (sample | {"algorithm": "other"}, sample | {"input": {}}):
            with self.assertRaises(ProtocolError):
                native.validate_case(case)

    def test_hash_gate_precedes_optional_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            exe = directory / "other.exe"
            with exe.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            for name in ("pefile", "unicorn"):
                (directory / f"{name}.py").write_text("raise AssertionError('optional import')\n")
            response = subprocess.run(
                [sys.executable, "-S", "-m", native.__name__, "--exe", str(exe)], cwd=tmp,
                env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(ROOT)))},
                input=canonical({"version": 1, "cases": self.suite["cases"][:1]}),
                capture_output=True, text=True, timeout=30)
        self.assertEqual(response.returncode, 1)
        self.assertIn("unsupported executable SHA-256:", response.stderr)
        self.assertNotIn("optional import", response.stderr)
        self.assertEqual(response.stdout, "")


if __name__ == "__main__":
    unittest.main()
