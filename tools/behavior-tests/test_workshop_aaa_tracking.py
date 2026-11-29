"""Verify the original Workshop AAA Tracking paired aircraft encounter."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-aaa-tracking"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopAAATrackingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.plain, cls.aaa = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def points(output):
        return {row["phase"]: row for row in output["trace"]}

    @staticmethod
    def elements(point):
        return {row["id"]: row for row in point["locations"]["elements"]}

    def test_pinned_fixture_and_original_workshop_authoring(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(self.inputs[0]["defender_prototype"], 2)
        self.assertEqual(dict(self.inputs[0], defender_prototype=66), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["DocAir", "MilAlg"])
        for key in ("opening", "workshop", "designs", "placement", "odds_preferences"):
            self.assertEqual(self.plain[key], self.aaa[key])
        self.assertEqual(self.aaa["opening"]["world"]["players"][0]["owned_tech_ids"], [6, 17, 39])
        self.assertEqual([(row["slot"], row["name"], row["ability_flags"]) for row in self.aaa["designs"]],
                         [(64, "Gun Needlejet", 2), (65, "Gun Tactical", 32), (66, "AAA Scout Infantry", 256)])
        workshop = {point["action"]: point for point in self.aaa["workshop"]}
        for selected, phase in enumerate(("open-ability-picker", "focus-deep-radar",
                                           "focus-air-superiority", "focus-aaa")):
            items = self.elements(workshop[phase])
            rows = [items[f"option-{index}"] for index in range(4)]
            self.assertEqual([row["selected"] for row in rows], [i == selected for i in range(4)])
            self.assertEqual(rows[-1]["label"], "AAA TRACKING: X2 VS. AIR ATTACKS")
            self.assertEqual(items["option-3-cost"]["label"], "COST: 1")
            self.assertEqual(items["option-3-label"]["bounds"], [217, 405, 436, 419])
        self.assertEqual(workshop["choose-aaa"]["draft"]["ability_flags"], 256)
        for phase in ("open-workshop", "choose-aaa", "apply-design"):
            self.assertEqual(workshop[phase]["render"]["cost_minerals"], 8)
        self.assertEqual(self.aaa["designs"][-1], {
            "slot": 66, "name": "AAA Scout Infantry", "chassis_id": 0, "weapon_id": 0,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 256, "stored_cost": 1,
            "obsolete_for_player": False, "prototyped": True,
        })

    def test_scenario_placement_and_matched_encounter(self):
        placement = self.aaa["placement"]
        for state, yes in (("warning", False), ("warning_yes", True)):
            items = {row["id"]: row for row in placement[state]["elements"]}
            self.assertIs(items["editor-no"]["selected"], not yes)
            self.assertIs(items["editor-yes"]["selected"], yes)
        for state, selected in (("scrolled", False), ("focused", True)):
            items = {row["id"]: row for row in placement[state]["elements"]}
            self.assertTrue({"scroll-up", "scroll-thumb", "scroll-down"} <= items.keys())
            self.assertEqual(items["create-option-1"]["label"], "GUN NEEDLEJET")
            self.assertIs(items["create-option-1"]["selected"], selected)
        checked, = [row for row in self.aaa["odds_preferences"]["elements"]
                    if row["role"] == "checkbox" and row["label"] == "CONFIRM ODDS BEFORE ATTACKING."]
        self.assertTrue(checked["selected"])
        self.assertEqual(checked["bounds"], [418, 211, 436, 229])
        placed = placement["unit"]
        self.assertEqual((placed["runtime_id"], placed["prototype_id"], placed["owner"],
                          placed["home_base_id"], placed["x"], placed["y"], placed["movement_spent"]),
                         (7, 64, 1, 0, 19, 67, 0))
        plain, aaa = (self.points(output)["prepared"] for output in (self.plain, self.aaa))
        for row in (plain, aaa):
            self.assertEqual(row["selection"], [1, 7])
            self.assertEqual(row["relations"], [24, 24])
            self.assertEqual(self.elements(row)["fuel"]["label"], "FUEL: 20/20")
            self.assertEqual(row["world"]["units"][7], placed)
            tiles = {tuple(cell["tile_xy"]): cell for cell in row["tiles"]}
            self.assertEqual(tiles[19, 67]["occupant"], 1)
            self.assertEqual(tiles[20, 68]["occupant"], 2)
        self.assertEqual(plain["morale"], aaa["morale"])
        expected = deepcopy(plain["world"])
        self.assertEqual(expected["units"][1]["prototype_id"], 2)
        expected["units"][1].update(prototype_id=66, prototype_name="AAA Scout Infantry")
        self.assertEqual(aaa["world"], expected)

    def test_air_defense_modifier_and_proceed_selection(self):
        for output, ratio, defense, variant in ((self.plain, [14, 7], "0.87", False),
                                                  (self.aaa, [7, 7], "1.75", True)):
            points = self.points(output)
            self.assertEqual(points["spotted"]["world"], points["prepared"]["world"])
            for phase, selected in (("odds", 0), ("proceed-selected", 1)):
                row = points[phase]
                self.assertEqual((row["odds"], row["selected"]), (ratio, selected))
                self.assertEqual(row["battle_view"]["hud_mode"], 10)
                rects = row["battle_view"]["battle_rectangles"]
                self.assertEqual(rects["left-faction-panel"], [8, 60, 123, 248])
                self.assertEqual(rects["right-faction-panel"], [126, 60, 241, 248])
                self.assertEqual(row["world"]["units"][7]["movement_spent"], 3)
                items = self.elements(row)
                self.assertEqual(items["left-faction-label-0"]["label"], "GAIA'S")
                self.assertEqual(items["right-faction-label-0"]["label"], "HUMAN HIVE")
                self.assertEqual(items["attacker-strength"]["value"], "1.75")
                self.assertEqual(items["defender-strength"]["value"], defense)
                self.assertEqual("aaa-modifier" in items, variant)
                if variant:
                    self.assertIn("100%", items["aaa-modifier"]["label"])

    def test_real_attack_outcomes_and_preserved_world(self):
        for output in (self.plain, self.aaa):
            points = self.points(output)
            self.assertIn("ACHIEVED DISCIPLINED STATUS",
                          self.elements(points["promotion"])["line-2"]["label"])
            promotion_units = points["promotion"]["world"]["units"]
            self.assertEqual((promotion_units[1]["owner"], promotion_units[1]["damage"]), (2, 10))
            self.assertFalse(any(row["owner"] == 2 for row in points["milestone"]["world"]["units"]))
            self.assertEqual(self.elements(points["milestone"])["dialog-control"]["label"], "BACK")
            self.assertEqual(self.elements(points["gallery"])["dialog-control"]["label"], "CLOSE")
            result = points["resolved"]
            survivor, = [row for row in result["world"]["units"] if row["prototype_id"] == 64]
            self.assertEqual((survivor["runtime_id"], survivor["owner"], survivor["home_base_id"],
                              survivor["x"], survivor["y"], survivor["movement_spent"]), (6, 1, 0, 19, 67, 30))
            self.assertEqual(result["battle_view"]["hud_mode"], 0)
            self.assertEqual(result["selection"], [1, 0])
            self.assertEqual(result["morale"], [{"slot": 6, "value": 3}])
            self.assertFalse(any(row["owner"] == 2 for row in result["world"]["units"]))
            expected = deepcopy(points["prepared"]["world"])
            expected["units"].pop(1)
            for row in expected["units"]:
                if row["runtime_id"] > 1:
                    row["runtime_id"] -= 1
                if row["prototype_id"] == 64:
                    row.update(damage=survivor["damage"], movement_spent=30)
            self.assertEqual(result["world"], expected)
        self.assertEqual(self.points(self.plain)["resolved"]["world"]["units"][6]["damage"], 2)
        self.assertEqual(self.points(self.aaa)["resolved"]["world"]["units"][6]["damage"], 7)

    def test_all_player_state_and_measured_viewport_bounds(self):
        for output in (self.plain, self.aaa):
            for point in output["trace"]:
                self.assertEqual(point["world"]["turn"], 1)
                self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
                self.assertEqual(len(point["world"]["bases"]), 7)
                self.assertEqual(point["energy"], output["opening"]["energy"])
                self.assertEqual(point["editor"], {"active": False, "used": True})
            layouts = [point["locations"] for point in [*output["workshop"], *output["trace"]]]
            layouts.extend(output["placement"][key] for key in
                           ("warning", "warning_yes", "menu", "opening", "scrolled", "focused"))
            layouts.append(output["odds_preferences"])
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
