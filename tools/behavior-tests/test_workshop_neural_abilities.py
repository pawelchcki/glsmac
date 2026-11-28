"""Verify original Neural Grafting choices, selection, draft and committed design."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_neural_abilities_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-neural-abilities.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-neural-abilities.json"


class WorkshopNeuralAbilitiesTests(unittest.TestCase):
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

    def test_repeat_count_and_technology_fixture(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 18)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.points.values()), 195)
        human, = [p for p in self.output["world"]["players"] if p["is_human"]]
        self.assertEqual((human["id"], human["owned_tech_ids"]), (1, [6, 37, 52]))

    def test_second_ability_picker_omits_the_first_ability(self):
        first = self.elements("open-first")
        second = self.elements("open-second")
        self.assertEqual(first["dialog"]["bounds"], [199, 315, 825, 454])
        self.assertEqual(first["option-1"]["label"], contract.MORALE)
        self.assertEqual(first["option-2"]["label"], contract.POLICE)
        self.assertEqual(first["option-2-cost"]["bounds"], [760, 395, 805, 407])
        self.assertEqual(second["dialog"]["bounds"], [199, 325, 825, 445])
        self.assertEqual(second["choices"]["bounds"], [208, 362, 814, 403])
        self.assertEqual(second["option-1"]["label"], contract.POLICE)
        self.assertEqual(second["option-1"]["bounds"], [211, 384, 811, 400])
        self.assertEqual(second["option-1-cost"]["label"], "COST: 1")
        self.assertNotIn("option-2", second)

    def test_highlight_and_cancel_leave_native_draft_and_table_alone(self):
        focused = self.elements("highlight-second")
        self.assertTrue(focused["option-1"]["selected"])
        self.assertFalse(focused["option-0"]["selected"])
        self.assertEqual(self.points["highlight-first"]["draft"]["ability_flags"], 0)
        for action in ("choose-first", "open-second", "highlight-second", "cancel-second", "reopen-second"):
            self.assertEqual(self.points[action]["draft"]["ability_flags"], contract.HIGH_MORALE)
            self.assertIsNone(self.points[action]["committed_design"])
        self.assertEqual(self.elements("open-second"), self.elements("reopen-second"))

    def test_second_draft_choice_is_preserved_when_picker_reopens_on_none(self):
        changed = self.points["choose-second"]
        self.assertEqual(changed["draft"]["ability_flags"], contract.TWO_ABILITIES)
        self.assertIsNone(changed["committed_design"])
        self.assertEqual(changed["render"]["cost_minerals"], 16)
        self.assertEqual(self.points["cancel-second"]["render"]["cost_minerals"], 8)
        again = self.elements("open-second-with-two")
        self.assertTrue(again["option-0"]["selected"])
        self.assertEqual(again["option-0"]["label"], contract.NONE)
        self.assertEqual(self.points["open-second-with-two"]["draft"]["ability_flags"], contract.TWO_ABILITIES)
        self.assertEqual(self.points["escape-with-two"]["draft"], changed["draft"])

    def test_apply_commits_and_reselects_both_abilities(self):
        self.assertIsNone(self.points["escape-with-two"]["committed_design"])
        authored = self.points["apply"]["committed_design"]
        self.assertEqual(authored, contract.DESIGN)
        self.assertEqual(authored["slot"], 64)
        self.assertTrue(authored["prototyped"])
        self.assertEqual(authored["stored_cost"], 2)
        self.assertEqual(self.points["reopen"]["draft"]["slot"], 65)
        self.assertEqual(self.points["close"]["committed_design"], authored)
        self.assertEqual(self.elements("apply"), self.elements("reselect-design"))
        reselected = self.elements("reselect-design")
        self.assertEqual(reselected["ability-1-name"]["bounds"], [681, 333, 740, 342])
        self.assertEqual(reselected["ability-2-name"]["bounds"], [679, 427, 775, 434])
        self.assertEqual(reselected["material-quote"]["bounds"], [483, 229, 540, 238])

    def test_rejects_early_commit_or_lost_second_ability(self):
        for change in ("unapplied-row", "lost-ability"):
            with self.subTest(change=change):
                output = deepcopy(self.output)
                point = next(p for p in output["trace"] if p["action"] == "choose-second")
                if change == "unapplied-row":
                    point["committed_design"] = contract.DESIGN
                else:
                    point["draft"]["ability_flags"] = contract.HIGH_MORALE
                with self.assertRaises(ProtocolError):
                    contract.validate_output(output)


if __name__ == "__main__":
    unittest.main()
