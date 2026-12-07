"""Asset-free input, branch coverage, provenance and readback checks for specialists."""

from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from base_lifecycle import specialists_original as specialists
from compare import read_json, validate_observations
from generate_base_lifecycle_specialists import generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "cases/base-lifecycle-specialists.json"
RECORD = ROOT / "observations/smacx-gog-2.0-base-lifecycle-specialists.json"
ADAPTER = ROOT / "base_lifecycle/specialists_original.py"


def run_without_site_packages(path, cases):
    return subprocess.run([sys.executable, "-S", str(ADAPTER), "--exe", str(path)],
                          input=json.dumps({"version": 1, "cases": cases}),
                          capture_output=True, text=True, timeout=10)


class SpecialistTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.rows = validate_observations(cls.record, cls.suite)
        cls.sample = cls.suite["cases"][0]

    def test_generator_and_recording_provenance(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(hashlib.sha256(RECORD.read_bytes()).hexdigest(),
                         "0f2aa4777cb769cd2e8798e93b4b7f094f2a4bfee639314ee4758b2d53e68820")
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["contract"], specialists.ALGORITHM)
        self.assertEqual(ref["unicorn_version"], "2.1.4")
        sources = [ADAPTER, ROOT / "original.py", ROOT / "economy/reference_runner.py",
                   *specialists.DEPENDENCIES]
        self.assertEqual(ref["source_sha256"], {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                                for p in sources})

    def test_ownership_population_and_saved_slot_matrices(self):
        cases = self.suite["cases"]
        self.assertEqual(Counter(c["id"].partition(".")[0] for c in cases),
                         dict(menu=1344, mood=338, rule=294, packed=60))
        self.assertEqual(len({json.dumps(c["input"], sort_keys=True) for c in cases}), len(cases))
        subsets = {tuple(t for i, t in enumerate(specialists.TECHS) if mask & (1 << i))
                   for mask in range(32)}
        menus = [c["input"] for c in cases if c["id"].startswith("menu.")]
        self.assertEqual({(tuple(d["known_techs"]), d["jobs"][0], d["population"], d["edited_slot"])
                          for d in menus}, set(product(subsets, specialists.NAMES, (4, 5, 6), (0, None))))
        packed = [c["input"] for c in cases if c["id"].startswith("packed.")]
        self.assertEqual({len(d["jobs"]) + d["overflow"] for d in packed},
                         {7, 8, 9, 15, 16, 17, 18, 24, 32, 64})

    def test_original_output_shapes_and_population_units(self):
        for case in self.suite["cases"]:
            data = case["input"]
            out = self.rows[case["id"]]
            with self.subTest(case=case["id"]):
                specialists.validate_input(data)
                self.assertEqual(case["algorithm"], specialists.ALGORITHM)
                self.assertEqual(set(out), {"offered_jobs", "best_job", "assigned_jobs",
                                            "specialist_income", "psych_rows", "final_mood",
                                            "qualifies_for_golden_age"})
                self.assertIn(out["best_job"], specialists.ROLES)
                self.assertEqual(out["offered_jobs"], [n for n in specialists.NAMES
                                                       if n in out["offered_jobs"]])
                self.assertEqual(len(data["jobs"]), len(out["assigned_jobs"]))
                self.assertTrue(all(n in specialists.ROLES for n in out["assigned_jobs"]))
                self.assertEqual(set(out["specialist_income"]), {"psych", "economy", "labs"})
                self.assertTrue(all(type(v) is int and v >= 0 for v in out["specialist_income"].values()))
                self.assertIs(type(out["qualifies_for_golden_age"]), bool)
                self.assertEqual(len(out["psych_rows"]), 5)
                for row in [*out["psych_rows"], out["final_mood"]]:
                    self.assertEqual(set(row), {"talents", "drones", "superdrones"})
                    self.assertTrue(all(type(v) is int and 0 <= v <= data["population"]
                                        for v in row.values()))
                self.assertEqual(out["psych_rows"][-1], out["final_mood"])

    def test_chooser_size_and_obsolete_current_role(self):
        self.assertEqual(self.rows["menu.0.doctor.4.0"]["offered_jobs"], ["doctor"])
        self.assertEqual(self.rows["menu.0.doctor.5.0"]["offered_jobs"], ["technician", "doctor"])
        self.assertEqual(self.rows["menu.1.technician.5.0"]["offered_jobs"], ["doctor", "engineer"])
        editing = self.rows["menu.1.technician.5.1"]
        self.assertEqual(editing["offered_jobs"], ["technician", "doctor", "engineer"])
        self.assertEqual(editing["assigned_jobs"], ["engineer"])
        self.assertEqual(editing["specialist_income"], dict(economy=3, psych=0, labs=2))
        self.assertEqual(self.rows["menu.4.librarian.5.0"]["assigned_jobs"], ["thinker"])
        self.assertEqual(self.rows["menu.8.doctor.5.0"]["assigned_jobs"], ["empath"])

    def test_single_assignments_mood_and_overflow_readback(self):
        for role, mask, points in (("technician", 0, (3, 0, 0)), ("doctor", 0, (0, 2, 0)),
                                   ("librarian", 2, (0, 0, 3)), ("engineer", 1, (3, 0, 2)),
                                   ("empath", 8, (2, 2, 0)), ("thinker", 4, (0, 1, 3)),
                                   ("transcend", 16, (2, 2, 4))):
            out = self.rows[f"menu.{mask}.{role}.5.0"]
            self.assertEqual(out["assigned_jobs"], [role])
            self.assertEqual(out["specialist_income"], dict(zip(("economy", "psych", "labs"), points)))
        out = self.rows["packed.64.31"]
        self.assertEqual(len(out["assigned_jobs"]), 16)
        self.assertEqual(out["specialist_income"], dict(economy=133, psych=118, labs=246))
        self.assertEqual(out["best_job"], "transcend")
        out = self.rows["mood.doctor.8.5.4"]
        self.assertEqual([(r["drones"], r["talents"]) for r in out["psych_rows"]],
                         [(4, 0), (2, 2), (2, 2), (2, 2), (2, 2)])
        self.assertFalse(out["qualifies_for_golden_age"])
        self.assertFalse(self.rows["rule.4.engineer.2.4"]["qualifies_for_golden_age"])
        self.assertTrue(self.rows["rule.4.doctor.2.4"]["qualifies_for_golden_age"])

    def test_rejects_bad_requests_before_loading_assets(self):
        invalid = ({"jobs": ["alien"]}, {"jobs": [None]}, {"jobs": "doctor"}, {"jobs": ["doctor"] * 17},
                   {"overflow": 1}, {"population": 1, "jobs": ["doctor"] * 2}, {"edited_slot": True},
                   {"edited_slot": 1}, {"minimum_size": False}, {"population": 65}, {"difficulty": 6},
                   {"social_talent": -4}, {"known_techs": [10, 10]}, {"known_techs": [64, 32]},
                   {"known_techs": [None]}, {"known_techs": [False]}, {"extra": "key"})
        for update in invalid:
            with self.subTest(update=update), self.assertRaises(ProtocolError):
                specialists.validate_input(dict(self.sample["input"], **update))
        bad = dict(self.sample, id="bad", input=dict(self.sample["input"], known_techs=[88]))
        result = run_without_site_packages("/unused", [self.sample, bad])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("known_techs", result.stderr)
        result = run_without_site_packages("/unused", [dict(self.sample, algorithm="unrelated")])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unsupported algorithm", result.stderr)

    def test_fingerprint_rejection_precedes_optional_dependencies(self):
        with tempfile.TemporaryDirectory() as directory:
            wrong = Path(directory) / "terranx.exe"
            with wrong.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = run_without_site_packages(wrong, [self.sample])
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256", result.stderr)


if __name__ == "__main__":
    unittest.main()
