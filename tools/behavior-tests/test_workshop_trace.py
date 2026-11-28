"""Check the frozen original Workshop evidence without Wine or game assets."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_trace_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop.json"


class WorkshopTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        evidence = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(evidence, suite)[cls.case["id"]]

    def test_recorded_workshop_actions_and_world_guard(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output, self.case["input"])
        self.assertEqual(len(self.output["trace"]), 9)
        for field in ("units", "bases"):
            self.assertEqual({entry["owner"] for entry in self.output["world"][field]}, set(range(1, 8)))

    def test_weapon_edit_and_apply_resolve_to_existing_stock_scout(self):
        points = {point["action"]: point for point in self.output["trace"]}
        draft = lambda action: points[action]["draft"]
        render = lambda action: points[action]["render"]
        self.assertEqual((draft("open")["slot"], render("open")["cost_minerals"]), (64, 8))
        self.assertEqual((draft("select-stock-formers")["slot"], draft("select-stock-formers")["weapon_id"]), (1, 18))
        self.assertEqual(render("select-stock-formers")["cost_minerals"], 16)
        self.assertEqual(draft("open-weapon-picker"), draft("select-stock-formers"))
        self.assertEqual(render("open-weapon-picker")["labelled_picker_cells"],
                         [{"row": 0, "column": 0}, {"row": 3, "column": 2}, {"row": 3, "column": 3}])
        self.assertEqual((draft("choose-hand-weapons")["slot"], draft("choose-hand-weapons")["weapon_id"]), (1, 0))
        self.assertEqual(render("choose-hand-weapons")["preview_name"], "SCOUT INFANTRY")
        self.assertEqual((draft("apply")["slot"], render("apply")["preview_name"]), (2, "SCOUT PATROL"))
        self.assertEqual(draft("open"), draft("reopen"))
        self.assertTrue(all(point["prototype_changes"] == {"changed": [], "removed_slots": []}
                            for point in points.values()))

    def test_partial_or_reordered_checkpoints_cannot_pass(self):
        missing = deepcopy(self.output)
        missing["trace"].pop()
        with self.assertRaises(ProtocolError):
            contract.validate_output(missing, self.case["input"])
        swapped = deepcopy(self.output)
        swapped["trace"][1], swapped["trace"][2] = swapped["trace"][2], swapped["trace"][1]
        with self.assertRaises(ProtocolError):
            contract.validate_output(swapped, self.case["input"])


if __name__ == "__main__":
    unittest.main()
