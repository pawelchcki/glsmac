"""Verify original coastal Chassis, Weapon, and Armor choices through Apply."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_coastal_foil_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-coastal-foil.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-coastal-foil.json"


class WorkshopCoastalFoilTests(unittest.TestCase):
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

    def test_repeats_and_native_shore(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 20)
        self.assertEqual(sum(len(p["locations"]["elements"]) for p in self.points.values()), 260)
        shore = self.output["coast"]
        self.assertEqual(shore["base_id"], 0)
        self.assertEqual(shore["land_tile"], {"xy": [19, 67], "contour": 64, "region": 1})
        self.assertEqual([tile["xy"] for tile in shore["adjacent_shallows"]], [[20, 66], [20, 68], [21, 67]])
        self.assertTrue(all(tile["contour"] == 50 and tile["region"] == 65 for tile in shore["adjacent_shallows"]))
        self.assertEqual(shore["shallow_tile_count"], 31)

    def test_chassis_picker_exposes_foil_and_its_movement_label(self):
        opened = self.elements("open-chassis")
        options = [row for row in opened.values() if row["role"] == "option"]
        self.assertEqual(len(options), 9)
        self.assertEqual([row["label"] for row in options if row["label"]], ["INFANTRY", "FOIL"])
        self.assertEqual(opened["picker-frame"]["bounds"], [239, 168, 784, 546])
        self.assertEqual(opened["cell-0-3"]["bounds"], [567, 172, 672, 263])
        self.assertEqual(opened["cell-0-3-name"]["bounds"], [609, 176, 631, 183])
        self.assertEqual(opened["cell-0-3-category"]["label"], "SEA")
        self.assertEqual(opened["cell-0-3-value"]["label"], "4")

    def test_hover_cancel_and_unlabelled_click_keep_their_native_choice(self):
        hovered = self.elements("hover-foil")
        self.assertTrue(hovered["cell-0-0"]["selected"])
        self.assertTrue(hovered["cell-0-3"]["highlighted"])
        self.assertFalse(hovered["cell-0-3"]["selected"])
        self.assertEqual(self.points["cancel-hover"]["draft"]["chassis_id"], 0)
        self.assertEqual(self.elements("reopen-on-infantry"), self.elements("reopen-before-foil"))
        self.assertIsNone(self.elements("reopen-on-foil")["cell-0-4"]["label"])
        self.assertEqual(self.points["click-unlabelled"]["modal_state"], 1)
        self.assertEqual(self.points["click-unlabelled"]["draft"]["chassis_id"], 3)
        self.assertEqual(self.elements("choose-foil"), self.elements("click-unlabelled"))

    def test_troop_transport_and_synthmetal_are_actual_visible_choices(self):
        weapon = self.elements("open-weapon")
        armor = self.elements("open-armor")
        self.assertEqual(weapon["cell-3-4-name"]["label"], "TROOP TRANSPORT")
        self.assertEqual(weapon["cell-3-4-name"]["bounds"], [696, 458, 760, 476])
        self.assertEqual(armor["cell-0-1-name"]["label"], "SYNTHMETAL ARMOR")
        self.assertEqual(armor["cell-0-1-name"]["bounds"], [369, 176, 439, 194])
        self.assertEqual(self.points["choose-transport"]["draft"]["weapon_id"], 19)
        self.assertEqual(self.points["choose-synthmetal"]["draft"]["armor_id"], 1)
        self.assertIsNone(self.points["choose-synthmetal"]["design"])
        self.assertEqual(self.points["choose-transport"]["render"]["cost_minerals"], 24)
        self.assertEqual(self.points["choose-synthmetal"]["render"]["cost_minerals"], 32)

    def test_apply_creates_new_slot_and_reselect_restores_the_committed_ship(self):
        authored = self.points["apply-design"]["design"]
        self.assertEqual(authored, contract.SHIP)
        self.assertTrue(authored["prototyped"])
        self.assertNotIn(authored["slot"], {row["slot"] for row in self.output["initial_prototypes"]})
        self.assertEqual(self.points["reopen-workshop"]["draft"]["slot"], 69)
        self.assertEqual(self.points["reselect-design"]["design"], authored)
        self.assertEqual(self.elements("reselect-design"), self.elements("apply-design"))
        self.assertEqual(self.elements("reselect-design")["cargo"]["label"], "CARGO: 2")
        self.assertEqual(self.elements("reselect-design")["design-stats"]["label"], "0-2-3")

    def test_rejects_wrong_coast_or_chassis(self):
        for change in ("coast", "chassis"):
            with self.subTest(change=change):
                result = deepcopy(self.output)
                if change == "coast":
                    result["coast"]["adjacent_shallows"].pop()
                else:
                    point = next(row for row in result["trace"] if row["action"] == "apply-design")
                    point["design"]["chassis_id"] = 0
                with self.assertRaises(ProtocolError):
                    contract.validate_output(result)


if __name__ == "__main__":
    unittest.main()
