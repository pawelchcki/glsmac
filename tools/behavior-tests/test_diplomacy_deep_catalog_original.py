"""Check that the standalone diplomacy catalog covers exactly its recorded suites."""

from pathlib import Path
import unittest

from audit import load_references

ROOT = Path(__file__).resolve().parent


class DiplomacyDeepCatalogTests(unittest.TestCase):
    def test_one_case_file_and_record_per_topic(self):
        rows = load_references(ROOT / "diplomacy_deep/reference-catalog.json")
        self.assertEqual({row["id"] for row in rows}, {
            f"diplomacy-deep-{topic}" for topic in ("acquisition", "council", "probe", "trade", "treaty")
        })
        for row in rows:
            self.assertEqual(row["cases"], f"cases/{row['id']}.json")
            self.assertEqual(row["observations"], f"observations/smacx-gog-2.0-{row['id']}.json")
        for field, pattern in (("cases", "cases/diplomacy-deep-*.json"),
                               ("observations", "observations/smacx-gog-2.0-diplomacy-deep-*.json")):
            self.assertEqual({row[field] for row in rows},
                             {path.relative_to(ROOT).as_posix() for path in ROOT.glob(pattern)})
