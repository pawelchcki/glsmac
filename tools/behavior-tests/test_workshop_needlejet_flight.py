"""Verify original Needlejet construction, first-air milestone, and painted fuel."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_needlejet_flight_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-needlejet-flight.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-needlejet-flight.json"


class WorkshopNeedlejetFlightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(record, suite)[cls.case["id"]]
        cls.points = {row["action"]: row for row in cls.output["trace"]}
        cls.record = record

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_repeat_and_supported_fixture(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        self.assertEqual(len(self.points), 20)
        self.assertEqual(sum(len(p["locations"]["elements"]) for p in self.points.values()), 150)
        self.assertEqual(self.points["apply-design"]["design"], contract.DESIGN)
        self.assertEqual(self.points["apply-design"]["render"]["cost_minerals"], 24)
        choice = self.points["choose-high-morale"]
        self.assertEqual(choice["draft"]["ability_flags"], contract.HIGH_MORALE)
        self.assertIsNone(choice["design"])
        focused = [row["label"] for row in self.elements("highlight-high-morale").values()
                   if row["role"] == "option" and row["selected"]]
        self.assertEqual(focused, ["HIGH MORALE: GAINS MORALE UPGRADE"])

    def test_painted_production_offer_and_native_project_selection(self):
        opened = self.points["open-production-picker"]
        highlighted = self.points["highlight-needlejet"]
        self.assertEqual(opened["picker"]["selected_index"], 4)
        self.assertEqual(opened["picker"]["items"][4]["native_id"], 1)
        self.assertEqual(highlighted["picker"]["selected_index"], 1)
        self.assertEqual(highlighted["picker"]["items"][1]["native_id"], 65)
        self.assertEqual(highlighted["human_base"]["project_id"], 1)
        layout = self.elements("highlight-needlejet")
        self.assertEqual(layout["design-label"]["bounds"], [314, 76, 438, 87])
        self.assertEqual(layout["design-turns"]["label"], "15 TURNS")
        self.assertEqual(layout["design-stats"]["label"], "1-1-10")
        self.assertTrue(layout["design-cell"]["selected"])
        confirmed = self.points["confirm-production"]
        self.assertEqual(confirmed["human_base"]["project_id"], 65)
        self.assertEqual(confirmed["queue_size"], 0)
        self.assertEqual(confirmed["human_base"]["raw_minerals"], 9)
        self.assertEqual(confirmed["render"]["turn_estimate"], "TURNS: 15")

    def test_declared_stock_input_and_native_birth(self):
        staged = self.points["stage-minerals"]
        self.assertEqual(staged["human_base"]["raw_minerals"], 23)
        self.assertEqual(staged["garrison"], [0])
        birth = self.points["complete-production"]
        self.assertEqual(birth["human_base"]["raw_minerals"], 0)
        self.assertEqual(birth["human_base"]["project_id"], 65)
        aircraft, = [row for row in birth["world"]["units"] if row["prototype_id"] == 65]
        self.assertEqual(aircraft, contract.BIRTH)
        self.assertEqual(aircraft["home_base_id"], birth["human_base"]["runtime_id"])
        self.assertEqual(birth["garrison"], [0, 7])

    def test_actual_first_air_milestone_and_map_restoration(self):
        first_air = self.elements("complete-production")
        self.assertIn("UNVEILS THE FIRST AIR UNIT ON", first_air["caption-line-one"]["label"])
        self.assertEqual(first_air["caption-line-one"]["bounds"], [257, 132, 759, 143])
        self.assertEqual(first_air["caption-line-two"]["label"], "PLANET!")
        self.assertEqual(first_air["action-label"]["label"], "BACK")
        self.assertEqual(self.elements("back-to-gallery")["action-label"]["label"], "CLOSE")
        ready = self.points["close-gallery"]
        self.assertEqual(ready["modal_state"], 0)
        self.assertEqual(ready["world"], self.points["complete-production"]["world"])
        self.assertEqual(ready["map_selection"], {"mode": 1, "unit_runtime_id": 7})
        self.assertEqual(self.elements("close-gallery")["production-notice"]["label"], contract.BUILD_NOTICE)

    def test_fuel_movement_and_return_remain_visible_and_selected(self):
        for action, expected in contract.AIR_STATES.items():
            with self.subTest(action=action):
                aircraft, fuel, moves = expected
                point = self.points[action]
                self.assertIn(aircraft, point["world"]["units"])
                self.assertEqual(point["map_selection"], {"mode": 1, "unit_runtime_id": 7})
                self.assertEqual(point["garrison"], [0] if action == "fly-east" else [0, 7])
                self.assertEqual(point["tile_anchors"][1]["vehicle_present"], action == "fly-east")
                hud = self.elements(action)
                self.assertEqual(hud["moves"]["label"], f"MOVES: {moves}")
                self.assertEqual(hud["moves"]["bounds"], [15, 712, 69 if moves == 10 else 61, 721])
                self.assertEqual(hud["fuel-caption"]["bounds"], [15, 726, 40, 735])
                self.assertEqual(hud["visible-fuel"]["label"], fuel)
                self.assertEqual(hud["visible-fuel"]["bounds"], [45, 726, 75, 735])
                self.assertEqual(hud["tile-coordinates"]["label"], f"({aircraft['x']},67)")
                self.assertEqual(hud["world-city-name"]["bounds"], [488, 235, 569, 246])

    def test_reject_an_unobserved_fuel_reset_or_rival_change(self):
        for change in ("fuel", "rival"):
            with self.subTest(change=change):
                result = deepcopy(self.output)
                returned = next(row for row in result["trace"] if row["action"] == "return-west")
                if change == "fuel":
                    fuel = next(row for row in returned["locations"]["elements"] if row["id"] == "visible-fuel")
                    fuel["label"] = "20/20"
                else:
                    returned["world"]["players"][1]["research_accumulated"] += 1
                with self.assertRaises(ProtocolError):
                    contract.validate_output(result)


if __name__ == "__main__":
    unittest.main()
