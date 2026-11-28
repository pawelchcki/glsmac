"""Verify the repeated original Workshop Chassis and Armor picker observations."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_component_locations_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-component-locations.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-component-locations.json"


class WorkshopComponentLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        recorded = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.data = validate_observations(recorded, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.data["trace"]}
        cls.repeat = recorded["repeat"]

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_reference_contract_and_repeat_count(self):
        contract.validate_case(self.case)
        contract.validate_output(self.data)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 13)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.points.values()), 132)

    def test_chassis_and_armor_painted_frames(self):
        chassis = self.elements("open-chassis")
        armor = self.elements("open-armor")
        self.assertEqual(chassis["picker-frame"]["bounds"], [239, 168, 784, 546])
        self.assertEqual(armor["picker-frame"]["bounds"], chassis["picker-frame"]["bounds"])
        self.assertEqual(chassis["cell-0-0"]["bounds"], [243, 172, 348, 263])
        self.assertEqual(chassis["cell-1-3"]["bounds"], [567, 266, 672, 357])
        self.assertEqual(armor["cell-2-3"]["bounds"], [567, 360, 672, 451])
        self.assertEqual(sum(row["role"] == "option" for row in chassis.values()), 9)
        self.assertEqual(sum(row["role"] == "option" for row in armor.values()), 14)

    def test_visible_text_and_armor_silhouettes(self):
        chassis = self.elements("open-chassis")
        armor = self.elements("open-armor")
        self.assertEqual((chassis["cell-0-0-label"]["label"], chassis["cell-0-0-label"]["bounds"]),
                         ("INFANTRY", [271, 176, 320, 183]))
        self.assertEqual(chassis["cell-0-0-category"]["label"], "LAND")
        self.assertEqual((armor["cell-0-0-label"]["label"], armor["cell-0-0-label"]["bounds"]),
                         ("NO ARMOR", [269, 176, 323, 183]))
        self.assertEqual((armor["cell-0-0-category"]["label"], armor["cell-0-0-value"]["label"]),
                         ("SHIELDING", "1"))
        self.assertEqual(sum(row["role"] == "image" for row in armor.values()), 13)
        self.assertEqual(armor["cell-0-1-silhouette"]["bounds"], [395, 205, 411, 231])
        self.assertEqual(armor["cell-0-1-silhouette"]["parent"], "cell-0-1")
        self.assertIsNone(armor["cell-0-1"]["label"])

    def test_hover_leaves_draft_selection_and_escape_restores_focus(self):
        for picker in ("chassis", "armor"):
            with self.subTest(picker=picker):
                opened = self.elements(f"open-{picker}")
                hovered = self.elements(f"hover-{picker}-next")
                self.assertTrue(opened["cell-0-0"]["highlighted"])
                self.assertFalse(hovered["cell-0-0"]["highlighted"])
                self.assertTrue(hovered["cell-0-0"]["selected"])
                self.assertTrue(hovered["cell-0-1"]["highlighted"])
                self.assertFalse(hovered["cell-0-1"]["selected"])
                self.assertEqual({name for name, row in opened.items() if row != hovered[name]},
                                 {"cell-0-0", "cell-0-1"})
                self.assertEqual(self.elements(f"cancel-{picker}"), {})
                self.assertEqual(self.points[f"cancel-{picker}"]["modal_state"], 1)
                self.assertEqual(self.elements(f"reopen-{picker}"), opened)
        self.assertEqual(self.points["close-workshop"]["modal_state"], 0)
        self.assertTrue(all(point["designs_unchanged"] for point in self.points.values()))
        self.assertEqual([player["id"] for player in self.data["world"]["players"]], list(range(1, 8)))

    def test_rejects_missing_geometry_and_changed_draft(self):
        for change in ("missing-cell", "changed-draft"):
            with self.subTest(change=change):
                output = deepcopy(self.data)
                opened = next(point for point in output["trace"] if point["action"] == "open-chassis")
                if change == "missing-cell":
                    opened["locations"]["elements"].pop()
                else:
                    opened["draft"]["chassis_id"] = 1
                with self.assertRaises(ProtocolError):
                    contract.validate_output(output)


if __name__ == "__main__":
    unittest.main()
