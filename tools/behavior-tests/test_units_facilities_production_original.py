"""Asset-free checks on vehicle cost rows and its separately written flag."""

import unittest

from protocol import ProtocolError
from units_facilities.evidence import EvidenceMixin
from units_facilities.production_original import validate_case


class ProductionQuoteTests(EvidenceMixin, unittest.TestCase):
    topic = "production"
    case_count = 1104
    observation_sha256 = "9c0f676d1327fd644be34e21ae3bf2911049b3775789588ec17e81ffc89aaafa"

    def test_surcharge_exemptions(self):
        for row in self.suite["cases"]:
            values = row["input"]
            out = self.outputs[row["id"]]
            self.assertIs(type(out["has_prototype_surcharge"]), bool)
            self.assertIs(type(out["production_rows"]), int)
            if values["unit_id"] < 64 or (values["skunkworks"] or values["prototyped"]
                                         or values["free_prototypes"] or values["difficulty"] <= 1):
                self.assertFalse(out["has_prototype_surcharge"], row["id"])
        for name, rows, flag in (
            ("custom-0-r1-d2-p0-f0-w0", 14, True), ("custom-0-r1-d2-p0-f0-w1", 9, False),
            ("custom-0-r1-d1-p0-f0-w0", 9, False), ("rule-2-cost31-pct101", 30, True),
            ("slot-7-rows0-plan0", 3, True), ("slot-7-rows0-plan8", 4, True),
        ):
            self.assertEqual(self.outputs[name], {"production_rows": rows, "has_prototype_surcharge": flag})

    def test_predefined_brood_pit_and_colony_plan(self):
        for name, rows in (("fixed-8-rows3-pit1", 2), ("fixed-8-rows3-pit0", 3),
                           ("fixed-15-rows15-pit1", 11), ("fixed-2-rows15-pit1", 15),
                           ("fixed-0-rows0-pit1", 1), ("fixed-5-rows0-pit1", 0)):
            self.assertEqual(self.outputs[name], {"production_rows": rows, "has_prototype_surcharge": False})

    def test_rejects_malformed_designs(self):
        predefined = self.suite["cases"][0]
        custom = self.suite["cases"][-1]
        for case, key, invalid in ((predefined, "prototyped", False), (predefined, "brood_pit", 1),
                                   (custom, "triad", -1), (custom, "reactor", 5),
                                   (custom, "surcharge_percent", True), (custom, "unit_id", 512),
                                   (custom, "component_cost", 0), (custom, "base_id", -1),
                                   (custom, "free_prototypes", "yes"), (custom, "stored_rows", 256)):
            with self.subTest(field=key), self.assertRaises(ProtocolError):
                validate_case(dict(case, input=case["input"] | {key: invalid}))
        with self.assertRaises(ProtocolError):
            validate_case(dict(custom, input=predefined["input"] | {"unit_id": 64}))
        with self.assertRaises(ProtocolError):
            validate_case(dict(custom, algorithm="unit.unknown"))
