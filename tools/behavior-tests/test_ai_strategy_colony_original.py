"""Asset-free colony, former and design-upgrade witnesses."""

import unittest

from ai_strategy import colony_original as colony, upgrade
from ai_strategy.checks import WorldSuiteChecks
from generate_ai_strategy_colony import generate


class ColonyTests(WorldSuiteChecks, unittest.TestCase):
    topic = "colony"
    adapter = colony
    generate = staticmethod(generate)
    sources = ("world.py", "colony_original.py", "upgrade.py")
    output_hash = "da8acf5a2883d2c7c9208e7aa5ce6e3e926da5649944dc92eab61d613b7abf29"

    def test_deposits_and_fungus_turn_boundary(self):
        for case, score in (("site-deposits-rolling-river-none", 4),
                            ("site-deposits-rolling-river-nutrient", 15),
                            ("site-spacing-2-none-150-seam", 5),
                            ("site-spacing-2-none-151-seam", 3)):
            self.assertEqual(self.output[case], {"site_value": score})
        scores = {o["site_value"] for o in self.output.values() if "site_value" in o}
        self.assertIn(0, scores)
        self.assertIn(15, scores)
        self.assertTrue(all(0 <= score <= 15 for score in scores))

    def test_former_order_competitions(self):
        for case, order in (("former-sea-balance-0-1-1", 7), ("former-sea-balance-0-1-2", 6),
                            ("former-sea-balance-1-1-2", 7), ("former-unlocks-kelp-0", 0),
                            ("former-arid-8-0-0", 0), ("former-arid-8-0-1", 7)):
            self.assertEqual(self.output[case], {"order": order})
        self.assertEqual({o["order"] for o in self.output.values() if "order" in o},
                         {0, 4, 6, 7, 8, 14, 20})

    def test_upgrade_credits_queues_and_owner_isolation(self):
        declined = self.output["upgrade-budget-151-count1-rows2"]
        accepted = self.output["upgrade-budget-152-count1-rows2"]
        self.assertFalse(declined["accepted"])
        self.assertEqual(declined["credits"], [151, 100])
        self.assertTrue(accepted["accepted"])
        self.assertEqual(accepted["credits"], [132, 100])
        self.assertEqual(accepted["design_flags"], [4, 5])
        self.assertEqual(accepted["unit_counts"], [[0, 2], [1, 0]])
        self.assertEqual(accepted["queues"], [[66, -3, 66, 66], [65, -3, 66, 65]])
        self.assertEqual(accepted["vehicles"][-1], declined["vehicles"][-1])

    def test_invalid_fixtures(self):
        self.invalid(colony.SITE, x=1, y=0)
        self.invalid(colony.SITE, seed=65536)
        self.invalid(colony.SITE, water_mode=1)
        self.invalid(colony.FORMER, known_mask=True)
        self.invalid(colony.FORMER, nearby_sea=[None])
        self.invalid(colony.FORMER, turn=-1)
        self.invalid(upgrade.ALGORITHM, count=5)
        self.invalid(upgrade.ALGORITHM, prototyped=1)


if __name__ == "__main__":
    unittest.main()
