"""Validate original Obsolete, retained construction, and return to service."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_obsolete_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-obsolete.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-obsolete.json"


class WorkshopObsoleteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_original_pair_starts_with_the_recorded_built_unit(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        self.assertEqual(len(self.points), 24)
        self.assertEqual(sum(len(p["locations"]["elements"]) for p in self.points.values()), 223)
        production = read_json(UI / "observations/smacx-gog-2.0-design-workshop-first-production.json")
        prior = production["observations"][0]["output"]["trace"][-1]
        self.assertEqual(prior["action"], "close-gallery")
        self.assertEqual(self.points["built"]["world"], prior["world"])
        self.assertEqual(self.points["built"]["design"], prior["design"])

    def test_obsolete_control_marks_the_built_design(self):
        before = self.points["select-built"]
        marked = self.points["mark-obsolete"]
        self.assertFalse(before["design"]["obsolete_for_player"])
        self.assertEqual(marked["design"], dict(before["design"], obsolete_for_player=True))
        self.assertEqual(before["world"], marked["world"])
        self.assertEqual(self.elements("select-built")["obsolete"]["bounds"], [459, 515, 564, 535])
        self.assertEqual(self.elements("select-built")["design-card-label"]["label"], "1. LASER")
        self.assertEqual(self.elements("mark-obsolete")["design-card-label"]["label"], "OBSOLETE (1)")
        self.assertEqual(self.elements("mark-obsolete")["design-card"]["bounds"], [171, 706, 241, 756])

    def test_picker_omits_marked_design_and_cancel_keeps_its_current_project(self):
        before = self.points["before-picker"]
        marked = self.points["obsolete-picker"]
        canceled = self.points["close-obsolete-picker"]
        self.assertEqual([r["native_id"] for r in before["picker"]["options"]], [64, 2, 0, 69])
        self.assertEqual([r["native_id"] for r in marked["picker"]["options"]], [2, 0, 69])
        self.assertEqual((before["picker"]["selected_index"], marked["picker"]["selected_index"]), (0, -1))
        self.assertEqual(self.elements("before-picker")["focus-outline"]["bounds"], [177, 70, 307, 173])
        layout = self.elements("obsolete-picker")
        self.assertNotIn("focus-outline", layout)
        self.assertEqual(layout["cancel"]["bounds"], [615, 505, 715, 525])
        self.assertFalse(layout["option-3"]["occupied"])
        self.assertTrue(canceled["design"]["obsolete_for_player"])
        self.assertIsNone(canceled["picker"])
        self.assertEqual(canceled["queue"], {"size": 0, "current": 64, "waiting": []})
        self.assertEqual(self.elements("close-obsolete-picker")["active-project"]["label"], "LASER SQUAD")

    def test_reopen_workshop_clears_flag_and_card_returns(self):
        marked = self.points["close-obsolete-base"]
        reopened = self.points["reopen-stock"]
        self.assertTrue(marked["design"]["obsolete_for_player"])
        self.assertFalse(reopened["design"]["obsolete_for_player"])
        self.assertEqual(reopened["world"], marked["world"])
        self.assertEqual(self.elements("reopen-stock")["design-card-label"]["label"], "1. LASER")

    def test_explicit_toggle_restores_production_after_apply_keeps_flag(self):
        selected = self.elements("select-obsolete-current")
        self.assertTrue(selected["design-card"]["selected"])
        self.assertEqual(selected["obsolete-preview-label"]["label"], "OBSOLETE")
        self.assertEqual(selected["in-use"]["label"], "1 ACTIVE")
        self.assertEqual(selected["in-production"]["label"], "1 IN PRODUCTION")
        self.assertEqual(selected["in-production"]["bounds"], [141, 627, 220, 638])
        self.assertTrue(self.points["apply-obsolete"]["design"]["obsolete_for_player"])
        self.assertFalse(self.points["toggle-current"]["design"]["obsolete_for_player"])
        self.assertEqual(self.points["restored-picker"]["picker"], self.points["before-picker"]["picker"])
        self.assertEqual(self.elements("restored-picker")["focus-outline"], self.elements("before-picker")["focus-outline"])
        self.assertIsNone(self.points["cancel-restored-picker"]["picker"])

    def test_reject_reintroduced_picker_offer_or_lost_built_unit_while_marked(self):
        for change in ("offer", "unit"):
            with self.subTest(change=change):
                rewritten = deepcopy(self.output)
                point = next(p for p in rewritten["trace"] if p["action"] == "obsolete-picker")
                if change == "offer":
                    point["picker"]["options"].insert(0, self.points["before-picker"]["picker"]["options"][0])
                else:
                    point["world"]["units"] = [u for u in point["world"]["units"] if u["runtime_id"] != 7]
                with self.assertRaises(ProtocolError):
                    contract.validate_output(rewritten)


if __name__ == "__main__":
    unittest.main()
