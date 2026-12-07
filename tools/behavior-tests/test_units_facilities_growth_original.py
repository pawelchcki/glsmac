"""Asset-free checks for the original population and nutrient decision record."""

import unittest

from protocol import ProtocolError
from units_facilities.evidence import EvidenceMixin
from units_facilities.growth_original import BOOLEANS, LIMITS, validate_case


class GrowthEvidence(EvidenceMixin, unittest.TestCase):
    topic = "growth"
    case_count = 1471
    observation_sha256 = "152fa237ab76dd7b319d6ad4d8c9927295d26e4e9bd8833d0b0c36f40240d150"

    def test_bad_fixtures(self):
        row = self.suite["cases"][0]
        self.assertEqual(validate_case(row), row["input"])
        for key, (low, high) in LIMITS.items():
            for value in (low - 1, high + 1, True, 1.5):
                with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                    validate_case({**row, "input": {**row["input"], key: value}})
        for key in BOOLEANS:
            with self.subTest(key=key), self.assertRaises(ProtocolError):
                validate_case({**row, "input": {**row["input"], key: 1}})
        for key in ("state", "ascetic_virtues", "cloning_vats"):
            for value in ("unknown", [], 0):
                with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                    validate_case({**row, "input": {**row["input"], key: value}})
        for bad in ({"hab_limit": 8, "dome_limit": 8}, {"extra": 0}):
            with self.assertRaises(ProtocolError):
                validate_case({**row, "input": {**row["input"], **bad}})
        with self.assertRaises(ProtocolError):
            validate_case({**row, "input": {k: v for k, v in row["input"].items() if k != "stock"}})
        with self.assertRaises(ProtocolError):
            validate_case({**row, "algorithm": "different"})

    def test_hab_thresholds_and_project_ownership(self):
        blocked = self.outputs["hab-p7-c0d0-rule0-absent"]
        relieved = self.outputs["hab-p7-c0d0-rule0-own_elsewhere"]
        self.assertEqual(blocked, self.outputs["hab-p7-c0d0-rule0-foreign"])
        self.assertEqual((blocked["population_goal"], blocked["required_facility_id"]), (7, 24))
        self.assertEqual((relieved["population_goal"], relieved["required_facility_id"]), (9, 0))
        self.assertEqual((blocked["growth"]["population"], blocked["growth"]["stock"]), (7, 40))
        self.assertEqual((relieved["growth"]["population"], relieved["growth"]["stock"]), (8, 0))
        dome = self.outputs["hab-p14-c1d0-rule0-absent"]
        self.assertEqual((dome["population_goal"], dome["required_facility_id"]), (14, 25))
        self.assertEqual(dome["growth"]["stock"], 75)
        self.assertEqual(dome["growth"]["checkpoint"], "hab_limit_before_notice")

    def test_boom_dependencies(self):
        ordinary = self.outputs["rating2-c1-ordinary-surplus2-absent"]
        golden = self.outputs["rating2-c1-golden_age-surplus2-absent"]
        own_vats = self.outputs["rating2-c1-ordinary-surplus2-own_elsewhere"]
        self.assertEqual((ordinary["after_nutrient"]["growth_rating"],
                          golden["after_nutrient"]["growth_rating"]), (4, 6))
        self.assertEqual(ordinary, self.outputs["rating2-c1-riot-surplus2-absent"])
        self.assertEqual(ordinary, self.outputs["rating2-c1-ordinary-surplus2-foreign"])
        self.assertEqual(ordinary["growth"]["checkpoint"], "surplus_applied")
        self.assertEqual(golden["growth"]["checkpoint"], "boom_before_recalculation")
        self.assertEqual(own_vats["growth"], golden["growth"])
        self.assertEqual(own_vats["after_nutrient"]["growth_rating"], 4)
        one_surplus = self.outputs["rating2-c1-golden_age-surplus1-absent"]
        self.assertEqual(one_surplus["growth"]["checkpoint"], "surplus_applied")

    def test_stock_timing_and_starvation_dispatch(self):
        below = self.outputs["storage-p4-stock49-surplus2"]["growth"]
        full = self.outputs["storage-p4-stock50-surplus2"]["growth"]
        self.assertEqual((below["population"], below["stock"]), (4, 51))
        self.assertEqual((full["population"], full["stock"]), (5, 0))
        recovery = self.outputs["storage-p4-stock-1-surplus2"]
        self.assertEqual((recovery["after_nutrient"]["stock"], recovery["growth"]["stock"]), (0, 2))
        starve = self.outputs["storage-p4-stock0-surplus-1"]
        self.assertEqual(starve["after_nutrient"]["stock"], -1)
        self.assertEqual(starve["growth"]["checkpoint"], "starvation_notice_dispatch")
        self.assertEqual(self.outputs["stagnation--3-stock100"]["growth"]["stock"], 60)
        self.assertEqual(self.outputs["stagnation--2-stock100"]["growth"]["population"], 5)

    def test_signed_population_boundaries(self):
        for pop, vats, expected in ((126, "absent", 127), (126, "local", 127),
                                   (127, "absent", -128), (127, "local", 127)):
            growth = self.outputs[f"population-byte-{pop}-stock2000-{vats}"]["growth"]
            self.assertEqual(growth["population"], expected)
            self.assertEqual(growth["recalculation_base_id"], 1)

    def test_observed_decisions_and_recalculation_slot(self):
        endpoints = {out["growth"]["checkpoint"] for out in self.outputs.values()}
        recalculation = {"boom_before_recalculation", "normal_growth_before_recalculation"}
        self.assertEqual(endpoints, recalculation | {"hab_limit_before_notice", "stagnation_return",
                                                    "starvation_notice_dispatch", "surplus_applied"})
        for out in self.outputs.values():
            state = out["growth"]
            self.assertEqual(state["recalculation_base_id"],
                             1 if state["checkpoint"] in recalculation else -1)
            self.assertIn(out["required_facility_id"], {0, 24, 25})


if __name__ == "__main__":
    unittest.main()
