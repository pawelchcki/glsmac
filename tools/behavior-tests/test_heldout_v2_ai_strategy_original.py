"""Asset-free checks on the blind strategic-AI decisions and state transitions."""

from collections import defaultdict
import unittest

from ai_strategy import colony_original as colony, diplomacy_original as diplomacy
from ai_strategy import governor_original as governor, production_original as production
from ai_strategy import social_original as social, upgrade
from compare import read_json, validate_observations
from heldout_stress_v2.common import HARNESS, case_path


class HeldoutStrategyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(case_path("ai-strategy"))
        record = read_json(HARNESS / "observations/smacx-gog-2.0-heldout-v2-ai-strategy.json")
        outputs = validate_observations(record, suite)
        cls.by_algorithm = defaultdict(list)
        for case in suite["cases"]:
            cls.by_algorithm[case["algorithm"]].append((case, outputs[case["id"]]))

    def test_stratification_and_contracts(self):
        validators = {
            social.ALGORITHM: social.validate,
            **dict.fromkeys((production.BUILD, production.CLAIM, production.MAKING,
                             production.MAINT, production.WANTS), production.validate_case),
            **dict.fromkeys((governor.SPECIALIST, governor.WORKERS), governor.validate_case),
            diplomacy.ALGORITHM: diplomacy.validate_case,
            **dict.fromkeys((colony.SITE, colony.FORMER, upgrade.ALGORITHM), colony.validate_case),
        }
        self.assertEqual(self.by_algorithm.keys(), validators.keys())
        for algorithm, pairs in self.by_algorithm.items():
            self.assertEqual(len(pairs), 136, algorithm)
            for case, _ in pairs:
                validators[algorithm](case)

    def test_policy_scores_and_production_decisions(self):
        policy = self.by_algorithm[social.ALGORITHM]
        self.assertTrue(any(c["input"]["agenda"] == c["input"]["opposition"] for c, _ in policy))
        self.assertGreater(len({tuple(o["recommended"]) for _, o in policy}), 20)
        for _, output in policy:
            self.assertEqual(len(output["recommended"]), 4)
            self.assertTrue(output["scores"])
            self.assertTrue(all(len(row) == 2 for row in output["scores"]))
        outcomes = {
            algorithm: {out[field] for _, out in self.by_algorithm[algorithm]}
            for algorithm, field in ((production.BUILD, "selected_item"), (production.CLAIM, "claimed"),
                                     (production.WANTS, "wanted"), (production.MAKING, "retool_class"),
                                     (production.MAINT, "energy_credits"))
        }
        self.assertEqual(outcomes[production.BUILD], {1, 2, 128})
        self.assertEqual(outcomes[production.CLAIM], {0, 1})
        self.assertEqual(outcomes[production.WANTS], {0, 1})
        self.assertGreater(len(outcomes[production.MAKING]), 3)
        self.assertGreater(len(outcomes[production.MAINT]), 3)

    def test_worker_assignments_and_specialist_winners(self):
        selected = {o["slot"] for _, o in self.by_algorithm[governor.SPECIALIST]}
        self.assertEqual(selected, set(range(7)))
        pairs = self.by_algorithm[governor.WORKERS]
        self.assertEqual({c["input"]["mode"] for c, _ in pairs}, set(governor.MODES))
        for case, out in pairs:
            self.assertEqual(out["worked_mask"].bit_count(), len(out["worked_tiles"]))
            self.assertEqual(len(out["worked_tiles"]) + out["specialist_count"], case["input"]["population"] + 1)

    def test_attack_orders_and_fleet_state(self):
        attacks = self.by_algorithm[diplomacy.ALGORITHM]
        for support in (False, True):
            self.assertEqual({o["wants_to_attack"] for c, o in attacks if c["input"]["support"] == support},
                             {False, True})
        self.assertGreater(len({o["site_value"] for _, o in self.by_algorithm[colony.SITE]}), 3)
        self.assertGreater(len({o["order"] for _, o in self.by_algorithm[colony.FORMER]}), 3)
        fleet = self.by_algorithm[upgrade.ALGORITHM]
        self.assertEqual({o["accepted"] for _, o in fleet}, {False, True})
        self.assertTrue(any(o["accepted"] and o["credits"][0] < c["input"]["credits"] for c, o in fleet))
        for case, out in fleet:
            self.assertEqual(out["credits"][1], case["input"]["human_credits"])
            self.assertEqual(len(out["vehicles"]), case["input"]["count"] + 2)
            if not out["accepted"]:
                self.assertEqual(out["credits"][0], case["input"]["credits"])


if __name__ == "__main__":
    unittest.main()
