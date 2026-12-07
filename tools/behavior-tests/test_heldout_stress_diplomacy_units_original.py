"""Asset-free checks for diplomacy, unit and facility fixture and checkpoint coverage."""

import json
from collections import Counter, defaultdict
from pathlib import Path
import unittest

from compare import validate_observations


HARNESS = Path(__file__).resolve().parent


class DiplomacyUnitsCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        topic = "heldout-stress-diplomacy-units.json"
        suite = json.loads((HARNESS / "cases" / topic).read_text())
        record = json.loads((HARNESS / "observations" / ("smacx-gog-2.0-" + topic)).read_text())
        outputs = validate_observations(record, suite)
        cls.by_algorithm = defaultdict(list)
        for row in suite["cases"]:
            cls.by_algorithm[row["algorithm"]].append((row["input"], outputs[row["id"]]))

    def assert_endpoints(self, values, lo, hi):
        self.assertEqual((min(values), max(values)), (lo, hi))

    def test_stratification(self):
        names = {
            "probe.base_mind_control_price.v1", "diplomacy.council_votes_and_eligibility.v1",
            "diplomacy.friction_mood_patience.v1", "probe.morale_and_mission_rates.v1",
            "diplomacy.two_party_atrocity.v1", "units_facilities.repair.v1",
            "unit.mobility_capacity_range.v1", "base.nutrient_growth_decision.v1",
            "base.facility_upkeep.v1", "unit.base_production_quote.v1",
        }
        self.assertEqual({name: len(rows) for name, rows in self.by_algorithm.items()},
                         dict.fromkeys(names, 160))

    def test_diplomacy_boundaries_and_rosters(self):
        prices = self.by_algorithm["probe.base_mind_control_price.v1"]
        self.assert_endpoints([v["target_credits"] for v, _ in prices], 0, 4095)
        self.assertEqual({len(v["garrison"]) for v, _ in prices}, set(range(5)))
        self.assertIn(-1, [o["mind_control"] for _, o in prices])
        councils = self.by_algorithm["diplomacy.council_votes_and_eligibility.v1"]
        self.assert_endpoints([len(v["bases"]) for v, _ in councils], 0, 16)
        self.assertEqual({len(v["living"]) for v, _ in councils}, set(range(8)))
        for _, observed in councils:
            self.assertEqual([f["faction"] for f in observed["factions"]], list(range(1, 8)))

        friction = self.by_algorithm["diplomacy.friction_mood_patience.v1"]
        self.assert_endpoints([v["cached"] for v, _ in friction], -128, 128)
        self.assert_endpoints([n for v, _ in friction for n in v["deltas"]], -128, 128)
        for values, observed in friction:
            self.assertEqual(len(values["deltas"]), len(observed["checkpoints"]))
        probes = self.by_algorithm["probe.morale_and_mission_rates.v1"]
        self.assertEqual({v["risk"] for v, _ in probes}, {-1, 0, 1, 2})
        self.assertEqual({o["effective_morale"] for _, o in probes}, set(range(2, 7)))
        self.assert_endpoints([len(v["technologies"]) for v, _ in probes], 0, 4)
        penalties = self.by_algorithm["diplomacy.two_party_atrocity.v1"]
        self.assertEqual({v["event"] for v, _ in penalties}, {"ordinary", "major"})
        self.assert_endpoints([v["sanctions"] for v, _ in penalties], 0, 1000)
        self.assertTrue(any(o["sanctions"] > v["sanctions"] for v, o in penalties))

    def test_unit_and_base_boundaries(self):
        repair = self.by_algorithm["units_facilities.repair.v1"]
        self.assertEqual(Counter(v["action"] for v, _ in repair), {"monolith": 80, "repair_phase": 80})
        self.assert_endpoints([v["damage"] for v, _ in repair], 0, 39)
        self.assertEqual({o["checkpoint"] for _, o in repair},
                         {"before_upgrade", "before_unit_skip", "encounter_exit", "before_message_pump"})
        mobility = self.by_algorithm["unit.mobility_capacity_range.v1"]
        self.assertEqual(Counter(v["query"] for v, _ in mobility),
                         dict.fromkeys(("speed", "transport", "cargo", "drop", "fuel"), 32))
        self.assert_endpoints([v["width"] for v, _ in mobility if v["query"] == "drop"], 4, 512)
        self.assertTrue(any(o.get("turn_upkeep", {}).get("checkpoint") == "before_vehicle_destruction"
                            for _, o in mobility))
        growth = self.by_algorithm["base.nutrient_growth_decision.v1"]
        self.assert_endpoints([v["stock"] for v, _ in growth], -32, 4096)
        self.assert_endpoints([v["population"] for v, _ in growth], 1, 127)
        self.assertEqual({o["growth"]["checkpoint"] for _, o in growth}, {
            "stagnation_return", "surplus_applied", "normal_growth_before_recalculation",
            "starvation_notice_dispatch", "hab_limit_before_notice", "boom_before_recalculation",
        })
        upkeep = self.by_algorithm["base.facility_upkeep.v1"]
        self.assertEqual({o["checkpoint"] for _, o in upkeep},
                         {"return", "refunded", "base_rules_return", "prerequisite_return"})
        self.assert_endpoints([len(v["facilities"]) for v, _ in upkeep if "facilities" in v], 1, 8)
        production = self.by_algorithm["unit.base_production_quote.v1"]
        self.assert_endpoints([v["stored_rows"] for v, _ in production], 0, 255)
        self.assertEqual({o["has_prototype_surcharge"] for _, o in production}, {False, True})


if __name__ == "__main__":
    unittest.main()
