from copy import deepcopy
import unittest

from generate_world_movement import suite
from protocol import ProtocolError
from world_rules import world_movement_original as adapter
from world_rules.reference_checks import check_cli_rejection, check_record, load_suite


class MovementTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite, cls.record, cls.outputs = load_suite("movement")

    def test_pinned_inputs_and_outputs(self):
        check_record(self, self.suite, self.record, suite, adapter,
                     "17cdd20dde91f4aee3f8cc24db1fbe3e17a04b860155684362d3717e207babc1")

    def test_dimensions_and_original_witnesses(self):
        rows = [case["input"] for case in self.suite["cases"]]
        self.assertEqual(len(rows), 1599)
        for key, domain in (("chassis", range(9)), ("faction", range(8)), ("step", adapter.STEPS),
                            ("xeno_owner", (-1, 1, 2)), ("antigrav", (False, True))):
            self.assertEqual({row[key] for row in rows}, set(domain))
        for output in self.outputs.values():
            self.assertEqual(set(output), {"movement_subunits"})
            self.assertIs(type(output["movement_subunits"]), int)
            self.assertGreaterEqual(output["movement_subunits"], 0)
        for case_id, cost in (("network-0161", 0), ("network-0081", 1), ("network-0405", 1),
                              ("network-0403", 3), ("fungus-0978", 9), ("fungus-1032", 1),
                              ("fungus-0985", 12)):
            self.assertEqual(self.outputs[case_id], {"movement_subunits": cost})

    def test_invalid_fixtures(self):
        for key, value in (("step", []), ("step", "remote"), ("chassis", 9), ("faction", True),
                           ("road_rate", 0), ("antigrav", 1), ("unit_slot", -1), ("extra", None),
                           ("source.items", ["road", "road"]), ("destination.items", ["pod"]),
                           ("destination.altitude", 8), ("source.rockiness", 1.0)):
            case = deepcopy(self.suite["cases"][0])
            obj = case["input"]
            parts = key.split(".")
            for part in parts[:-1]:
                obj = obj[part]
            obj[parts[-1]] = value
            with self.subTest(field=key), self.assertRaises(ProtocolError):
                adapter.validate_case(case)

    def test_invalid_executable_and_unknown_algorithm(self):
        check_cli_rejection(self, adapter.__name__, self.suite["cases"][0])
