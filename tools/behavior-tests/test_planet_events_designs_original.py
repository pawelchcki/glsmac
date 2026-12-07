"""Asset-free checks for production-design availability inside the stack suite."""

from collections import Counter
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from generate_planet_events_designs import cases
from planet_events import designs
from protocol import ProtocolError, canonical


ROOT = Path(__file__).resolve().parent


class DesignAvailabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(ROOT / "cases/planet-events-stacks.json")
        record = read_json(ROOT / "observations/smacx-gog-2.0-planet-events-stacks.json")
        cls.rows = [c for c in suite["cases"] if c["input"]["operation"] == "design"]
        cls.out = validate_observations(record, suite)

    def test_exact_generation_and_domains(self):
        self.assertEqual(self.rows, cases())
        self.assertEqual(len({canonical(designs.validate(c["input"])) for c in self.rows}), 793)
        counts = Counter()
        for case in self.rows:
            output = self.out[case["id"]]
            self.assertEqual(set(output), {"available", "coast_index"})
            self.assertIs(type(output["available"]), bool)
            if case["input"]["use_base"]:
                self.assertIn(output["coast_index"], range(9))
            else:
                self.assertIsNone(output["coast_index"])
            counts[output["available"]] += 1
        self.assertEqual(counts, {True: 250, False: 543})

    def test_owner_block_and_technology_witnesses(self):
        for key, available in (
                ("slot63-f7-a1-o0", True), ("slot63-f7-a0-o0", False),
                ("slot63-f7-a1-o1", False), ("slot64-f7-a1-o0", False),
                ("slot64-f1-a1-o0", True), ("slot511-f7-a1-o0", True),
                ("tech87-f7-r-1--2-o0", False), ("tech87-f7-r-1--2-o1", True),
                ("tech87-f7-r-2--1-o1", False), ("tech87-f7-r10--2-o1", False),
                ("tech87-f7-r10-4-o1", True), ("tech88-f7-r10-4-o1", False)):
            self.assertEqual(self.out["design-" + key]["available"], available, key)

    def test_expansion_components_and_colony_switch(self):
        for kind, rejected in (("ability", range(24, 29)), ("weapon", (12, 13, 14, 24, 25)),
                               ("armor", range(10, 14)), ("native", range(14, 21))):
            prefix = "design-exp0-" + kind
            actual = {int(key[len(prefix):]) for key, output in self.out.items()
                      if key.startswith(prefix) and not output["available"]}
            self.assertEqual(actual, set(rejected))
            for i in rejected:
                self.assertTrue(self.out[f"design-exp1-{kind}{i}"]["available"])
        for slot in (2, 64):
            for ban in (0, 1):
                self.assertEqual(self.out[f"design-colony-plan8-ban{ban}-slot{slot}"]["available"],
                                 not ban)

    def test_flat_vs_wrapped_shoreline(self):
        self.assertEqual(self.out["design-sea-0-0-mask8-flat0"], {"available": True, "coast_index": 6})
        self.assertEqual(self.out["design-sea-0-0-mask8-flat1"], {"available": False, "coast_index": 0})
        self.assertEqual(self.out["design-inland-triad1-base0"], {"available": True, "coast_index": None})
        self.assertEqual(self.out["design-inland-triad2-base1"], {"available": True, "coast_index": 0})
        self.assertEqual({self.out[c["id"]]["coast_index"] for c in self.rows if c["input"]["use_base"]},
                         set(range(9)))

    def test_invalid_fixtures(self):
        sample = cases()[0]["input"]
        for delta in ({"slot": 512}, {"faction": -1}, {"obsolete": 256}, {"tech": 89},
                      {"armor": 14}, {"weapon": 26}, {"ability_bits": 2**32},
                      {"active": 1}, {"flat": None}, {"base_x": 5}, {"operation": "other"}):
            with self.subTest(delta=delta), self.assertRaises(ProtocolError):
                designs.validate(sample | delta)


if __name__ == "__main__":
    unittest.main()
