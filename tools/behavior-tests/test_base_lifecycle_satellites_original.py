"""Asset-free checks on the per-base orbital intake evidence."""

from itertools import product
import unittest

from base_lifecycle import satellites_original as adapter
from generate_base_lifecycle_satellites import suite
from protocol import ProtocolError
from test_base_lifecycle_catalog_original import check_matrix, load_evidence


class OrbitalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite, cls.record, cls.outputs = load_evidence("satellites")

    def test_determinism_integrity_and_fixture_bounds(self):
        check_matrix(self, "satellites", adapter, suite,
                     "b5f5ec9e75bb0c0996889863408dc05965219410db7f1051d8a3852ecab0cb80",
                     "ee2614281bfb9e185aefc384a105a423fd976822987f3234310e61028022bb68")
        self.assertEqual(len(self.outputs), 1676)
        for case in self.suite["cases"]:
            out = self.outputs[case["id"]]
            self.assertEqual(set(out), {"nutrient", "mineral", "energy", "fourth_intake_row"})
            self.assertEqual(out["fourth_intake_row"], 0)
            for value in out.values():
                self.assertIs(type(value), int)
                self.assertLessEqual(0, value)
                self.assertLessEqual(value, case["input"]["population"])

    def test_ownership_matrix_and_foreign_inventory(self):
        for owner, complex_, elevator, academy in product(range(1, 8), (0, 1), adapter.HOSTS, adapter.HOSTS):
            prefix = f"host-{owner}-{complex_}-{elevator}-{academy}"
            out = self.outputs[prefix + "-1"]
            self.assertEqual(out, self.outputs[f"host-1-{complex_}-{elevator}-{academy}-1"])
            self.assertEqual(set(self.outputs[prefix + "-3"].values()), {0})
        for label, expected in (("0-foreign-foreign", (3, 4, 5)), ("1-foreign-foreign", (5, 7, 7)),
                                ("0-elsewhere-foreign", (5, 7, 7)), ("0-unbuilt-elsewhere", (5, 7, 7))):
            out = self.outputs["host-5-" + label + "-1"]
            self.assertEqual(tuple(out[r] for r in adapter.RESOURCES[:3]), expected)

    def test_independent_resources_odd_rounding_and_caps(self):
        for resource in adapter.RESOURCES[:3]:
            for count, plain, enhanced in ((1, 1, 1), (2, 1, 2), (7, 4, 7), (8, 4, 7),
                                           (12, 6, 7), (13, 7, 7), (14, 7, 7), (1024, 7, 7)):
                for complex_, expected in enumerate((plain, enhanced)):
                    out = self.outputs[f"cap-7-{complex_}-{count}-{resource}"]
                    self.assertEqual(out[resource], expected)
                    self.assertTrue(all(v == 0 for k, v in out.items() if k != resource))

    def test_invalid_fixtures(self):
        case = self.suite["cases"][0]
        data = case["input"]
        for changes in ({"owner": True}, {"owner": 8}, {"base_slot": -1}, {"population": 128},
                        {"aerospace_complex": 1}, {"cloudbase_academy": "none"}, {"extra": 0},
                        {"satellites": {"nutrient": 1}}, {"satellites": data["satellites"] | {"energy": -1}}):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                adapter.validate_case(case | {"input": data | changes})
        self.assertRaises(ProtocolError, adapter.validate_case, case | {"algorithm": "other.v1"})
