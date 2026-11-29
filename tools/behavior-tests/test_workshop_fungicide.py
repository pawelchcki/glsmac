"""Check the original Fungicide Tanks and stock Xenofungus removal traces."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-fungicide-tanks"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopFungicideTanksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.stock, cls.fungicidal = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {row["id"]: row for row in point["locations"]["elements"]}

    @staticmethod
    def work_tile(point):
        return next(row for row in point["tiles"] if (row["x"], row["y"]) == (20, 68))

    def test_pinned_fixture_and_original_workshop_reuses_generated_recipe(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], prototype=65), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["Fossil"])
        for key in ("opening", "workshop", "designs"):
            self.assertEqual(self.stock[key], self.fungicidal[key])
        self.assertTrue(self.work_tile(self.stock["opening"])["items"] & 0x20)
        self.assertEqual(self.stock["opening"]["world"]["players"][0]["owned_tech_ids"], [6, 38])
        stages = {row["phase"]: row for row in self.fungicidal["workshop"]}
        for phase, active in (("open-ability-picker", False), ("focus-fungicide", True)):
            rows = self.elements(stages[phase])
            self.assertEqual(rows["option-1-label"]["label"], "FUNGICIDE TANKS: CLEAR FUNGUS AT DOUBLE SPEED")
            self.assertEqual(rows["option-1-cost"]["label"], "COST: 1")
            self.assertEqual(rows["option-1-label"]["bounds"], [218, 386, 544, 400])
            self.assertIs(rows["option-1"]["selected"], active)
        self.assertEqual((stages["select-stock-former"]["draft"]["slot"],
                          stages["select-stock-former"]["draft"]["weapon_id"],
                          stages["select-stock-former"]["draft"]["ability_flags"]), (1, 18, 0))
        self.assertEqual(stages["choose-fungicide"]["draft"]["ability_flags"], 8192)
        self.assertEqual(stages["apply-existing"]["draft"]["slot"], 65)
        self.assertEqual(stages["apply-existing"]["designs"], stages["open-workshop"]["designs"])
        self.assertEqual(self.fungicidal["designs"][1], {
            "slot": 65, "name": "Fungicidal Formers", "chassis_id": 0, "weapon_id": 18,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 8192, "stored_cost": 3,
            "obsolete_for_player": False, "prototyped": True,
        })

    def test_matched_original_home_and_movement_to_xenofungus(self):
        for output, recipe, name in ((self.stock, 1, "Formers"), (self.fungicidal, 65, "Fungicidal Formers")):
            points = self.phases(output)
            placed = output["placement"]["unit"]
            self.assertEqual((placed["runtime_id"], placed["owner"], placed["prototype_id"], placed["prototype_name"],
                              placed["home_base_id"], placed["x"], placed["y"], placed["movement_spent"]),
                             (7, 1, recipe, name, 0, 19, 67, 0))
            self.assertEqual(points["placed-at-home"]["world"]["units"][7], placed)
            self.assertEqual(points["moved-to-fungus"]["world"]["units"][7],
                             dict(placed, x=20, y=68, movement_spent=3))
            self.assertEqual(points["scout-held"]["world"]["units"][0]["order_code"], 2)
            ready = points["ready-to-work"]
            self.assertEqual(ready["world"]["units"][7], dict(placed, x=20, y=68))
            self.assertEqual(ready["selection"], [1, 7])
            self.assertEqual(self.elements(ready)["tile-coordinates"]["label"], "(20,68)")
            self.assertEqual(self.elements(ready)["xenofungus"]["label"], "XENOFUNGUS")
            self.assertEqual(self.work_tile(ready)["contour"], 64)
        control = deepcopy(self.phases(self.stock)["ready-to-work"]["world"])
        control["units"][7].update(prototype_id=65, prototype_name="Fungicidal Formers")
        self.assertEqual(self.phases(self.fungicidal)["ready-to-work"]["world"], control)

    def test_original_remove_fungus_and_cultivate_farm_quotes(self):
        for output, duration in ((self.stock, 6), (self.fungicidal, 3)):
            menu = self.phases(output)["terraform-menu"]
            self.assertEqual(output["quoted_duration"], duration)
            row = menu["remove_fungus"]
            self.assertEqual(row["label"], f"REMOVE FUNGUS ({duration} TURNS)")
            self.assertEqual(row["tone"], "light")
            self.assertEqual(row["bounds"], [140, 150, 450, 170])
            items = self.elements(menu)
            self.assertTrue(items["header-5"]["selected"])
            self.assertEqual(items[f"terraform-row-{row['row']}-shortcut"]["label"], "F")
            self.assertEqual(items["terraform-row-0"]["label"], "CULTIVATE FARM (4 TURNS)")

    def test_work_counter_and_original_xenofungus_mask_clear(self):
        for output, year, ticks in (
            (self.stock, 2107, [2, 4, 6, 8, 10, 0]), (self.fungicidal, 2104, [2, 4, 0]),
        ):
            self.assertEqual(output["cleared_mission_year"], year)
            phases = self.phases(output)
            points = [phases["removal-assigned"],
                      *(phases[f"work-turn-{current}"] for current in range(2103, year + 1))]
            self.assertEqual([point["world"]["units"][7]["work"] for point in points], ticks)
            self.assertEqual([point["world"]["units"][7]["order_code"] for point in points],
                             [14] * (len(ticks) - 1) + [0])
            self.assertEqual([point["fungus_at_site"] for point in points], [True] * (len(ticks) - 1) + [False])
            for index, point in enumerate(points):
                unit = point["world"]["units"][7]
                self.assertEqual((unit["x"], unit["y"], unit["home_base_id"], unit["movement_spent"]), (20, 68, 0, 3))
                items = self.elements(point)
                self.assertEqual(items["tile-coordinates"]["label"], "(20,68)")
                if index < len(points) - 1:
                    self.assertEqual(items["orders"]["label"], "REMOVE FUNGUS")
                    self.assertEqual(items["turns-to-go"]["label"], f"TURNS TO GO: {len(ticks) - index}")
                    self.assertEqual(items["xenofungus"]["label"], "XENOFUNGUS")
                else:
                    self.assertEqual(items["orders"]["label"], "NO ORDERS")
                    self.assertNotIn("xenofungus", items)
            self.assertEqual(self.work_tile(points[0])["items"] ^ self.work_tile(points[-1])["items"], 0x20)

    def test_original_layout_and_all_player_state(self):
        for output in (self.stock, self.fungicidal):
            for point in output["trace"]:
                self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
                self.assertEqual(point["editor"], {"active": False, "used": True})
            layouts = [row["locations"] for row in [*output["workshop"], *output["trace"]]]
            layouts.extend(value for key, value in output["placement"].items() if key != "unit" and value)
            for layout in layouts:
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                identities = {row["id"] for row in layout["elements"]}
                self.assertEqual(len(identities), len(layout["elements"]))
                for row in layout["elements"]:
                    x1, y1, x2, y2 = row["bounds"]
                    self.assertTrue(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768, row)
                    if row.get("parent") is not None:
                        self.assertIn(row["parent"], identities)


if __name__ == "__main__":
    unittest.main()
