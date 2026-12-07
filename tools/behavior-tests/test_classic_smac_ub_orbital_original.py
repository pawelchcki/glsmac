"""Asset-free checks for the Classic orbital and specialist recordings."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256
from classic_smac_units_base import orbital
from compare import read_json, validate_observations
from generate_classic_smac_ub_orbital import generate
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).resolve().parent


class OrbitalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-ub-orbital.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-ub-orbital.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_record_and_fixture_coverage(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual((ref["executable_sha256"], ref["engine_version"], ref["pefile_version"]),
                         (EXECUTABLE_SHA256, "2.1.4", "2024.8.26"))
        self.assertEqual(hashlib.sha256(Path(orbital.__file__).read_bytes()).hexdigest(), ref["adapter_sha256"])
        self.assertEqual(fingerprint(self.record["observations"]), "2ff9d6cbac4ce5d75ce851027d0a94e1618ebe15d53d7c79f61e941af6d557aa")
        cases = self.suite["cases"]
        self.assertEqual(Counter(c["algorithm"] for c in cases),
                         {orbital.satellites.ALGORITHM: 1004, orbital.specialists.ALGORITHM: 2036})
        for case in cases:
            orbital.validate(case)

    def test_project_ownership_and_independent_intake_rows(self):
        for owner in range(1, 8):
            def values(built, host, inventory):
                out = self.outputs[f"host-{owner}-{built}-{host}-unbuilt-{inventory}"]
                return tuple(out[k] for k in ("nutrient", "mineral", "energy", "fourth_intake_row"))

            self.assertEqual(values(0, "elsewhere", 1), (5, 7, 7, 0))
            self.assertEqual(values(0, "local", 1), (5, 7, 7, 0))
            self.assertEqual(values(0, "foreign", 1), (3, 4, 5, 0))
            self.assertEqual(values(1, "foreign", 1), (5, 7, 7, 0))
            self.assertEqual(values(1, "local", 3), (0, 0, 0, 0))

    def test_offered_jobs_saved_assignments_income_and_mood(self):
        new = self.outputs["menu.1.technician.5.0"]
        edit = self.outputs["menu.1.technician.5.1"]
        self.assertEqual(new["offered_jobs"], ["doctor", "engineer"])
        self.assertEqual(edit["offered_jobs"], ["technician", "doctor", "engineer"])
        self.assertEqual(edit["assigned_jobs"], ["engineer"])
        self.assertEqual(edit["specialist_income"], dict(economy=3, psych=0, labs=2))
        overflow = self.outputs["packed.64.31"]
        self.assertEqual((overflow["best_job"], len(overflow["assigned_jobs"])), ("transcend", 16))
        self.assertEqual(overflow["specialist_income"], dict(economy=133, psych=118, labs=246))
        self.assertFalse(self.outputs["rule.4.engineer.2.4"]["qualifies_for_golden_age"])
        self.assertTrue(self.outputs["rule.4.doctor.2.4"]["qualifies_for_golden_age"])
        for identity in ("menu.1.technician.5.1", "mood.doctor.8.5.4", "packed.64.31"):
            rows = self.outputs[identity]["psych_rows"]
            self.assertEqual(len(rows), 5)
            self.assertEqual(rows[-1], self.outputs[identity]["final_mood"])

    def test_unrepresentable_host_invalid_roster_and_fingerprint(self):
        sample = self.suite["cases"][0]
        with self.assertRaisesRegex(ProtocolError, "Cloudbase Academy"):
            orbital.validate(dict(sample, input=dict(sample["input"], cloudbase_academy="local")))
        specialist = next(c for c in self.suite["cases"] if c["algorithm"] == orbital.specialists.ALGORITHM)
        with self.assertRaisesRegex(ProtocolError, "exceeds population"):
            orbital.validate(dict(specialist, input=dict(specialist["input"], population=1, jobs=["doctor"] * 2)))
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "terran.exe"
            exe.write_bytes(b"wrong edition")
            result = subprocess.run([sys.executable, "-S", "-m", "classic_smac_units_base.orbital", "--exe", exe],
                                    cwd=ROOT, input=json.dumps(dict(version=1, cases=[sample])), text=True,
                                    capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unsupported executable SHA-256", result.stderr)
        self.assertFalse(result.stdout)
