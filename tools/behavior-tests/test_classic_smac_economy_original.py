"""Asset-free verification of the Classic economy recording and fixture boundaries."""

from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import tempfile
import unittest

from classic_smac import economy
from classic_smac.economy_social import FACTIONS, RATINGS, SOURCES, stock_inputs
from classic_smac.runtime import EXECUTABLE_SHA256
from compare import read_json, validate_observations
from generate_classic_smac_economy import generate
from original import ProbeError
from protocol import ProtocolError, fingerprint

ROOT = Path(__file__).resolve().parent


class ClassicEconomyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-economy.json")
        cls.record = read_json(ROOT / "observations/smac-gog-classic-economy.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_record_integrity_and_generator(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["engine_version"], "2.1.4")
        self.assertEqual(ref["stock_social_sources"], SOURCES)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "0b0cd1c1f891b4c61795b32bad025ae4fe4b886c90a5de50cc5f739fa180f6c1")
        self.assertEqual(Counter(case["algorithm"] for case in self.suite["cases"]),
                         {economy.SOCIAL: 1852, economy.ENERGY: 1625, economy.HURRY: 905})
        for case in self.suite["cases"]:
            economy.validate(case["algorithm"], case["input"])

    def test_social_proposal_coverage_and_rating_units(self):
        proposals = defaultdict(list)
        for case in self.suite["cases"]:
            if case["algorithm"] != economy.SOCIAL:
                continue
            row = self.outputs[case["id"]]
            faction = case["input"]["faction"]
            if case["id"].startswith("social-"):
                proposals[faction].append(tuple(case["input"]["proposed"]))
            default = self.outputs[f"social-{faction}-0000"]
            self.assertEqual(row["innate_ratings"], default["ratings"])
            for key in ("innate_ratings", "ratings"):
                self.assertEqual(set(row[key]), set(RATINGS))
                self.assertTrue(all(type(v) is int for v in row[key].values()))
            self.assertGreaterEqual(row["upheaval_credits"], 0)
        self.assertEqual(set(proposals), set(FACTIONS))
        for values in proposals.values():
            self.assertCountEqual(values, product(range(4), repeat=4))
        self.assertEqual(self.outputs["price-gaians-human-5-4"]["upheaval_credits"], 625)
        self.assertEqual(self.outputs["price-gaians-human-5-0"]["upheaval_credits"], 0)

    def test_energy_checkpoint_witnesses(self):
        self.assertEqual(self.outputs["split-5-5-5"]["allocation"], dict(economy=0, psych=2, labs=3))
        self.assertEqual(self.outputs["split-0-0-10000"]["allocation"]["economy"], 9999)
        self.assertEqual(self.outputs["hq-64-0-0-0-seam"]["inefficiency"], 3)
        self.assertEqual(self.outputs["hq-64-1-0-0-seam"]["inefficiency"], 37)
        self.assertEqual(self.outputs["facilities-127-11"]["with_facilities"], dict(economy=14, psych=5, labs=15))
        self.assertEqual(self.outputs["imbalance--4-8"]["final"], dict(economy=4, psych=0, labs=49))

    def test_payment_and_quote_only_state(self):
        for case in self.suite["cases"]:
            if case["algorithm"] != economy.HURRY:
                continue
            inputs = case["input"]
            row = self.outputs[case["id"]]
            payment = inputs["payment"]
            self.assertIs(row["partial_hurry_flag"], type(payment) is int)
            if payment is None:
                self.assertEqual((row["accumulated_minerals"], row["energy_credits"]),
                                 (inputs["minerals"], inputs["credits"]))
            elif payment == "full":
                self.assertEqual(row["accumulated_minerals"], row["target_minerals"])
                self.assertEqual(inputs["credits"] - row["energy_credits"], row["full_cost_energy"])
            else:
                self.assertEqual(inputs["credits"] - row["energy_credits"], min(inputs["credits"], payment))
        self.assertEqual(self.outputs["pay.-68.10.full"],
                         dict(full_cost_energy=560, target_minerals=80, accumulated_minerals=80,
                              energy_credits=99440, partial_hurry_flag=False))
        self.assertEqual(self.outputs["formers.partial"]["accumulated_minerals"], 11)

    def test_fixture_rejection(self):
        fixtures = {case["algorithm"]: case["input"] for case in self.suite["cases"]}
        for algorithm, overrides in ((economy.SOCIAL, {"faction": "aliens"}),
                                     (economy.SOCIAL, {"faction": "caretake"}),
                                     (economy.SOCIAL, {"proposed": [0, 0, False, 0]}),
                                     (economy.ENERGY, {"flat": 1}),
                                     (economy.ENERGY, {"facilities": ["tree_farm"] * 2}),
                                     (economy.HURRY, {"item": -106}),
                                     (economy.HURRY, {"payment": False})):
            with self.subTest(algorithm=algorithm, overrides=overrides), self.assertRaises(ProtocolError):
                economy.validate(algorithm, {**fixtures[algorithm], **overrides})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "alpha.txt").write_text("sample")
            with self.assertRaisesRegex(ProbeError, "unrecognized stock rules file"):
                stock_inputs(path)


if __name__ == "__main__":
    unittest.main()
