"""Asset-free checks of the Classic colony, terraforming and fleet contracts."""

from collections import Counter
import hashlib
from pathlib import Path
import unittest

from ai_strategy.checks import WorldSuiteChecks
from classic_smac.runtime import EXECUTABLE_SHA256
from classic_smac_ai import colony_original as colony, colony_upgrade
from compare import read_json, validate_observations
from generate_classic_smac_ai_colony import generate
from protocol import fingerprint


ROOT = Path(__file__).resolve().parent


class ClassicColonyTests(WorldSuiteChecks, unittest.TestCase):
    adapter = colony
    generate = staticmethod(generate)

    @classmethod
    def setUpClass(cls):
        cls.inputs = ROOT / "cases/classic-smac-ai-colony.json"
        cls.suite = read_json(cls.inputs)
        cls.record = read_json(ROOT / "observations/smac-gog-classic-ai-colony.json")
        cls.output = validate_observations(cls.record, cls.suite)

    def test_repeat_and_provenance(self):
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((ref["engine"], ref["engine_version"], ref["pefile_version"]),
                         ("unicorn", "2.1.4", "2024.8.26"))
        self.assertEqual(ref["entries"], {k: hex(v) for k, v in colony.ENTRIES.items()})
        for path, digest in ref["source_sha256"].items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest)
        self.assertEqual(fingerprint(self.record["observations"]), "dfdaba2eb5a646d3fa891d01bb7536cccd434d0d558bae46adff1cbf37f455cf")

    def test_fixture_population(self):
        counts = Counter(case["algorithm"] for case in self.suite["cases"])
        self.assertEqual(counts, {colony.SITE: 888, colony.FORMER: 1514,
                                  colony_upgrade.ALGORITHM: 512})

    def test_invalid_fixtures(self):
        self.invalid(colony.SITE, x=1, y=0)
        self.invalid(colony.SITE, seed=65536)
        self.invalid(colony.SITE, water_mode=1)
        self.invalid(colony.FORMER, known_mask=True)
        self.invalid(colony.FORMER, nearby_sea=[None])
        self.invalid(colony.FORMER, turn=-1)
        self.invalid(colony_upgrade.ALGORITHM, count=5)
        self.invalid(colony_upgrade.ALGORITHM, prototyped=1)

    def test_site_deposits_and_turn_boundary(self):
        for case, score in (("site-deposits-rolling-river-none", 4),
                            ("site-deposits-rolling-river-nutrient", 15),
                            ("site-spacing-2-none-150-seam", 5),
                            ("site-spacing-2-none-151-seam", 3)):
            self.assertEqual(self.output[case], {"site_value": score})

    def test_classic_location_only_on_paired_water_labels(self):
        sites = [case for case in self.suite["cases"] if case["algorithm"] == colony.SITE]
        toggles = {}
        for case in sites:
            inputs = dict(case["input"])
            mode = inputs.pop("water_mode")
            toggles.setdefault(tuple(sorted(inputs.items())), {})[mode] = self.output[case["id"]]
        paired = [scores for scores in toggles.values() if len(scores) == 2]
        self.assertEqual(len(paired), 336)
        for scores in paired:
            self.assertEqual(scores[False], scores[True])
        self.assertEqual(self.output["site-deposits-shelf-shelf-none"], {"site_value": 1})
        self.assertEqual(self.output["site-deposits-shelf-shelf-nutrient"], {"site_value": 7})

    def test_competing_former_orders(self):
        for case, order in (("former-sea-balance-0-1-1", 7), ("former-sea-balance-0-1-2", 6),
                            ("former-sea-balance-1-1-2", 7), ("former-unlocks-kelp-0", 0)):
            self.assertEqual(self.output[case], {"order": order})

    def test_upgrade_budget_and_ownership(self):
        declined = self.output["upgrade-budget-151-count1-rows2"]
        accepted = self.output["upgrade-budget-152-count1-rows2"]
        self.assertFalse(declined["accepted"])
        self.assertEqual(declined["credits"], [151, 100])
        self.assertTrue(accepted["accepted"])
        self.assertEqual(accepted["credits"], [132, 100])
        self.assertEqual(accepted["unit_counts"], [[0, 2], [1, 0]])
        self.assertEqual(accepted["queues"], [[66, -3, 66, 66], [65, -3, 66, 65]])
        self.assertEqual(accepted["design_flags"], [4, 5])
        self.assertEqual(accepted["vehicles"][-1], declined["vehicles"][-1])


if __name__ == "__main__":
    unittest.main()
