"""Asset-free checks on the Former estimate and elevation quote evidence."""

from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import read_json, validate_observations
from generate_world_terraform import FEE, OUTPUT, WORK, suite
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, fingerprint
from world_rules import world_terraform_original as adapter


ROOT = Path(__file__).resolve().parent
RECORD = ROOT / "observations/smacx-gog-2.0-world-terraform.json"


class TerraformTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(OUTPUT)
        cls.record = read_json(RECORD)
        cls.results = validate_observations(cls.record, cls.suite)

    def test_generator_and_integrity(self):
        self.assertEqual(self.suite, suite())
        with tempfile.TemporaryDirectory() as directory:
            generated = Path(directory) / "generated.json"
            subprocess.run([sys.executable, "-S", str(ROOT / "generate_world_terraform.py"),
                            "--output", str(generated)], check=True, timeout=10)
            self.assertEqual(generated.read_bytes(), OUTPUT.read_bytes())
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual((reference["executable_sha256"], reference["engine"], reference["engine_version"]),
                         (EXECUTABLE_SHA256, "unicorn", "2.1.4"))
        for key, path in (("adapter", Path(adapter.__file__)), ("runner", ROOT / "world_rules/trace_runner.py"),
                          ("oracle", ROOT / "original.py")):
            self.assertEqual(reference[key + "_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(self.record["suite_sha256"], "57c5af1d80fbb2797a89886f91c3cd0594bef420501dfd1467101d64a535ac1e")
        self.assertEqual(fingerprint(self.record["observations"]), "24b504c0f91283af77fe34acd2331182b001c6e977c4c0528f3bf2e12372037a")

    def test_coverage_and_output_domains(self):
        cases = self.suite["cases"]
        self.assertEqual(Counter(c["algorithm"] for c in cases), {WORK: 1016, FEE: 532})
        self.assertEqual(len({(c["algorithm"], fingerprint(c["input"])) for c in cases}), len(cases))
        for case in cases:
            adapter.validate_case(case)
            result = self.results[case["id"]]
            self.assertTrue(all(type(v) is int for v in result.values()))
            if case["algorithm"] == WORK:
                self.assertEqual(set(result), {"contribution_points", "remaining_turns"})
                self.assertIn(result["contribution_points"], {2, 3, 4, 6, 8})
            else:
                self.assertEqual(set(result), {"energy_credits", "final_base_search_distance"})
                self.assertTrue(1 <= result["energy_credits"] <= 30000)
                self.assertEqual(result["final_base_search_distance"] == 9999,
                                 all(b["owner"] == 1 for b in case["input"]["bases"]))
        work = [c["input"] for c in cases if c["algorithm"] == WORK]
        self.assertEqual({(d["action"], d["altitude"] >= 3, d["super_former"], d["weather_paradigm"])
                          for d in work},
                         {(a, land, sf, wp) for a in range(19) for land in (False, True)
                          for sf in (False, True) for wp in (False, True)})
        quotes = [c["input"] for c in cases if c["algorithm"] == FEE]
        self.assertEqual({(d["altitude"], d["fungus"], d["doctrine_air_known"], d["discount"])
                          for d in quotes},
                         {(a, f, k, disc) for a in range(8) for f in (False, True)
                          for k in (False, True) for disc in (False, True)})

    def test_original_witnesses(self):
        for case_id, rate, turns in (("order-0000", 2, 3), ("order-0001", 2, 4),
                                     ("order-0002", 3, 2), ("order-0006", 6, 1),
                                     ("terrain-0346", 2, 6), ("progress-0904", 2, 28)):
            self.assertEqual(self.results[case_id], {"remaining_turns": turns, "contribution_points": rate})
        self.assertIn(-127, [r.get("remaining_turns") for r in self.results.values()])
        for case_id, credits, distance in (("elevation-1016", 100, 9999), ("elevation-1017", 600, 9999),
                                           ("foreign-base-1412", 30000, 4), ("foreign-base-1413", 10000, 4)):
            self.assertEqual(self.results[case_id], {"energy_credits": credits, "final_base_search_distance": distance})

    def test_malformed_fixtures(self):
        case = self.suite["cases"][0]
        for field, value in (("action", True), ("altitude", 8), ("moves_spent", -1), ("work_done", 256),
                             ("super_former", 1), ("items", ["fungus", "fungus"]), ("items", [2]),
                             ("advanced_rule_turns", 0), ("extra", 1)):
            with self.subTest(field=field, value=value), self.assertRaises(ProtocolError):
                adapter.validate_case(case | {"input": case["input"] | {field: value}})
        fee = next(c for c in self.suite["cases"] if c["algorithm"] == FEE)
        base = dict(x=2, y=2, owner=1, population=3)
        for bases in ([base, base], [base | {"x": 1}], [base | {"owner": True}], [base | {"x": 256}],
                      [base | {"population": 0}], [base | {"owner": 3}], [base | {"unexpected": 0}]):
            with self.subTest(bases=bases), self.assertRaises(ProtocolError):
                adapter.validate_case(fee | {"input": fee["input"] | {"bases": bases}})
        with self.assertRaises(ProtocolError):
            adapter.validate_case(case | {"algorithm": "world.unknown.v1"})

    def test_runner_rejects_bad_image_and_invalid_batch_without_emulation(self):
        case = self.suite["cases"][0]
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "terranx.exe"
            with fake.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            command = [sys.executable, "-S", adapter.__file__, "--exe", str(fake)]

            def reject(cases, diagnostic):
                proc = subprocess.run(command, input=json.dumps({"version": 1, "cases": cases}),
                                      text=True, capture_output=True, timeout=10)
                self.assertNotEqual(proc.returncode, 0)
                self.assertEqual(proc.stdout, "")
                self.assertIn(diagnostic, proc.stderr)

            reject([case], "unsupported executable SHA-256")
            bad = deepcopy(case)
            bad["id"] += "-bad"
            bad["input"]["rockiness"] = 3
            reject([case, bad], "rockiness")


if __name__ == "__main__":
    unittest.main()
