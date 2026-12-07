"""Verify the standalone expansion catalog registers each of its evidence pairs."""

from pathlib import Path
import unittest

from audit import load_references
from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "smax_expansion/reference-catalog.json"


class ExpansionCatalogTests(unittest.TestCase):
    def test_exact_registration_and_reproduction_files(self):
        refs = load_references(CATALOG)
        for key, pattern in (("cases", "cases/smax-expansion-*.json"),
                             ("observations", "observations/smacx-gog-2.0-smax-expansion-*.json")):
            self.assertEqual({entry[key] for entry in refs},
                             {str(p.relative_to(ROOT)) for p in ROOT.glob(pattern)})
        topics = {"alien", "factions", "native", "nexus", "projects"}
        self.assertEqual({entry["id"] for entry in refs}, {f"smax-expansion-{t}" for t in topics})
        for entry in refs:
            suite_id = entry["id"]
            self.assertEqual(entry["cases"], f"cases/{suite_id}.json")
            self.assertEqual(entry["observations"], f"observations/smacx-gog-2.0-{suite_id}.json")
            topic = suite_id.removeprefix("smax-expansion-")
            for path in (f"smax_expansion/{topic}.md", f"smax_expansion/{topic}_original.py",
                         f"generate_smax_expansion_{topic}.py", f"test_smax_expansion_{topic}_original.py"):
                self.assertTrue((ROOT / path).is_file(), path)

    def test_each_record_is_bound_to_the_pinned_executable_and_complete_suite(self):
        total = 0
        for entry in load_references(CATALOG):
            with self.subTest(suite=entry["id"]):
                record = read_json(ROOT / entry["observations"])
                suite = read_json(ROOT / entry["cases"])
                total += len(validate_observations(record, suite))
                self.assertEqual(record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
                self.assertEqual(record["repeat"], 2)
        self.assertEqual(total, 8726)
