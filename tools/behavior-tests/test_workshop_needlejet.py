"""Verify the original Needlejet Workshop lifecycle and painted selection."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_needlejet_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-needlejet.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-needlejet.json"


class WorkshopNeedlejetTests(unittest.TestCase):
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

    def test_two_fresh_repeats_and_declared_original_technology(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 20)
        self.assertEqual(sum(len(p["locations"]["elements"]) for p in self.points.values()), 234)
        human, = [row for row in self.output["world"]["players"] if row["is_human"]]
        self.assertEqual(human["owned_tech_ids"], [6, 37, 39])
        self.assertEqual(self.points["open-workshop"]["draft"]["ability_flags"], contract.AIR_SUPERIORITY)

    def test_needlejet_option_frame_and_air_eight_glyphs(self):
        geometry = self.elements("open-chassis")
        self.assertEqual(geometry["picker-frame"]["bounds"], [239, 168, 784, 546])
        self.assertEqual(sum(row["role"] == "option" for row in geometry.values()), 9)
        self.assertEqual(geometry["cell-1-0"]["bounds"], [243, 266, 348, 357])
        self.assertEqual(geometry["cell-1-0-label"]["label"], "NEEDLEJET")
        self.assertEqual(geometry["cell-1-0-label"]["bounds"], [267, 270, 326, 277])
        self.assertEqual(geometry["cell-1-0-domain"]["label"], "AIR")
        self.assertEqual(geometry["cell-1-0-movement"]["label"], "8")
        self.assertEqual(geometry["cell-1-0-movement"]["bounds"], [338, 344, 345, 353])

    def test_hover_cancel_reject_and_native_selection(self):
        hovering = self.elements("hover-needlejet")
        self.assertTrue(hovering["cell-0-0"]["selected"])
        self.assertTrue(hovering["cell-1-0"]["highlighted"])
        self.assertFalse(hovering["cell-1-0"]["selected"])
        self.assertEqual(self.points["cancel-hover"]["draft"]["chassis_id"], 0)
        self.assertEqual(self.points["cancel-hover"]["render"]["cost_minerals"], 8)
        self.assertEqual(self.points["choose-needlejet"]["render"]["cost_minerals"], 24)
        self.assertIsNone(self.elements("reopen-on-needlejet")["cell-1-1"]["label"])
        self.assertEqual(self.points["click-unlabelled"]["modal_state"], 1)
        self.assertEqual(self.points["click-unlabelled"]["draft"]["chassis_id"], 5)
        self.assertEqual(self.elements("click-unlabelled"), self.elements("choose-needlejet"))

    def test_ability_chooser_keeps_draft_until_enter(self):
        opened = self.elements("open-ability")
        self.assertEqual(opened["dialog"]["bounds"], [199, 315, 825, 454])
        self.assertTrue(opened["option-0"]["selected"])
        self.assertEqual(opened["option-1"]["label"], contract.ABILITIES[1])
        self.assertEqual(opened["option-2"]["label"], contract.ABILITIES[2])
        self.assertEqual(opened["option-2"]["bounds"], [211, 393, 811, 409])
        self.assertTrue(self.elements("highlight-high-morale")["option-2"]["selected"])
        self.assertEqual(self.points["highlight-high-morale"]["draft"]["ability_flags"], contract.AIR_SUPERIORITY)
        changed = self.points["choose-high-morale"]
        self.assertEqual(changed["draft"]["ability_flags"], contract.HIGH_MORALE)
        self.assertIsNone(changed["design"])
        self.assertEqual(self.elements("choose-high-morale")["design-stats"]["label"], "1-1-10 TRAINED")

    def test_apply_and_reselect_trained_gun_needlejet(self):
        initial = {row["slot"]: row for row in self.output["initial_prototypes"]}
        self.assertEqual(initial[64]["name"], "Gun Needlejet")
        self.assertNotIn(65, initial)
        design = self.points["apply-design"]["design"]
        self.assertEqual(design, contract.DESIGN)
        self.assertEqual(self.points["reopen-workshop"]["draft"]["slot"], 66)
        self.assertEqual(self.points["close"]["design"], design)
        self.assertEqual(self.elements("apply-design"), self.elements("reselect-design"))
        self.assertEqual(self.elements("reselect-design")["preview-name"]["bounds"], [404, 209, 617, 221])

    def test_reject_wrong_aircraft_id_and_early_apply(self):
        for change in ("wrong-aircraft", "early-apply"):
            with self.subTest(change=change):
                output = deepcopy(self.output)
                points = {point["action"]: point for point in output["trace"]}
                if change == "wrong-aircraft":
                    points["apply-design"]["design"]["chassis_id"] = 6
                else:
                    points["choose-high-morale"]["design"] = contract.DESIGN
                with self.assertRaises(ProtocolError):
                    contract.validate_output(output)


if __name__ == "__main__":
    unittest.main()
