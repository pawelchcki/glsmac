"""Validate original dual-ability Needlejet authoring and Save/Load evidence."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_needlejet_dual_ability_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-needlejet-dual-ability.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-needlejet-dual-ability.json"


class WorkshopNeedlejetDualAbilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_two_matching_original_runs_and_exact_fixture(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        self.assertEqual(len(self.points), 31)
        self.assertEqual(sum(len(p["locations"]["elements"]) for p in self.points.values()), 505)
        world = self.output["world_snapshots"]["opening-map"]
        self.assertEqual(world["players"][0]["owned_tech_ids"], [6, 37, 39, 52])
        self.assertEqual([p["id"] for p in world["players"]], list(range(1, 8)))

    def test_two_pickers_have_distinct_visible_choices_and_costs(self):
        for action, expected, bounds in (
            ("open-first", contract.ROWS["ability-one"], [199, 315, 825, 454]),
            ("open-second", contract.ROWS["ability-two"], [199, 325, 825, 445]),
        ):
            with self.subTest(action=action):
                elements = self.elements(action)
                self.assertEqual(elements["dialog"]["bounds"], bounds)
                self.assertEqual([r["label"] for r in elements.values() if r["role"] == "option"], list(expected))
                self.assertEqual([r["label"] for key, r in elements.items() if key.endswith("-cost")],
                                 ["COST: 1"] * (len(expected) - 1))
                self.assertTrue(elements["option-0"]["selected"])
                self.assertEqual(elements["cancel-label"]["label"], "CANCEL")
        selected = self.elements("highlight-second")
        self.assertTrue(selected["option-1"]["selected"])
        self.assertEqual(selected["option-1"]["bounds"], [211, 384, 811, 400])
        self.assertEqual(self.points["cancel-second"]["draft"]["ability_flags"], 32)
        self.assertIsNone(self.points["cancel-second"]["dual_design"])

    def test_apply_commits_both_and_reopening_matches_the_native_cards(self):
        before = self.points["choose-second"]
        self.assertIsNone(before["dual_design"])
        self.assertEqual(before["draft"]["ability_flags"], 16416)
        self.assertEqual(self.points["apply-both"]["dual_design"], contract.DUAL_JET)
        layout = self.elements("apply-both")
        self.assertEqual(layout["ability-1"]["bounds"], [675, 266, 780, 357])
        self.assertEqual(layout["ability-1"]["native_bounds"], [678, 269, 777, 354])
        self.assertEqual(layout["ability-2"]["bounds"], [675, 360, 780, 451])
        self.assertEqual(layout["ability-2"]["native_bounds"], [678, 363, 777, 448])
        self.assertEqual(layout["material-quote"]["label"], "COST: 32")
        self.assertEqual(layout["design-stats"]["label"], "<1>-1-8 SAM, TRAINED")
        self.assertEqual(self.points["reselect"]["draft"], before["draft"])

    def test_clearing_second_ability_creates_a_separate_draft_then_design(self):
        before = self.points["edit-second"]
        self.assertEqual((before["draft"]["slot"], before["draft"]["ability_flags"]), (65, 16416))
        self.assertTrue(self.elements("edit-second")["option-0"]["selected"])
        draft = self.points["choose-none"]
        self.assertEqual((draft["draft"]["slot"], draft["draft"]["ability_flags"]), (66, 32))
        self.assertIsNone(draft["single_design"])
        self.assertEqual(self.elements("choose-none")["ability-2-name"]["label"], "NONE")
        self.assertEqual(self.elements("choose-none")["material-quote"]["label"], "COST: 24")
        self.assertEqual(self.points["apply-single"]["single_design"], contract.SINGLE_JET)
        self.assertEqual(self.points["apply-single"]["dual_design"], contract.DUAL_JET)

    def test_load_eliminates_post_save_design_and_restores_the_selected_pair(self):
        self.assertFalse(self.points["named-save"]["save_present"])
        self.assertTrue(self.points["confirm-save"]["save_present"])
        self.assertEqual(self.elements("named-save")["filename-ink"]["bounds"], [366, 482, 431, 491])
        self.assertEqual(self.elements("load-dialog")["entry-file"]["bounds"], [359, 230, 664, 246])
        self.assertEqual(self.points["load-dialog"]["single_design"], contract.SINGLE_JET)
        self.assertIsNone(self.points["load-summary"]["single_design"])
        self.assertEqual(self.points["load-summary"]["dual_design"], contract.DUAL_JET)
        self.assertEqual(self.elements("load-summary")["mission-year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(self.points["select-restored"]["draft"], self.points["reselect"]["draft"])
        self.assertEqual(self.points["select-restored"]["locations"], self.points["reselect"]["locations"])
        self.assertTrue(self.output["save_unchanged"])

    def test_reject_invalid_second_ability_slot_rollback_or_native_rectangle(self):
        for change in ("slot", "rectangle", "opponent"):
            with self.subTest(change=change):
                result = deepcopy(self.output)
                restored = next(p for p in result["trace"] if p["action"] == "select-restored")
                if change == "slot":
                    restored["single_design"] = dict(contract.SINGLE_JET)
                elif change == "rectangle":
                    control = next(r for r in restored["locations"]["elements"] if r["id"] == "ability-2")
                    control["native_bounds"][0] += 1
                else:
                    result["world_snapshots"]["select-restored"]["players"][1]["research_accumulated"] += 1
                with self.assertRaises(ProtocolError):
                    contract.validate_output(result)


if __name__ == "__main__":
    unittest.main()
