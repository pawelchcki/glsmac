"""Recompute the original-edition comparison and exercise incomplete/corrupt pairings."""

from copy import deepcopy
import unittest

from classic_smac_chained import edition_diff as diff
from protocol import ProtocolError


class EditionDiffTests(unittest.TestCase):
    def setUp(self):
        self.cases = {"one": {"id": "one", "algorithm": "test.chain", "input": {"value": 1}}}
        self.smax = {"one": {"checkpoints": [
            {"step": "read", "v": [True, True]}, {"step": "read", "v": [12, 12]},
        ]}}

    def test_equal_step_names_at_different_positions_keep_their_own_fields(self):
        classic = deepcopy(self.smax)
        classic["one"]["checkpoints"][0]["v"] = [1, 1]
        classic["one"]["checkpoints"][1]["v"].append(12)
        result = diff.compare_pair(self.cases, classic, self.cases, self.smax)
        self.assertEqual(result.different_cases, 1)
        first, second = result.checkpoints
        self.assertEqual(first.fields, {'$["v"][*]': 1})
        self.assertEqual(second.fields, {'$["v"].length': 1})
        self.assertEqual(first.witnesses['$["v"][*]'][1]["path"], '$["v"][0]')

    def test_rejects_changed_inputs_or_contract(self):
        for changed in ({"input": {"value": True}}, {"algorithm": "test.other"}, {"id": "two"}):
            with self.subTest(changed=changed), self.assertRaises(ProtocolError):
                altered = {"one": {**self.cases["one"], **changed}}
                diff.compare_pair(altered, self.smax, self.cases, self.smax)

    def test_missing_and_reordered_checkpoints_fail(self):
        self.smax["one"]["checkpoints"][1]["step"] = "write"
        for variant in ([], self.smax["one"]["checkpoints"][:1], self.smax["one"]["checkpoints"][::-1]):
            with self.subTest(variant=variant), self.assertRaises(ProtocolError):
                diff.compare_pair(self.cases, {"one": {"checkpoints": variant}}, self.cases, self.smax)

    def test_report_equals_exhaustive_comparison(self):
        actual = diff.render()
        self.assertEqual(actual, diff.REPORT.read_text(encoding="utf-8"))
        self.assertIn("| **Total** | **2,208** | **1,632** | **39,024** | **37,224** | **1,800** |", actual)
