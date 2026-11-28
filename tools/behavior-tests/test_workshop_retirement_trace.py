"""Check the frozen original Workshop retirement trace without optional runtimes."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_retirement_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-retirement.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-retirement.json"


class WorkshopRetirementTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        evidence = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(evidence, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def test_complete_control_sequence_and_faction_guards(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(len(self.points), 11)
        world = self.output["world"]
        self.assertEqual(world["turn"], 1)
        self.assertEqual({row["owner"] for row in world["units"]}, set(range(1, 8)))
        self.assertFalse(any(row["prototype_id"] == contract.DESIGN_SLOT for row in world["units"]))

    def test_default_cancel_preserves_the_design_and_reopen_resets_the_highlight(self):
        created = self.points["apply-laser"]["tracked_design"]
        self.assertEqual((created["slot"], created["name"], created["weapon_id"]), (64, "Laser Squad", 1))
        self.assertFalse(created["prototyped"])
        first = self.points["request-retirement"]["render"]
        self.assertEqual(first["caption"], "CHIEF ENGINEER")
        self.assertIn('"LASER SQUAD"', first["body"])
        self.assertEqual(first["choices"], ['NEVER MIND.', 'RETIRE "LASER SQUAD" DESIGN.'])
        self.assertEqual(first["selected"], 0)
        self.assertEqual(first, self.points["request-retirement-again"]["render"])
        self.assertEqual(self.points["highlight-retire"]["render"], {**first, "selected": 1})
        for action in ("request-retirement", "accept-default-cancel", "request-retirement-again", "highlight-retire"):
            with self.subTest(action=action):
                self.assertEqual(self.points[action]["tracked_design"], created)

    def test_confirm_retires_the_design_and_reopening_can_reuse_its_slot(self):
        after = self.points["confirm-retirement"]
        self.assertEqual(after["draft"]["slot"], 64)
        self.assertEqual(after["draft"]["weapon_id"], 0)
        self.assertEqual(after["render"]["cost_minerals"], 8)
        reopened = self.points["reopen"]
        self.assertEqual(reopened["draft"]["slot"], 64)
        self.assertEqual(reopened["draft"]["weapon_id"], 1)
        self.assertEqual(reopened["render"]["cost_minerals"], 16)
        for action in ("confirm-retirement", "done", "reopen", "escape"):
            with self.subTest(action=action):
                self.assertIsNone(self.points[action]["tracked_design"])
                self.assertEqual(self.points[action]["prototype_changes"], {"changed": [], "removed_slots": []})

    def test_wrong_confirmation_highlight_cannot_pass(self):
        invalid = deepcopy(self.output)
        highlight = next(point for point in invalid["trace"] if point["action"] == "highlight-retire")
        highlight["render"]["selected"] = 0
        with self.assertRaises(ProtocolError):
            contract.validate_output(invalid)


if __name__ == "__main__":
    unittest.main()
