"""Verify the original Workshop stock Reactor and Special Ability geometry."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_special_locations_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-special-locations.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-special-locations.json"


class WorkshopSpecialLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        observed = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(observed, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}
        cls.repeat = observed["repeat"]

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_repeat_count_and_stock_world(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 18)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.points.values()), 86)
        human, = [player for player in self.output["world"]["players"] if player["is_human"]]
        self.assertEqual((human["id"], human["owned_tech_ids"]), (1, [6]))
        self.assertTrue(all(point["world_and_prototypes_unchanged"] for point in self.points.values()))

    def test_reactor_four_cells_and_the_fission_label(self):
        opened = self.elements("open-reactor")
        self.assertEqual(opened["picker-frame"]["bounds"], [239, 168, 784, 546])
        self.assertEqual([opened[f"reactor-{i}"]["bounds"] for i in range(4)], [
            [243, 172, 348, 263], [351, 172, 456, 263], [459, 172, 564, 263], [567, 172, 672, 263],
        ])
        self.assertEqual(opened["reactor-name"]["bounds"], [258, 176, 335, 183])
        self.assertEqual(opened["reactor-power"]["label"], "POWER")
        self.assertEqual(opened["reactor-value"]["label"], "1")
        self.assertEqual(opened["reactor-art-0"]["bounds"], [283, 201, 308, 236])
        self.assertEqual(opened["reactor-art-1"]["bounds"], [391, 201, 416, 236])
        self.assertEqual(opened["reactor-art-2"]["bounds"], [497, 192, 525, 242])
        self.assertIsNone(opened["reactor-1"]["label"])

    def test_unlabelled_reactor_click_dismisses_without_selecting_it(self):
        hovered = self.elements("hover-reactor-second")
        self.assertEqual(self.elements("click-reactor-second"), {})
        self.assertEqual(self.points["click-reactor-second"]["modal_state"], 1)
        self.assertEqual(self.points["click-reactor-second"]["draft"]["reactor_id"], 1)
        self.assertTrue(hovered["reactor-0"]["selected"])
        self.assertFalse(hovered["reactor-0"]["highlighted"])
        self.assertFalse(hovered["reactor-1"]["selected"])
        self.assertTrue(hovered["reactor-1"]["highlighted"])
        self.assertEqual(self.elements("cancel-reactor"), {})
        self.assertEqual(self.elements("reopen-reactor"), self.elements("open-reactor"))
        self.assertEqual(self.elements("reopen-reactor-for-fission"), self.elements("open-reactor"))
        self.assertEqual(self.points["select-fission"]["modal_state"], 1)

    def test_first_ability_selector_has_one_selected_row(self):
        opened = self.elements("open-ability-one")
        self.assertEqual(opened["dialog"]["bounds"], [199, 334, 825, 435])
        self.assertEqual(opened["title"]["label"], "SELECT SPECIAL ABILITY")
        self.assertEqual(opened["title"]["bounds"], [423, 347, 594, 357])
        self.assertEqual(opened["ability-row"]["bounds"], [208, 371, 814, 393])
        self.assertEqual(opened["ability-selection"]["bounds"], [211, 374, 811, 390])
        self.assertTrue(opened["ability-selection"]["selected"])
        self.assertEqual(opened["ability-label"]["label"], "NO SPECIAL ABILITY")
        self.assertEqual(opened["ok"]["bounds"], [211, 405, 508, 425])
        self.assertEqual(opened["cancel"]["bounds"], [514, 405, 811, 425])
        self.assertEqual(self.elements("reopen-ability-one"), opened)
        self.assertEqual(self.points["cancel-ability-one"]["modal_state"], 1)
        self.assertEqual(self.points["select-no-ability"]["draft"]["ability_flags"], 0)

    def test_second_ability_opens_the_neural_grafting_warning(self):
        warning = self.elements("open-ability-two")
        self.assertEqual(warning["dialog"]["bounds"], [170, 285, 854, 484])
        self.assertEqual(warning["portrait"]["bounds"], [177, 319, 377, 439])
        self.assertEqual(warning["body-panel"]["bounds"], [382, 319, 848, 368])
        self.assertEqual(warning["line-1"]["label"], contract.ABILITY_WARNING[0])
        self.assertEqual(warning["line-2"]["label"], contract.ABILITY_WARNING[1])
        self.assertEqual(warning["ok"]["bounds"], [182, 454, 840, 474])
        self.assertEqual(self.elements("cancel-ability-two"), {})
        self.assertEqual(self.elements("reopen-ability-two"), warning)
        self.assertEqual(self.points["dismiss-ability-warning"]["draft"]["ability_flags"], 0)

    def test_rejects_hidden_label_outside_measured_parent(self):
        modified = deepcopy(self.output)
        opener = next(point for point in modified["trace"] if point["action"] == "open-ability-one")
        label = next(row for row in opener["locations"]["elements"] if row["id"] == "ability-label")
        label["bounds"] = [15, 15, 40, 40]
        with self.assertRaises(ProtocolError):
            contract.validate_output(modified)


if __name__ == "__main__":
    unittest.main()
