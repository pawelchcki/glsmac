"""Asset-free provenance, validation and witness checks for base price quotes."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import validate_observations
from diplomacy_probe import pricing_original as adapter
from generate_diplomacy_probe_pricing import generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/diplomacy-probe-pricing.json"
EVIDENCE = ROOT / "observations/smacx-gog-2.0-diplomacy-probe-pricing.json"


class PricingOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = json.loads(CASES.read_bytes())
        cls.record = json.loads(EVIDENCE.read_bytes())
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_deterministic_case_file_and_validation(self):
        suite = generate()
        self.assertEqual(suite, generate())
        self.assertEqual((json.dumps(suite, separators=(",", ":"), sort_keys=True) + "\n").encode(),
                         CASES.read_bytes())
        inputs = [fingerprint(adapter.validate_case(case)) for case in suite["cases"]]
        self.assertEqual(len(inputs), 1245)
        self.assertEqual(len(set(inputs)), len(inputs))

    def test_evidence_and_dependency_fingerprints(self):
        self.assertEqual(hashlib.sha256(EVIDENCE.read_bytes()).hexdigest(),
                         "f2220b73432b313907c31958a77a2954c5979bf03bf2289cb6a9df245331a80a")
        self.assertEqual(self.record["suite_sha256"],
                         "74502f930a8507fcbff0c04149dca4fc618d29c032a86f3120b43d1909a864ce")
        self.assertEqual(fingerprint(self.record["observations"]),
                         "5716cf90dbef4a549e39f570e69aebac691f00694402b990fbf1f0788db83a51")
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual((ref["engine_version"], ref["pefile_version"]), ("2.1.4", "2024.8.26"))
        for key, path in (("adapter_sha256", Path(adapter.__file__)),
                          ("oracle_sha256", ROOT / "original.py")):
            self.assertEqual(ref[key], hashlib.sha256(path.read_bytes()).hexdigest())
        for output in self.outputs.values():
            self.assertEqual(set(output), {"mind_control", "corner_market"})
            self.assertTrue(all(type(value) is int for value in output.values()))

    def test_wrong_digest_precedes_optional_imports_through_cli(self):
        guard = """
import runpy, sys
class Forbidden:
    def find_spec(self, name, *args):
        if name.split('.')[0] in ('unicorn', 'pefile'):
            raise AssertionError('optional import before digest check')
sys.meta_path.insert(0, Forbidden())
runpy.run_module('diplomacy_probe.pricing_original', run_name='__main__')
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wrong.exe"
            with path.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            request = {"version": 1, "cases": self.suite["cases"][:1]}
            result = subprocess.run([sys.executable, "-S", "-c", guard, "--exe", str(path)],
                                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsupported executable SHA-256", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_rejects_malformed_and_ambiguous_inputs(self):
        baseline = self.suite["cases"][0]
        for field, value in (("population", True), ("population", 0), ("population", 128),
                             ("target_difficulty", 6), ("target_credits", -1),
                             ("buyer_commerce_bonus", 5), ("hq", [0]), ("hq", [1, 0]),
                             ("hq", [64, 0]), ("hq", [False, 0]), ("flat_map", 1),
                             ("stapled", None), ("humans", []), ("state", "unrest"),
                             ("relations", "vendetta"), ("grievance", "pact"),
                             ("facilities", [["creche"]]), ("facilities", ["creche", "creche"]),
                             ("garrison", [None] * 5), ("garrison", [{"encrypted": False}]),
                             ("garrison", [{"plan": "combat", "encrypted": 1}]),
                             ("garrison", [{"plan": "unknown", "encrypted": False}]),
                             ("unexpected", True)):
            with self.subTest(field=field, value=value):
                row = deepcopy(baseline)
                row["input"][field] = value
                with self.assertRaises(ProtocolError):
                    adapter.validate_case(row)
        row = deepcopy(baseline)
        del row["input"]["population"]
        with self.assertRaises(ProtocolError):
            adapter.validate_case(row)
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(baseline, algorithm="other.v1"))

    def test_quoted_prices_at_named_boundaries(self):
        for case_id, direct, market in (
            ("baseline", 375, 375),
            ("hq1-flat0-fac0-staple0", -1, 1200),
            ("hq10-flat0-fac0-staple0", 1200, 1200),
            ("hq10-flat1-fac0-staple0", 120, 120),
            ("hq0-flat0-fac1-staple0", 210, 210),
            ("hq0-flat0-fac2-staple0", 600, 600),
            ("history3-credit0-market0", 375, 375),
            ("history4-credit0-market0", 450, 450),
            ("target-diff5-pop5", 225, 225),
            ("pact-none-normal-former0-comm0-0", 750, 187),
            ("treaty-none-normal-former0-comm0-0", 375, 187),
            ("none-revenge-normal-former0-comm0-0", 562, 562),
            ("none-atrocity-normal-former0-comm0-0", 750, 750),
            ("none-both-normal-former0-comm0-0", 750, 750),
            ("stack2-defense-all-pop5", 375, 375),
            ("stack2-mixed-none-pop5", 450, 450),
            ("stack2-mixed-all-pop5", 600, 600),
            ("stack2-combat-all-pop5", 825, 825),
        ):
            with self.subTest(case_id=case_id):
                self.assertEqual(self.outputs[case_id], dict(mind_control=direct, corner_market=market))

    def test_hq_sentinel_and_positive_market_quotes_over_entire_matrix(self):
        for row in self.suite["cases"]:
            with self.subTest(case_id=row["id"]):
                output = self.outputs[row["id"]]
                self.assertEqual(output["mind_control"] == -1, row["input"]["hq"] == [0, 0])
                self.assertGreater(output["corner_market"], 0)


if __name__ == "__main__":
    unittest.main()
