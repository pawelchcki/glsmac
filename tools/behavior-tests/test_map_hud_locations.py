"""Check repeat-backed geometry and native selection of the original map HUD."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import map_hud_locations_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/map-hud-locations.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-map-hud-locations.json"


class MapHudLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.output = validate_observations(read_json(OBSERVATIONS), suite)[cls.case["id"]]
        cls.ready, cls.held = cls.output["checkpoints"]

    @staticmethod
    def elements(point):
        return {element["id"]: element for element in point["locations"]["elements"]}

    def test_first_city_panels_and_campaign_controls(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        ready = self.elements(self.ready)
        self.assertEqual(len(ready), 36)
        self.assertEqual({name: ready[name]["bounds"] for name in (
            "unit-pane", "tile-pane", "occupants", "central", "left-info", "right-info",
            "campaign-info", "menu", "commlink", "turn-complete", "minimap", "globe", "map-display",
        )}, {
            "unit-pane": [8, 571, 136, 759],
            "tile-pane": [140, 571, 241, 700],
            "occupants": [139, 703, 764, 759],
            "central": [266, 581, 759, 679],
            "left-info": [269, 584, 495, 676],
            "right-info": [498, 584, 724, 676],
            "campaign-info": [785, 725, 901, 757],
            "menu": [11, 531, 117, 545],
            "commlink": [908, 533, 1014, 547],
            "turn-complete": [783, 572, 1016, 595],
            "minimap": [827, 679, 965, 716],
            "globe": [904, 725, 958, 757],
            "map-display": [960, 726, 1014, 757],
        })
        self.assertEqual((ready["mission-year"]["label"], ready["energy"]["label"]),
                         ("MISSION YEAR 2101", "ENERGY: 11"))
        self.assertEqual(ready["tile-coordinates"]["label"], "(19,67)")
        self.assertEqual(ready["tile-coordinates"]["bounds"], [189, 681, 232, 692])

    def test_hold_changes_order_selection_and_two_painted_flag_glyphs(self):
        ready = self.elements(self.ready)
        held = self.elements(self.held)
        self.assertEqual(held.keys() - ready.keys(), {"unit-flag-hold", "stack-unit-flag-hold"})
        self.assertEqual(ready.keys() - held.keys(), set())
        self.assertEqual({name for name, row in ready.items() if row != held[name]},
                         {"order", "stack-unit-card"})
        self.assertEqual((ready["order"]["label"], ready["order"]["bounds"]),
                         ("NO ORDERS", [15, 712, 70, 721]))
        self.assertEqual((held["order"]["label"], held["order"]["bounds"]),
                         ("HOLD", [15, 712, 39, 721]))
        self.assertTrue(ready["stack-unit-card"]["selected"])
        self.assertFalse(held["stack-unit-card"]["selected"])
        self.assertEqual(ready["stack-unit-card"]["bounds"], held["stack-unit-card"]["bounds"])
        self.assertEqual(held["unit-flag-hold"]["bounds"], [26, 585, 32, 594])
        self.assertEqual(held["stack-unit-flag-hold"]["bounds"], [223, 716, 229, 725])

    def test_hold_preserves_the_other_observed_world_fields(self):
        state = deepcopy(self.ready["state"])
        scout, = [unit for unit in state["world"]["units"] if unit["owner"] == 1]
        scout["order_code"] = 2
        state["active_mode"] = 0
        state["active_unit_runtime_id"] = -1
        self.assertEqual(state, self.held["state"])
        self.assertEqual(len(state["world"]["players"]), 7)

    def test_geometry_outside_its_parent_fails_the_contract(self):
        output = deepcopy(self.output)
        order = self.elements(output["checkpoints"][1])["order"]
        order["bounds"] = [20, 20, 40, 40]
        with self.assertRaises(ProtocolError):
            contract.validate_output(output)


if __name__ == "__main__":
    unittest.main()
