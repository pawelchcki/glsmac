"""Verify the original Workshop Clean Reactor effect on first-city mineral support."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-clean-support"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopCleanSupportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.ordinary, cls.clean = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    def test_original_pin_and_workshop_commit(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], placed_prototypes=[2, 2, 64]), self.inputs[1])
        self.assertEqual(self.ordinary["opening"]["world"]["players"][0]["owned_tech_ids"], [6, 50])
        for field in ("opening", "workshop", "committed_design"):
            self.assertEqual(self.ordinary[field], self.clean[field])
        workshop = {row["action"]: row for row in self.clean["workshop"]}
        for phase in ("open-ability-picker", "focus-clean"):
            elements = {row["id"]: row for row in workshop[phase]["locations"]["elements"]}
            self.assertEqual(elements["option-1"]["label"], "CLEAN REACTOR: REQUIRES NO SUPPORT")
            self.assertEqual(elements["option-1-label"]["bounds"], [218, 386, 465, 400])
            self.assertEqual(elements["option-1-cost"]["label"], "COST: 2")
            self.assertIs(elements["option-1"]["selected"], phase == "focus-clean")
        self.assertEqual(workshop["open-workshop"]["render"]["cost_minerals"], 8)
        self.assertEqual(workshop["choose-clean"]["draft"]["ability_flags"], 65536)
        self.assertEqual(workshop["apply-design"]["render"]["cost_minerals"], 16)
        self.assertEqual(self.clean["committed_design"], {
            "slot": 64, "name": "Clean Scout Infantry", "chassis_id": 0, "weapon_id": 0,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 65536, "stored_cost": 2,
            "obsolete_for_player": False, "prototyped": True,
        })

    def test_actual_placements_and_home_base_preserve_all_player_world(self):
        self.assertEqual(self.ordinary["placement"][:2], self.clean["placement"][:2])
        for result, prototypes in ((self.ordinary, [2, 2, 2]), (self.clean, [2, 2, 64])):
            world = result["opening"]["world"]
            self.assertEqual(world["units"][0]["home_base_id"], -1)
            for offset, point in enumerate(result["placement"]):
                self.assertEqual(point["editor"], {"active": True, "used": True})
                self.assertEqual(point["world"]["units"][:-1], world["units"])
                unit = point["placed"]
                self.assertEqual((unit["runtime_id"], unit["owner"], unit["prototype_id"], unit["home_base_id"],
                                  unit["x"], unit["y"]), (7 + offset, 1, prototypes[offset], 0, 19, 67))
                focus, = [row for row in point["picker"]["elements"] if row.get("selected")]
                self.assertEqual(focus["label"], unit["prototype_name"].upper())
                world = point["world"]
            for city in result["city"]:
                self.assertEqual(city["world"], world)
                self.assertEqual(city["energy"], result["opening"]["energy"])
                self.assertEqual(city["editor"], {"active": False, "used": True})
                self.assertEqual([player["id"] for player in world["players"]], list(range(1, 8)))
                self.assertEqual(len(world["bases"]), 7)
                self.assertEqual(world["turn"], 1)
        world = deepcopy(self.ordinary["city"][-1]["world"])
        world["units"][-1].update(prototype_id=64, prototype_name="Clean Scout Infantry")
        self.assertEqual(world, self.clean["city"][-1]["world"])

    def test_original_clean_removes_one_paid_mineral_without_changing_intake_or_stock(self):
        for output, paid in ((self.ordinary, 1), (self.clean, 0)):
            self.assertEqual([row["phase"] for row in output["city"]], ["resource", "support"])
            for report in output["city"]:
                self.assertEqual(report["painted_minerals"], {"intake": 1, "consumption": paid, "surplus": 1 - paid})
                self.assertEqual(report["native_minerals"], {
                    "mineral_intake": 1, "mineral_intake_2": 1, "mineral_surplus": 1 - paid, "minerals_stored": 9,
                })
                items = {item["id"]: item for item in report["locations"]["elements"]}
                self.assertEqual(items["minerals-arithmetic"]["label"], f"001 - 00{paid}")
                self.assertEqual(items["minerals-arithmetic"]["bounds"], [456, 355, 507, 364])
                self.assertEqual(items["support-title"]["label"], "FORCES SUPPORTED")
                self.assertEqual([items[f"supported-{i}"]["bounds"] for i in range(1, 4)],
                                 [[828, 658, 841, 685], [890, 658, 903, 685], [952, 658, 965, 685]])
                self.assertEqual(items["support-tab"]["selected"], report["phase"] == "support")
                self.assertEqual("paid-support-badge" in items, bool(paid))
                if paid:
                    self.assertEqual(items["paid-support-badge"]["bounds"], [930, 687, 943, 699])

    def test_all_measured_controls_fit_the_painted_viewport(self):
        for result in (self.ordinary, self.clean):
            layouts = [point["locations"] for point in [*result["workshop"], *result["city"]]]
            layouts.extend(point[phase] for point in result["placement"] for phase in ("menu", "opening", "picker"))
            for layout in layouts:
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                elements = {item["id"]: item for item in layout["elements"]}
                self.assertEqual(len(elements), len(layout["elements"]))
                for row in elements.values():
                    x, y, right, bottom = row["bounds"]
                    self.assertTrue(0 <= x < right <= 1024 and 0 <= y < bottom <= 768, row)
                    if row.get("parent") is not None:
                        self.assertIn(row["parent"], elements)


if __name__ == "__main__":
    unittest.main()
