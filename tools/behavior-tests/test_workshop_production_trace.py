"""Check the frozen original Workshop production trace without optional runtimes."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_production_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-first-production.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-first-production.json"


class WorkshopProductionTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        evidence = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(evidence, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def test_complete_control_sequence_and_all_faction_projection(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(len(self.points), 15)
        for point in self.output["trace"]:
            with self.subTest(action=point["action"]):
                self.assertEqual({row["owner"] for row in point["world"]["units"]}, set(range(1, 8)))

    def test_workshop_apply_and_production_highlight_are_distinct_from_committing_the_project(self):
        initial = self.points["initial"]
        self.assertIsNone(initial["design"])
        self.assertEqual(initial["human_base"]["raw_minerals"], 13)
        applied = self.points["apply-laser"]
        self.assertEqual((applied["design"]["slot"], applied["design"]["name"]), (64, "Laser Squad"))
        self.assertFalse(applied["design"]["prototyped"])
        self.assertEqual(self.points["open-base"]["render"]["production"], "COLONY POD")
        opened = self.points["open-production-picker"]
        self.assertEqual(opened["render"]["selected_top_row_column"], 2)
        highlighted = self.points["highlight-laser"]
        self.assertEqual(highlighted["render"]["selected_top_row_column"], 0)
        self.assertEqual(highlighted["render"]["laser_label"], "LASER SQUAD")
        self.assertEqual(highlighted["human_base"]["project_id"], 0)
        confirmed = self.points["confirm-production"]
        self.assertEqual(confirmed["human_base"]["project_id"], 64)
        self.assertEqual(confirmed["human_base"]["raw_minerals"], 13)
        self.assertEqual(confirmed["render"]["production"], "LASER SQUAD")
        self.assertEqual(confirmed["render"]["turn_estimate_label"], "TURNS: 3")

    def test_first_completion_marks_prototyped_and_creates_a_home_based_unit(self):
        before = [self.points[f"advance-turn-{year}"] for year in (2102, 2103)]
        self.assertEqual([point["human_base"]["raw_minerals"] for point in before], [14, 15])
        for point in before:
            with self.subTest(turn=point["world"]["turn"]):
                self.assertFalse(point["design"]["prototyped"])
                self.assertFalse(any(row["prototype_id"] == 64 for row in point["world"]["units"]))
        completed = self.points["advance-turn-2104"]
        self.assertEqual(completed["human_base"]["raw_minerals"], 0)
        self.assertEqual(completed["human_base"]["project_id"], 64)
        self.assertEqual(completed["design"], {**before[-1]["design"], "prototyped": True})
        birth, = [row for row in completed["world"]["units"] if row["prototype_id"] == 64]
        self.assertEqual((birth["runtime_id"], birth["owner"], birth["prototype_name"]), (7, 1, "Laser Squad"))
        base = completed["human_base"]
        self.assertEqual((birth["home_base_id"], birth["x"], birth["y"]), (base["runtime_id"], base["x"], base["y"]))
        self.assertEqual((birth["damage"], birth["order_code"], birth["movement_spent"]), (0, 0, 0))

    def test_milestone_gallery_then_map_notification(self):
        milestone = self.points["advance-turn-2104"]["render"]
        self.assertEqual((milestone["screen"], milestone["button"]), ("prototype-milestone", "BACK"))
        self.assertIn("FIRST VEHICLE PROTOTYPE", milestone["caption"])
        self.assertEqual(self.points["leave-milestone"]["render"], {"screen": "milestone-gallery", "button": "CLOSE"})
        closed = self.points["close-gallery"]
        self.assertEqual(closed["render"]["selected_unit"], "LASER SQUAD")
        self.assertEqual(closed["render"]["message"], "GAIA'S LANDING BUILDS LASER SQUAD.")
        self.assertEqual(closed["map_selection"], {"mode": 1, "unit_runtime_id": 7})

    def test_missing_existing_actor_cannot_pass(self):
        invalid = deepcopy(self.output)
        invalid["trace"][-1]["world"]["units"].pop(0)
        with self.assertRaises(ProtocolError):
            contract.validate_output(invalid)


if __name__ == "__main__":
    unittest.main()
