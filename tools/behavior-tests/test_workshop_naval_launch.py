"""Verify actual original naval construction, native queue selection, and launch."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_naval_launch_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-naval-launch.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-naval-launch.json"


class WorkshopNavalLaunchTests(unittest.TestCase):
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

    def test_repeats_coast_and_design_recipe(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 17)
        self.assertEqual(sum(len(p["locations"]["elements"]) for p in self.points.values()), 145)
        self.assertEqual(self.output["coast"]["land_tile"]["xy"], [19, 67])
        self.assertEqual(self.points["apply-design"]["design"], contract.SHIP)
        self.assertEqual(self.points["apply-design"]["render"]["cost_minerals"], 32)
        self.assertIsNone(self.points["choose-synthmetal"]["design"])

    def test_native_picker_and_painted_selection_are_distinct_from_the_project(self):
        opened = self.points["open-production-picker"]
        highlighted = self.points["highlight-transport"]
        self.assertEqual(opened["picker"]["selected_index"], 7)
        self.assertEqual(opened["picker"]["items"][7]["native_id"], 1)
        self.assertEqual(highlighted["picker"]["selected_index"], 3)
        self.assertEqual(highlighted["picker"]["items"][3]["native_id"], 68)
        self.assertEqual(highlighted["human_base"]["project_id"], 1)
        layout = self.elements("highlight-transport")
        self.assertEqual(layout["transport-turns"]["label"], "23 TURNS")
        self.assertEqual(layout["transport-stats"]["label"], "0-2-3")
        self.assertEqual(layout["focused-option"]["bounds"], [582, 70, 712, 173])
        confirmed = self.points["confirm-production"]
        self.assertEqual(confirmed["human_base"]["project_id"], 68)
        self.assertEqual(confirmed["queue_size"], 0)
        self.assertEqual(confirmed["human_base"]["raw_minerals"], 9)
        self.assertEqual(confirmed["render"]["turn_estimate"], "TURNS: 23")

    def test_declared_stock_input_then_actual_native_birth_and_garrison(self):
        staged = self.points["stage-minerals"]
        live = self.points["complete-production"]
        self.assertEqual(staged["human_base"]["raw_minerals"], 31)
        self.assertEqual(staged["garrison"], [0])
        self.assertEqual(live["human_base"]["raw_minerals"], 0)
        ship, = [row for row in live["world"]["units"] if row["prototype_id"] == 68]
        self.assertEqual(ship, contract.BIRTH)
        self.assertEqual(ship["home_base_id"], live["human_base"]["runtime_id"])
        self.assertEqual(live["garrison"], [0, 7])
        self.assertEqual(live["map_selection"], {"mode": 1, "unit_runtime_id": 7})
        self.assertEqual(self.elements("complete-production")["production-notice"]["label"], contract.BUILD_NOTICE)

    def test_actual_launch_keeps_home_and_spends_one_move(self):
        birth = self.points["complete-production"]
        launched = self.points["launch-east"]
        ship, = [row for row in launched["world"]["units"] if row["prototype_id"] == 68]
        self.assertEqual(ship, contract.LAUNCHED)
        self.assertEqual(launched["garrison"], [0])
        self.assertEqual(launched["map_selection"], birth["map_selection"])
        self.assertEqual(launched["human_base"], birth["human_base"])
        water = launched["tile_anchors"][1]
        self.assertEqual((water["xy"], water["contour"], water["region"]), ([21, 67], 50, 65))
        self.assertTrue(water["vehicle_present"])
        self.assertEqual(water["occupant_slot"], 1)

    def test_map_name_water_flag_hull_and_unit_hud_locations(self):
        born = self.elements("complete-production")
        launched = self.elements("launch-east")
        self.assertEqual(born["world-city-name"]["bounds"], [488, 331, 569, 342])
        self.assertEqual(launched["world-city-name"], born["world-city-name"])
        self.assertEqual(launched["launched-flag"]["bounds"], [598, 269, 614, 292])
        self.assertEqual(launched["launched-hull"]["bounds"], [605, 290, 656, 319])
        self.assertEqual(launched["moves"]["label"], "MOVES: 2")
        self.assertEqual(launched["cargo"]["label"], "CARGO: 0/2")
        self.assertEqual(launched["water-kind"]["label"], "OCEAN SHELF")
        self.assertEqual(launched["water-depth"]["label"], "DEPTH: 488M")

    def test_reject_wrong_home_assignment_or_rival_change_on_launch(self):
        for change in ("home", "rival"):
            with self.subTest(change=change):
                result = deepcopy(self.output)
                moved = next(p for p in result["trace"] if p["action"] == "launch-east")
                if change == "home":
                    moved["world"]["units"][-1]["home_base_id"] = 1
                else:
                    moved["world"]["players"][1]["research_accumulated"] += 1
                with self.assertRaises(ProtocolError):
                    contract.validate_output(result)


if __name__ == "__main__":
    unittest.main()
