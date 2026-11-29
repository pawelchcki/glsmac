"""Verify the original stock and Super Former work and completion traces."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-super-former"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopSuperFormerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.stock, cls.super = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {row["id"]: row for row in point["locations"]["elements"]}

    @staticmethod
    def tile(point, xy):
        return next(tile for tile in point["tiles"] if (tile["x"], tile["y"]) == xy)

    def test_pinned_minimal_source_and_original_workshop_recipe(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], prototype=127), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["EcoEng2"])
        for name in ("opening", "workshop", "designs"):
            self.assertEqual(self.stock[name], self.super[name])
        self.assertEqual(self.super["opening"]["world"]["players"][0]["owned_tech_ids"], [6, 62])
        phases = {point["phase"]: point for point in self.super["workshop"]}
        stock = phases["select-stock-former"]["draft"]
        self.assertEqual((stock["slot"], stock["weapon_id"], stock["ability_flags"]), (1, 18, 0))
        for phase, active in (("open-ability-picker", False), ("focus-super-former", True)):
            items = self.elements(phases[phase])
            self.assertEqual(items["option-1"]["label"], "SUPER FORMER: TERRAFORM RATE DOUBLED")
            self.assertEqual(items["option-1-cost"]["label"], "COST: 1")
            self.assertEqual(items["option-1-label"]["bounds"], [218, 386, 479, 400])
            self.assertIs(items["option-1"]["selected"], active)
        self.assertEqual(phases["choose-super-former"]["draft"]["ability_flags"], 1)
        self.assertEqual(self.super["designs"], [{
            "slot": 127, "name": "Super Formers", "chassis_id": 0, "weapon_id": 18,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 1, "stored_cost": 3,
            "obsolete_for_player": False, "prototyped": True,
        }])

    def test_matched_placed_workers_and_actual_movement(self):
        for output, recipe, label in ((self.stock, 1, "Formers"), (self.super, 127, "Super Formers")):
            phases = self.phases(output)
            born = output["placement"]["unit"]
            self.assertEqual((born["runtime_id"], born["owner"], born["prototype_id"], born["prototype_name"],
                              born["home_base_id"], born["x"], born["y"], born["movement_spent"]),
                             (7, 1, recipe, label, 0, 19, 67, 0))
            self.assertEqual(phases["placed-at-home"]["world"]["units"][7], born)
            self.assertEqual(phases["placed-at-home"]["selection"], [1, 7])
            self.assertEqual(phases["moved-to-site"]["world"]["units"][7],
                             dict(born, x=20, y=68, movement_spent=3))
            self.assertEqual(phases["scout-held"]["world"]["units"][0]["order_code"], 2)
            ready = phases["ready-to-work"]
            self.assertEqual(ready["world"]["units"][7], dict(born, x=20, y=68))
            self.assertEqual(ready["selection"], [1, 7])
            items = self.elements(ready)
            self.assertEqual(items["tile-coordinates"]["label"], "(20,68)")
            self.assertEqual(items["home-base"]["label"], "GAIA'S LANDING")
            self.assertEqual(items["tile-terrain"]["label"], "FLAT & ARID")
            self.assertFalse(self.tile(ready, (20, 68))["farm"])
            self.assertEqual(self.tile(ready, (20, 68))["contour"], 64)
        stock = deepcopy(self.phases(self.stock)["ready-to-work"]["world"])
        stock["units"][7].update(prototype_id=127, prototype_name="Super Formers")
        self.assertEqual(self.phases(self.super)["ready-to-work"]["world"], stock)

    def test_original_farm_command_work_rate_and_completion(self):
        for output, duration, completion, raw_work in (
            (self.stock, 4, 2105, [2, 4, 6, 0]),
            (self.super, 2, 2103, [4, 0]),
        ):
            phases = self.phases(output)
            self.assertEqual(output["farm_menu_duration"], duration)
            self.assertEqual(output["farm_completed_mission_year"], completion)
            command = self.elements(phases["terraform-menu"])
            self.assertTrue(command["header-5"]["selected"])
            self.assertIn(f"({duration} TURN", command["terraform-row-0"]["label"])
            self.assertEqual(command["terraform-row-0"]["tone"], "light")
            self.assertEqual(command["terraform-row-0-shortcut"]["label"], "F")
            observations = [phases["farm-assigned"], *[
                phases[f"work-turn-{year}"] for year in range(2103, completion + 1)
            ]]
            self.assertEqual([point["world"]["units"][7]["work"] for point in observations], raw_work)
            self.assertEqual([point["world"]["units"][7]["order_code"] for point in observations],
                             [4] * (duration - 1) + [0])
            self.assertEqual([self.tile(point, (20, 68))["farm"] for point in observations],
                             [False] * (duration - 1) + [True])
            for index, point in enumerate(observations):
                actor = point["world"]["units"][7]
                self.assertEqual((actor["x"], actor["y"], actor["home_base_id"]), (20, 68, 0))
                self.assertEqual(self.elements(point)["tile-coordinates"]["label"], "(20,68)")
                if index + 1 < len(observations):
                    self.assertEqual(self.elements(point)["turns-to-go"]["label"], f"TURNS TO GO: {duration - index}")
                else:
                    self.assertEqual(self.elements(point)["farm-improvement"]["label"], "FARM")
            before, after = (self.tile(point, (20, 68)) for point in
                             (phases["farm-assigned"], observations[-1]))
            self.assertEqual(before["items"] ^ after["items"], 0x8000)

    def test_all_player_state_and_original_geometry(self):
        for output in (self.stock, self.super):
            for point in output["trace"]:
                self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
                self.assertEqual(len(point["world"]["bases"]), 7)
                self.assertEqual(point["editor"], {"active": False, "used": True})
            layouts = [point["locations"] for point in [*output["workshop"], *output["trace"]]]
            layouts.extend(value for key, value in output["placement"].items() if key != "unit" and value)
            for layout in layouts:
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                identities = {row["id"] for row in layout["elements"]}
                self.assertEqual(len(identities), len(layout["elements"]))
                for item in layout["elements"]:
                    x1, y1, x2, y2 = item["bounds"]
                    self.assertTrue(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], identities)


if __name__ == "__main__":
    unittest.main()
