"""Validate the original paired Needlejet end-turn captures without game assets."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_needlejet_refuel_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-needlejet-refuel.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-needlejet-refuel.json"


class WorkshopNeedlejetRefuelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def points(self, case_id):
        return {point["action"]: point for point in self.outputs[case_id]["trace"]}

    @staticmethod
    def aircraft(point):
        jet, = [unit for unit in point["world"]["units"] if unit["prototype_id"] == 65]
        return jet

    @staticmethod
    def elements(point):
        return {row["id"]: row for row in point["locations"]["elements"]}

    def test_repeated_pairs_have_exact_scope_and_observations(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        counts = []
        for case in self.suite["cases"]:
            contract.validate_case(case)
            output = self.outputs[case["id"]]
            contract.validate_output(output, case)
            trace = output["trace"]
            counts.append((len(trace), sum(len(point["locations"]["elements"]) for point in trace)))
        contract.validate_pair(self.outputs)
        self.assertEqual(counts, [(4, 68), (5, 79)])
        first_flight = read_json(UI / "observations/smacx-gog-2.0-design-workshop-needlejet-flight.json")
        returned = first_flight["observations"][0]["output"]["trace"][-1]
        self.assertEqual(returned["action"], "return-west")
        for output in self.outputs.values():
            for key in ("world", "design", "tile_anchors", "map_selection"):
                self.assertEqual(output["trace"][0][key], returned[key])

    def test_presented_turn_dialog_and_keyboard_focus_are_measured(self):
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                points = self.points(case["id"])
                opened = self.elements(points["request-end-turn"])
                selected = self.elements(points["highlight-yes"])
                self.assertEqual(opened["confirmation"]["bounds"], [262, 255, 761, 546])
                self.assertEqual(opened["heading"]["label"], "OPERATIONS DIRECTOR")
                self.assertEqual(opened["turn-button"]["bounds"], [783, 572, 1016, 595])
                self.assertEqual(opened["cancel"]["bounds"], [272, 340, 749, 360])
                self.assertEqual(opened["yes"]["bounds"], [272, 362, 749, 382])
                self.assertEqual(opened["ok"]["bounds"], [272, 392, 749, 412])
                self.assertTrue(opened["cancel"]["selected"])
                self.assertFalse(opened["yes"]["selected"])
                self.assertFalse(selected["cancel"]["selected"])
                self.assertTrue(selected["yes"]["selected"])
                self.assertEqual(points["request-end-turn"]["world"], points["highlight-yes"]["world"])

    def test_home_turn_restores_full_fuel_and_movement(self):
        points = self.points(contract.HOME_CASE)
        before = points["replay-first-flight"]
        after = points["confirm-end-turn"]
        self.assertEqual((before["world"]["turn"], after["world"]["turn"]), (2, 3))
        self.assertEqual((self.aircraft(before)["movement_spent"], self.aircraft(after)["movement_spent"]), (6, 0))
        self.assertEqual((self.aircraft(after)["x"], self.aircraft(after)["y"]), (19, 67))
        self.assertEqual(self.aircraft(after)["home_base_id"], 0)
        self.assertEqual(after["map_selection"], contract.ACTIVE_UNIT)
        self.assertEqual(after["garrison"], [0, 7])
        for point, year, fuel, moves in ((before, 2102, "18/20", 8), (after, 2103, "20/20", 10)):
            hud = self.elements(point)
            self.assertEqual(hud["mission-year"]["label"], f"MISSION YEAR {year}")
            self.assertEqual(hud["visible-fuel"]["label"], fuel)
            self.assertEqual(hud["visible-fuel"]["rgb"], [0, 255, 0])
            self.assertEqual(hud["visible-fuel"]["bounds"], [45, 726, 75, 735])
            self.assertEqual(hud["moves"]["label"], f"MOVES: {moves}")

    def test_away_confirmation_yields_yellow_fuel_and_retained_year(self):
        points = self.points(contract.AWAY_CASE)
        before = points["fly-east-again"]
        after = points["confirm-end-turn"]
        self.assertEqual((before["world"]["turn"], after["world"]["turn"]), (2, 2))
        self.assertEqual((self.aircraft(before)["movement_spent"], self.aircraft(after)["movement_spent"]), (9, 0))
        self.assertEqual((self.aircraft(before)["work"], self.aircraft(after)["work"]), (0, 1))
        self.assertEqual((self.aircraft(after)["x"], self.aircraft(after)["y"]), (21, 67))
        self.assertEqual(self.aircraft(after)["home_base_id"], 0)
        self.assertEqual(after["map_selection"], contract.ACTIVE_UNIT)
        self.assertEqual(after["garrison"], [0])
        self.assertTrue(after["tile_anchors"][1]["vehicle_present"])
        self.assertEqual((before["human_base"]["raw_minerals"], after["human_base"]["raw_minerals"]), (0, 1))
        hud = self.elements(after)
        self.assertEqual(hud["mission-year"]["label"], "MISSION YEAR 2102")
        self.assertEqual(self.elements(before)["visible-fuel"]["label"], "17/20")
        self.assertEqual(hud["visible-fuel"]["label"], "10/20")
        self.assertEqual(hud["visible-fuel"]["rgb"], [255, 255, 0])
        self.assertEqual(hud["visible-fuel"]["bounds"], [45, 726, 75, 735])
        self.assertEqual(hud["moves"]["label"], "MOVES: 10")

    def test_reject_fabricated_away_refuel_or_year_advance(self):
        case = self.suite["cases"][1]
        for change in ("fuel", "year"):
            with self.subTest(change=change):
                rewritten = deepcopy(self.outputs[contract.AWAY_CASE])
                point = rewritten["trace"][-1]
                if change == "fuel":
                    self.elements(point)["visible-fuel"]["label"] = "20/20"
                else:
                    point["world"]["turn"] = 3
                with self.assertRaises(ProtocolError):
                    contract.validate_output(rewritten, case)

    def test_reject_unobserved_rival_change_between_outcomes(self):
        results = deepcopy(self.outputs)
        results[contract.AWAY_CASE]["trace"][-1]["world"]["players"][1]["research_accumulated"] += 1
        with self.assertRaises(ProtocolError):
            contract.validate_pair(results)


if __name__ == "__main__":
    unittest.main()
