"""Check the frozen original Workshop creation trace without optional runtimes."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_creation_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-creation.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-creation.json"


class WorkshopCreationTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.evidence = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.evidence, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def test_source_override_matches_native_starting_technology(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(len(self.points), 8)
        source = self.evidence["reference"]["gaian_source"]
        self.assertNotEqual(source["original_sha256"], source["overridden_sha256"])
        self.assertEqual(self.output["world"]["players"][0]["owned_tech_ids"], [3])
        self.assertTrue(self.output["world"]["players"][0]["is_human"])

    def test_laser_draft_and_prototype_persist_through_close_and_reopen(self):
        opened = self.points["open"]
        self.assertEqual((opened["draft"]["slot"], opened["draft"]["weapon_id"]), (64, 1))
        self.assertEqual(opened["render"]["cost_minerals"], 16)
        self.assertEqual(self.points["open-weapon-picker"]["render"]["labelled_picker_cells"], [
            {"row": 0, "column": 0}, {"row": 0, "column": 1}, {"row": 3, "column": 2},
        ])
        for action in ("initial", "open", "open-weapon-picker", "select-laser"):
            self.assertEqual(self.points[action]["prototype_changes"], {"changed": [], "removed_slots": []})
        changes = self.points["apply"]["prototype_changes"]
        new, = changes["changed"]
        self.assertEqual(changes["removed_slots"], [])
        self.assertEqual((new["slot"], new["name"], new["weapon_id"]), (64, "Laser Squad", 1))
        self.assertFalse(new["prototyped"])
        self.assertNotIn(64, {row["slot"] for row in self.output["initial_prototypes"]})
        self.assertEqual(self.points["reopen"]["draft"]["slot"], 65)
        for action in ("done", "reopen", "escape"):
            self.assertEqual(self.points[action]["prototype_changes"], changes)

    def test_missing_picker_checkpoint_cannot_pass(self):
        partial = deepcopy(self.output)
        del partial["trace"][2]
        with self.assertRaises(ProtocolError):
            contract.validate_output(partial)


if __name__ == "__main__":
    unittest.main()
