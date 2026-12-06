"""Validate the entire edition comparison offline, including every differing field."""

from collections import Counter
import unittest

from audit import load_references
from classic_smac import edition_matrix as editions
from protocol import fingerprint


class EditionMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {topic: editions.matrix(topic) for topic in editions.SMAX_REFERENCES}

    def test_catalog_and_totals(self):
        references = load_references(editions.ROOT / "classic_smac/reference-catalog.json")
        self.assertEqual({row["id"] for row in references},
                         {"classic-smac-" + topic for topic in self.results})
        for row in references:
            topic = row["id"].removeprefix("classic-smac-")
            self.assertEqual(row["cases"], f"cases/classic-smac-{topic}.json")
            self.assertEqual(row["observations"], f"observations/smac-gog-classic-{topic}.json")
        expected = {"core": (7618, 0, 0), "combat": (2199, 0, 0),
                    "economy": (4280, 102, 0), "tiles": (1080, 0, 1311)}
        for topic, (summary, _) in self.results.items():
            total = sum(summary.values(), Counter())
            with self.subTest(topic=topic):
                self.assertEqual(tuple(total[k] for k in ("equal", "different", "unpaired")), expected[topic])
                self.assertEqual({alg for alg, counts in summary.items() if counts["unpaired"]},
                                 {"classic.worker_tile_yields.v1", "world.former_work_estimate.v1"}
                                 if topic == "tiles" else set())

    def test_every_difference_is_a_verified_raw_hurry_id_witness(self):
        changes = self.results["economy"][1]
        self.assertEqual({(d["algorithm"], d["input"]["item"]) for d in changes},
                         {("economy.base_hurry.v1", -68)})
        fields = Counter(delta["path"] for row in changes for delta in row["differences"])
        self.assertEqual(fields, {'$["full_cost_energy"]': 102, '$["accumulated_minerals"]': 18,
                                  '$["energy_credits"]': 4})
        by_id = {row["id"]: row for row in changes}
        full = by_id["pay.-68.10.full"]
        self.assertEqual((full["classic"]["full_cost_energy"], full["smax"]["full_cost_energy"]), (560, 140))
        self.assertEqual(fingerprint(changes), "74f82693232cd62f81decbb767bdf8be459d7ddb41ffb37deaf35e4e7b90d6b4")

    def test_pairs_require_typed_inputs_and_the_same_contract(self):
        row = {"id": "test", "algorithm": "fixture.v1", "input": {"value": True}}
        key = editions.shared_key(row)
        self.assertEqual(key, editions.shared_key(dict(row, id="another-id")))
        self.assertNotEqual(key, editions.shared_key(dict(row, algorithm="fixture.v2")))
        self.assertNotEqual(key, editions.shared_key(dict(row, input={"value": 1})))


if __name__ == "__main__":
    unittest.main()
