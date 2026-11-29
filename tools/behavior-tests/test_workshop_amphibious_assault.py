"""Verify original Amphibious Pods behavior against a matched Scout cargo control."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-amphibious-assault"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopAmphibiousAssaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.plain, cls.amphibious = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def trace(output):
        return {row["phase"]: row for row in output["trace"]}

    @staticmethod
    def elements(point):
        return {row["id"]: row for row in point["locations"]["elements"]}

    def test_original_pinned_workshop_authoring(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], cargo_prototype=68), self.inputs[1])
        self.assertEqual(self.plain["opening"]["world"]["players"][0]["owned_tech_ids"], [6, 35, 36])
        for field in ("opening", "coast", "workshop", "committed_design"):
            self.assertEqual(self.plain[field], self.amphibious[field])
        trace = {point["action"]: point for point in self.amphibious["workshop"]}
        for phase in ("open-ability-picker", "focus-amphibious"):
            items = self.elements(trace[phase])
            self.assertEqual(items["option-1"]["label"], "AMPHIBIOUS PODS: ATTACKS FROM SHIP")
            self.assertEqual(items["option-1-label"]["bounds"], [217, 386, 467, 400])
            self.assertEqual(items["option-1-cost"]["label"], "COST: 1")
            self.assertIs(items["option-1"]["selected"], phase == "focus-amphibious")
        self.assertEqual(trace["apply-design"]["render"]["cost_minerals"], 8)
        self.assertEqual(self.amphibious["committed_design"], {
            "slot": 68, "name": "Scout Infantry", "chassis_id": 0, "weapon_id": 0,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 8, "stored_cost": 1,
            "obsolete_for_player": False, "prototyped": True,
        })

    def test_original_placement_board_launch_and_unload_both_branches(self):
        self.assertEqual(self.plain["placement"][0], self.amphibious["placement"][0])
        for output, design in ((self.plain, 2), (self.amphibious, 68)):
            ship, passenger = [row["actor"] for row in output["placement"]]
            self.assertEqual((ship["runtime_id"], ship["prototype_id"], ship["x"], ship["y"],
                              ship["home_base_id"]), (7, 3, 19, 67, 0))
            self.assertEqual((passenger["runtime_id"], passenger["prototype_id"], passenger["x"], passenger["y"],
                              passenger["home_base_id"]), (8, design, 19, 67, 0))
            points = self.trace(output)
            for phase, expected_id, label in (
                ("board-command", "command-board", "SENTRY/BOARD TRANSPORT"),
                ("unload-command", "command-unload", "UNLOAD TRANSPORT"),
            ):
                items = self.elements(points[phase])
                self.assertTrue(items["action-header"]["selected"])
                self.assertEqual(items[expected_id]["label"], label)
            for phase in ("boarded", "launched"):
                self.assertEqual(self.elements(points[phase])["civil-cargo"]["label"], "CARGO: 1/2")
                self.assertEqual(points[phase]["actor_fields"]["8"]["boarding_word"], 7)
                self.assertEqual(points[phase]["world"]["units"][8]["order_code"], 1)
            ready = points["unload-selected"]
            self.assertEqual(ready["selection"], [1, 8])
            self.assertEqual(ready["actor_fields"]["8"]["boarding_word"], 7)
            self.assertEqual((ready["world"]["units"][8]["x"], ready["world"]["units"][8]["y"],
                              ready["world"]["units"][8]["order_code"], ready["world"]["units"][8]["movement_spent"]),
                             (20, 66, 0, 0))
            self.assertEqual(ready["world"]["units"][7]["movement_spent"], 3)
            prepared = points["prepared"]
            expected = deepcopy(ready["world"])
            expected["units"][1].update(x=19, y=65)
            self.assertEqual(prepared["world"], expected)
            self.assertEqual(prepared["relations"], [24, 24])
            water = next(row for row in prepared["encounter_tiles"] if row["tile_xy"] == [20, 66])
            land = next(row for row in prepared["encounter_tiles"] if row["tile_xy"] == [19, 65])
            self.assertEqual((water["contour"], water["occupant"], land["contour"], land["occupant"]),
                             (50, 1, 64, 2))
        first = deepcopy(self.trace(self.plain)["prepared"]["world"])
        first["units"][8].update(prototype_id=68, prototype_name="Scout Infantry")
        self.assertEqual(first, self.trace(self.amphibious)["prepared"]["world"])

    def test_original_plain_refusal_and_genuine_amphibious_commitment(self):
        plain, actual = self.trace(self.plain), self.trace(self.amphibious)
        refusal = self.elements(plain["refused"])
        self.assertIn('"AMPHIBIOUS PODS" ABILITY MAY ATTACK FROM THE SEA.', refusal["refusal"]["label"])
        self.assertEqual(refusal["refusal"]["bounds"], [311, 528, 708, 539])
        self.assertEqual(plain["refused"]["world"], plain["prepared"]["world"])
        self.assertEqual(plain["refused"]["modal"], 0)
        self.assertEqual(plain["refused"]["actor_fields"], plain["prepared"]["actor_fields"])
        self.assertEqual(plain["refusal-cleared"]["world"], plain["prepared"]["world"])
        self.assertNotIn("refusal", self.elements(plain["refusal-cleared"]))
        for phase, selected in (("odds", 0), ("proceed-selected", 1)):
            state = actual[phase]
            self.assertEqual((state["odds"], state["selected"]), ([14, 7], selected))
            self.assertEqual(state["battle_view"]["hud_mode"], 10)
            self.assertEqual(state["world"]["units"][8]["movement_spent"], 3)
            labels = {row["label"] for row in self.elements(state).values()}
            self.assertTrue({"SCOUT INFANTRY", "HIVE SCOUT PATROL", "STRENGTH: 1.75", "STRENGTH: 0.87"} <= labels)
        promotion = self.elements(actual["promotion"])
        self.assertIn("ACHIEVED DISCIPLINED STATUS", promotion["line-2"]["label"])
        self.assertEqual(self.elements(actual["milestone"])["dialog-control"]["label"], "BACK")
        self.assertEqual(self.elements(actual["gallery"])["dialog-control"]["label"], "CLOSE")
        settled = actual["resolved"]
        self.assertFalse(any(unit["owner"] == 2 for unit in settled["world"]["units"]))
        self.assertEqual(settled["selection"], [1, 6])
        survivor, = [unit for unit in settled["world"]["units"] if unit["prototype_id"] == 68]
        self.assertEqual((survivor["runtime_id"], survivor["x"], survivor["y"], survivor["damage"],
                          survivor["order_code"], survivor["movement_spent"], survivor["home_base_id"]),
                         (7, 20, 66, 2, 1, 3, 0))
        self.assertEqual(settled["actor_fields"]["7"]["boarding_word"], 6)
        self.assertEqual(self.elements(settled)["civil-cargo"]["label"], "CARGO: 1/2")

    def test_all_player_and_viewport_records(self):
        for output in (self.plain, self.amphibious):
            for point in output["trace"]:
                self.assertEqual(point["world"]["turn"], 1)
                self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
                self.assertEqual(len(point["world"]["bases"]), 7)
                self.assertEqual(point["energy"], output["opening"]["energy"])
                self.assertEqual(point["editor"], {"active": False, "used": True})
            layouts = [point["locations"] for point in [*output["workshop"], *output["trace"]]]
            layouts.extend(point[view] for point in output["placement"] for view in ("menu", "opening", "picker"))
            for layout in layouts:
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                elements = {row["id"]: row for row in layout["elements"]}
                self.assertEqual(len(elements), len(layout["elements"]))
                for row in elements.values():
                    x1, y1, x2, y2 = row["bounds"]
                    self.assertTrue(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768, row)
                    if row.get("parent") is not None:
                        self.assertIn(row["parent"], elements)


if __name__ == "__main__":
    unittest.main()
