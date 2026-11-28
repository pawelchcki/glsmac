"""Validate the original built Laser Squad retirement trace without game assets."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_built_retirement_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-built-retirement.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-built-retirement.json"


class WorkshopBuiltRetirementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_two_repeats_follow_the_existing_natural_production(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        self.assertEqual(len(self.points), 9)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.points.values()), 94)
        earlier = read_json(UI / "observations/smacx-gog-2.0-design-workshop-first-production.json")
        built = earlier["observations"][0]["output"]["trace"][-1]
        self.assertEqual(built["action"], "close-gallery")
        self.assertEqual(self.points["built"]["world"], built["world"])

    def test_warning_names_the_design_and_one_operating_unit(self):
        workshop = self.elements("select-built")
        self.assertEqual(workshop["retire"]["bounds"], [675, 489, 780, 509])
        self.assertEqual(workshop["in-use"]["label"], "1 ACTIVE")
        self.assertEqual(workshop["in-production"]["label"], "1 IN PRODUCTION")
        warning = self.elements("request-retire")
        self.assertEqual(warning["dialog"]["bounds"], [171, 260, 852, 509])
        self.assertEqual(warning["caption"]["label"], "CHIEF ENGINEER")
        self.assertEqual(tuple(warning[key]["label"] for key in ("warning-0", "warning-1")), contract.WARNING)
        self.assertEqual(warning["warning-1"]["bounds"], [389, 320, 666, 335])
        self.assertEqual(warning["decline"]["bounds"], [183, 427, 838, 447])
        self.assertEqual(warning["confirm"]["bounds"], [183, 449, 838, 469])
        self.assertEqual(warning["ok"]["bounds"], [183, 479, 838, 499])

    def test_default_declines_and_down_only_moves_focus(self):
        initial = self.points["select-built"]
        for action, selected in (("request-retire", "decline"), ("request-retire-again", "decline"),
                                 ("highlight-retire", "confirm")):
            with self.subTest(action=action):
                layout = self.elements(action)
                self.assertTrue(layout[selected]["selected"])
                self.assertEqual(layout["choice-highlight"]["parent"], selected)
        for action in ("request-retire", "decline", "request-retire-again", "highlight-retire"):
            with self.subTest(action=action):
                for key in ("world", "energy", "queue", "design"):
                    self.assertEqual(self.points[action][key], initial[key])

    def test_confirm_disbands_the_unit_releases_its_slot_and_redirects_production(self):
        result = self.points["confirm-retire"]
        self.assertIsNone(result["design"])
        self.assertEqual((result["draft"]["slot"], result["draft"]["weapon_id"]), (64, 0))
        self.assertEqual(self.elements("confirm-retire")["design-card-label"]["label"], "EMPTY SLOT #1")
        actors = [row["runtime_id"] for row in result["world"]["units"] if row["owner"] == 1]
        self.assertEqual(actors, [0])
        self.assertEqual(result["queue"], {"size": 0, "current": -69, "waiting": []})
        self.assertEqual(result["human_base"]["project_id"], -69)
        self.assertEqual(result["human_base"]["raw_minerals"], 0)
        self.assertEqual(self.points["close-workshop"]["map_selection"], {"mode": 0, "unit_runtime_id": -1})

    def test_actual_map_project_and_treasury_after_workshop_closes(self):
        before = self.elements("built")
        after = self.elements("close-workshop")
        self.assertEqual(before["map-project"]["label"], "LASER SQUAD")
        self.assertEqual(after["map-project"]["label"], "STOCKPILE ENERGY")
        self.assertEqual(after["map-project"]["bounds"], [479, 249, 576, 260])
        self.assertEqual(after["map-unit"]["label"], "SCOUT PATROL")
        self.assertEqual(before["year"], after["year"])
        self.assertEqual(after["year"]["label"], "MISSION YEAR 2104")
        self.assertEqual(before["credits"], after["credits"])
        self.assertEqual(after["credits"]["label"], "ENERGY: 14")
        for point in self.points.values():
            self.assertEqual(point["energy"], contract.CREDITS)

    def test_reject_unobserved_refund_and_rival_change(self):
        for change in ("minerals", "credits", "rival"):
            with self.subTest(change=change):
                modified = deepcopy(self.output)
                result = modified["trace"][-1]
                if change == "minerals":
                    result["human_base"]["raw_minerals"] += 4
                elif change == "credits":
                    result["energy"]["1"] += 4
                else:
                    result["world"]["players"][1]["research_accumulated"] += 1
                with self.assertRaises(ProtocolError):
                    contract.validate_output(modified)


if __name__ == "__main__":
    unittest.main()
