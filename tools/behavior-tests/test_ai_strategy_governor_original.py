"""Published specialist choices and governor allocations, without game assets."""

import unittest
from ai_strategy import governor_original as gov
from ai_strategy.checks import WorldSuiteChecks
from generate_ai_strategy_governor import generate


class GovernorTests(WorldSuiteChecks, unittest.TestCase):
    topic = "governor"
    adapter = gov
    generate = staticmethod(generate)
    sources = ("world.py", "governor_original.py")
    output_hash = "cd35e4374e5d632bf9cb73d4c112ec8d137d06b9b72ec665b72f8ea782e807ba"

    def test_specialist_boundary_ties_and_availability(self):
        for suffix, slot in (("4-1-3", 1), ("5-1-3", 2), ("5-0-3", 1),
                             ("5-1-1", 1), ("5-1-2", 2), ("5-1-0", 0)):
            self.assertEqual(self.output["specialist-1-2-" + suffix], {"slot": slot})
        self.assertEqual({o["slot"] for o in self.output.values() if "slot" in o}, set(range(7)))

    def test_headcount_and_worked_coordinates(self):
        for case in self.suite["cases"]:
            if case["algorithm"] != gov.WORKERS:
                continue
            row = self.output[case["id"]]
            squares = list(map(tuple, row["worked_tiles"]))
            self.assertEqual(row["worked_mask"].bit_count(), len(squares), case["id"])
            self.assertEqual(len(set(squares)), len(squares))
            self.assertIn((12, 8), squares)
            self.assertEqual(len(squares) + row["specialist_count"], case["input"]["population"] + 1)
            self.assertEqual(len(row["specialist_slots"]), row["specialist_count"])
            self.assertEqual(len(row["intake"]), 3)

    def test_governor_and_doctor_witnesses(self):
        discover = self.output["workers-control-discover-1-2-0-0"]
        conquer = self.output["workers-control-conquer-1-2-0-0"]
        self.assertNotEqual(discover["worked_tiles"], conquer["worked_tiles"])
        self.assertNotEqual(discover["intake"], conquer["intake"])
        self.assertEqual(self.output["workers-explore-0-3-5"]["specialist_slots"], [0, 0])

    def test_invalid_fixtures(self):
        self.invalid(gov.SPECIALIST, specialists=[[0, 1, 2, 3]])
        self.invalid(gov.SPECIALIST, known_mask=True)
        self.invalid(gov.SPECIALIST, minimum_size=0)
        self.invalid(gov.WORKERS, mode=["build"])
        self.invalid(gov.WORKERS, doctors=2, population=1)
        self.invalid(gov.WORKERS, satellites=[1, 2, -1])
        self.invalid(gov.WORKERS, project=1)
        self.invalid(gov.WORKERS, tiles=["arid", "moist", "mine", {}])


if __name__ == "__main__":
    unittest.main()
