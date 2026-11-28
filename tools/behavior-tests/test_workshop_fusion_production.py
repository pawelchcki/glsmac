"""Verify recorded original Fusion design production, birth, and map notice."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_fusion_production_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-fusion-production.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-fusion-production.json"


class WorkshopFusionProductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(record, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}
        cls.repeat = record["repeat"]

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_repeated_original_capture_scope(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 16)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.points.values()), 98)

    def test_fusion_only_becomes_the_buildable_design_after_apply(self):
        fission = self.points["choose-fission"]
        fusion = self.points["choose-fusion"]
        self.assertEqual(fission["draft"]["reactor_id"], 1)
        self.assertEqual(fission["render"]["cost_minerals"], 8)
        self.assertEqual(fusion["draft"]["reactor_id"], 2)
        self.assertEqual(fusion["render"]["cost_minerals"], 24)
        self.assertIsNone(fusion["design"])
        row = self.points["apply-design"]["design"]
        self.assertEqual(row, contract.DESIGN)
        self.assertTrue(row["prototyped"])

    def test_visible_picker_highlight_precedes_the_native_project_change(self):
        opened = self.elements("open-production-picker")
        highlighted = self.elements("highlight-design")
        self.assertFalse(opened["design-cell"]["selected"])
        self.assertEqual(opened["selected-outline"]["bounds"], [582, 70, 712, 173])
        self.assertTrue(highlighted["design-cell"]["selected"])
        self.assertEqual(highlighted["selected-outline"]["bounds"], [177, 70, 307, 173])
        self.assertEqual(highlighted["design-stats"]["label"], "1-1-1*2")
        self.assertEqual(highlighted["design-turns"]["label"], "15 TURNS")
        self.assertEqual(self.points["highlight-design"]["human_base"]["project_id"], 1)
        confirmed = self.points["confirm-production"]
        self.assertEqual((confirmed["human_base"]["project_id"], confirmed["human_base"]["raw_minerals"]), (64, 9))
        self.assertEqual(confirmed["render"]["turn_estimate"], "TURNS: 15")

    def test_mineral_input_only_changes_confirmed_project_stock(self):
        before = self.points["hold-scout"]
        staged = self.points["stage-minerals"]
        self.assertEqual(before["map_selection"], {"mode": 0, "unit_runtime_id": -1})
        expected = deepcopy(before["world"])
        expected["bases"][0]["raw_minerals"] = 23
        self.assertEqual(staged["world"], expected)
        self.assertEqual(staged["human_base"]["project_id"], 64)
        self.assertIsNone(staged["produced_reactor_id"])

    def test_finished_scout_joins_the_fusion_design_and_appears_at_home(self):
        finished = self.points["complete-production"]
        scout, = [unit for unit in finished["world"]["units"] if unit["prototype_id"] == 64]
        self.assertEqual(scout, contract.BIRTH)
        self.assertEqual(finished["produced_reactor_id"], 2)
        home = finished["human_base"]
        self.assertEqual((scout["home_base_id"], scout["x"], scout["y"]), (home["runtime_id"], home["x"], home["y"]))
        self.assertEqual((home["project_id"], home["raw_minerals"]), (64, 0))
        self.assertEqual(finished["map_selection"], {"mode": 1, "unit_runtime_id": scout["runtime_id"]})
        self.assertEqual(finished["modal_state"], 0)
        self.assertEqual(finished["design"], self.points["apply-design"]["design"])
        hud = self.elements("complete-production")
        self.assertEqual(hud["unit-stats"]["label"], "(1-1-1*2)")
        self.assertEqual(hud["unit-stats"]["bounds"], [48, 656, 95, 667])
        self.assertEqual(hud["production-notice"]["label"], contract.BUILD_NOTICE)
        self.assertEqual(hud["production-notice"]["bounds"], [294, 589, 491, 599])

    def test_rejects_a_birth_at_the_wrong_home_or_input_with_extra_changes(self):
        for change in ("wrong-home", "extra-input"):
            with self.subTest(change=change):
                output = deepcopy(self.output)
                points = {point["action"]: point for point in output["trace"]}
                if change == "wrong-home":
                    points["complete-production"]["world"]["units"][-1]["home_base_id"] = 1
                else:
                    points["stage-minerals"]["world"]["units"][0]["damage"] = 1
                with self.assertRaises(ProtocolError):
                    contract.validate_output(output)


if __name__ == "__main__":
    unittest.main()
