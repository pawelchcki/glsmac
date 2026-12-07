"""Verify every tactical archive pairing, ordered output and edition difference offline."""
from collections import Counter
import unittest

from audit import load_references
from classic_smac.edition_matrix import ROOT
from classic_smac_combat import edition_matrix as editions
from protocol import fingerprint

# Each digest covers the complete matrix and both ordered archives of (ID, output).
DIGESTS = {
    "strength": "792053985934f76e9a4f7e9d74d09d9169a396810238479c239c65957898ecb8",
    "defender": "7efa5f312f9775a9560f8cff47313e03c77e651549cb74c821d77ea4a75acc1d",
    "promotion": "c93a9c7d474dc4490a095e9830f4307590fe554b5b73a316cdb0a3c37472aa09",
    "resolution": "9c6bcf178ec5efaf5f52eb54ee910036abd9752dde1253ea142a74a230ef9a10",
    "planetary": "b05f79d9dc41c35247174bd9d33ac6f97b12c836593acd0595212289c0b18855",
}


class TacticalEditionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {topic: list(editions.matrix(topic)) for topic in editions.TOPICS}

    def test_complete_records_and_witnesses_for_both_editions(self):
        for topic, rows in self.rows.items():
            with self.subTest(topic=topic):
                left = [(case["id"], out) for _, case, out in editions.entries(topic, True)]
                right = [(case["id"], out) for _, case, out in editions.entries(topic, False)]
                self.assertCountEqual([row["id"] for row in rows if "id" in row], [key for key, _ in left])
                self.assertEqual({key for row in rows for _, key in row["smax"]}, {key for key, _ in right})
                self.assertEqual(fingerprint([rows, left, right]), DIGESTS[topic])

    def test_published_matrix_and_catalog_paths(self):
        table = editions.summary_table()
        self.assertIn(table, (ROOT / "classic_smac_combat/edition-diff-ct.md").read_text())
        catalog = load_references(ROOT / "classic_smac_combat/reference-catalog.json")
        self.assertEqual([entry["id"] for entry in catalog], ["classic-smac-ct-" + t for t in editions.TOPICS])
        for column, glob in (("cases", "cases/classic-smac-ct-*.json"),
                             ("observations", "observations/smac-gog-classic-ct-*.json")):
            self.assertEqual({entry[column] for entry in catalog}, {str(p.relative_to(ROOT)) for p in ROOT.glob(glob)})

    def test_shared_fields_and_resolution_dispatch(self):
        counts = Counter()
        notices = set()
        for topic, rows in self.rows.items():
            for row in rows:
                kind = row.get("difference_kind", row["status"])
                counts[kind] += 1
                if kind == "smax_field":
                    self.assertEqual(topic, "strength")
                    self.assertEqual(row["differences"], [
                        {"path": '$["battle_state"]', "actual": [0, 0], "expected_missing": True}])
                if kind not in ("dispatch", "diplomacy"):
                    continue
                left, right = row["classic_output"], row["smax_output"]
                self.assertEqual(right["atrocity_arguments"], [*left["atrocity_arguments"], 0])
                self.assertEqual(len(left["atrocity_arguments"]), 3)
                if kind == "dispatch":
                    self.assertEqual(row["differences"], [
                        {"path": '$["atrocity_arguments"].length', "expected": 3, "actual": 4}])
                    continue
                self.assertEqual(row["input"]["stage"], "gas_decision")
                self.assertEqual((left["activated"], left["offense"]), (1, 382))
                after = dict(left["diplomacy_after"])
                if after.pop("checkpoint") == "before_sanction_notice":
                    notices.add(row["id"])
                    self.assertEqual((after["atrocities"], after["sanctions_after_notice"]), (1, 10))
                    self.assertEqual(right["diplomacy_after"]["sanctions"], 0)
                else:
                    self.assertEqual(after, right["diplomacy_after"])
        self.assertEqual(notices, {f"gas_decision-{n}" for n in (3904, 3908, 3952, 3956)})
        self.assertEqual(counts, dict(equal=8805, smax_field=1060, dispatch=480, diplomacy=14,
                                      classic_only=144, smax_only=2560))

    def test_analogous_planetary_events_bind_separate_contracts(self):
        rows = list(editions.planetary_atrocity_pairs())
        unmatched = {r["id"] for r in self.rows["planetary"] if r["status"] == "classic_only"}
        self.assertEqual(len(rows), 144)
        self.assertEqual({r["id"] for r in rows}, unmatched)
        for row in rows:
            self.assertNotEqual(row["classic_algorithm"], row["smax_algorithm"])
            self.assertEqual(row["differences"], [])
            self.assertEqual(len(row["classic_output"]["diplomacy_after"]), 9)
