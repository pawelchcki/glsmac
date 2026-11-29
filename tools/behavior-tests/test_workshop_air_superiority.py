"""Verify the original Workshop Air Superiority targeting and battle cases."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-air-superiority"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopAirSuperiorityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.plain, cls.tactical = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def points(output):
        return {row["phase"]: row for row in output["trace"]}

    @staticmethod
    def elements(point):
        return {row["id"]: row for row in point["locations"]["elements"]}

    def test_pinned_fixture_and_real_workshop_commitment(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], attacker_prototype=65), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["DocAir"])
        for field in ("opening", "workshop", "designs", "odds_preferences"):
            self.assertEqual(self.plain[field], self.tactical[field])
        points = {row["phase"]: row for row in self.tactical["workshop"]}
        self.assertEqual(points["select-gun-needlejet"]["draft"]["slot"], 64)
        self.assertEqual(points["select-gun-needlejet"]["draft"]["ability_flags"], 0)
        self.assertEqual(points["select-gun-needlejet"]["render"]["cost_minerals"], 16)
        for phase, selected in (("open-ability-picker", False), ("focus-air-superiority", True)):
            options = self.elements(points[phase])
            self.assertEqual(options["option-1-label"]["label"], "AIR SUPERIORITY: ATTACKS AIR UNITS")
            self.assertEqual(options["option-1-label"]["bounds"], [217, 386, 434, 400])
            self.assertEqual(options["option-1-cost"]["label"], "COST: 1")
            self.assertIs(options["option-1"]["selected"], selected)
        self.assertEqual(points["choose-air-superiority"]["draft"]["ability_flags"], 32)
        self.assertEqual(points["apply-design"]["render"]["cost_minerals"], 24)
        self.assertEqual(self.tactical["designs"], [
            {"slot": 64, "name": "Gun Needlejet", "chassis_id": 5, "weapon_id": 0, "armor_id": 0,
             "reactor_id": 1, "ability_flags": 0, "stored_cost": 2, "obsolete_for_player": False,
             "prototyped": True},
            {"slot": 65, "name": "Gun Tactical", "chassis_id": 5, "weapon_id": 0, "armor_id": 0,
             "reactor_id": 1, "ability_flags": 32, "stored_cost": 3, "obsolete_for_player": False,
             "prototyped": True},
        ])

    def test_matched_encounter_and_measured_range_of_movement(self):
        base = self.points(self.plain)["prepared"]
        tactical = self.points(self.tactical)["prepared"]
        for output, prepared, aircraft, speed, fuel in ((self.plain, base, 64, "10", "20/20"),
                                                        (self.tactical, tactical, 65, "8", "16/16")):
            placed = output["placement"]["unit"]
            self.assertEqual(placed, prepared["world"]["units"][7])
            self.assertEqual((placed["runtime_id"], placed["owner"], placed["prototype_id"], placed["home_base_id"],
                              placed["x"], placed["y"], placed["movement_spent"]), (7, 1, aircraft, 0, 19, 67, 0))
            self.assertEqual(prepared["selection"], [1, 7])
            self.assertEqual(prepared["relations"], [24, 24])
            self.assertEqual(prepared["morale"], [{"slot": 1, "value": 1}, {"slot": 7, "value": 2}])
            self.assertEqual(self.elements(prepared)["current-moves"]["label"], "MOVES:" + speed)
            self.assertEqual(self.elements(prepared)["fuel"]["label"], "FUEL: " + fuel)
            self.assertEqual(self.points(output)["spotted"]["world"], prepared["world"])
            enemy = prepared["world"]["units"][1]
            self.assertEqual((enemy["owner"], enemy["prototype_id"], enemy["home_base_id"], enemy["x"], enemy["y"]),
                             (2, 64, -1, 20, 68))
            tiles = {tuple(row["tile_xy"]): row for row in prepared["tiles"]}
            self.assertEqual((tiles[19, 67]["occupant"], tiles[20, 68]["occupant"]), (1, 2))
        comparison = deepcopy(base["world"])
        comparison["units"][7].update(prototype_id=65, prototype_name="Gun Tactical")
        self.assertEqual(tactical["world"], comparison)

    def test_ordinary_refusal_and_unchanged_aircraft(self):
        points = self.points(self.plain)
        before, refused, cleared = (points[name] for name in ("prepared", "refused", "refusal-cleared"))
        response = self.elements(refused)["refusal"]
        self.assertIn("MAY NOT ATTACK AIR UNITS IN FLIGHT", response["label"])
        self.assertIn("AIR SUPERIORITY", response["label"])
        self.assertEqual(response["bounds"], [306, 528, 714, 539])
        for point in (refused, cleared):
            self.assertEqual(point["world"], before["world"])
            self.assertEqual(point["selection"], [1, 7])
            self.assertEqual(point["battle_view"]["hud_mode"], 0)
        self.assertNotIn("refusal", self.elements(cleared))

    def test_tactical_outcome_and_real_modal_focus(self):
        points = self.points(self.tactical)
        for phase, active in (("odds", 0), ("proceed-selected", 1)):
            point = points[phase]
            items = self.elements(point)
            self.assertEqual((point["odds"], point["selected"]), ([28, 7], active))
            self.assertEqual(point["world"]["units"][7]["movement_spent"], 3)
            self.assertEqual(point["battle_view"]["hud_mode"], 10)
            self.assertEqual(point["battle_view"]["battle_rectangles"]["left-faction-panel"], [8, 60, 123, 248])
            self.assertEqual(items["left-faction-label-0"]["label"], "GAIA'S")
            self.assertEqual(items["right-faction-label-0"]["label"], "HUMAN HIVE")
            self.assertEqual(items["attacker-strength"]["value"], "3.50")
            self.assertEqual(items["defender-strength"]["value"], "0.87")
            self.assertIn("100%", items["air-to-air-modifier"]["label"])
        self.assertIn("ACHIEVED DISCIPLINED STATUS", self.elements(points["promotion"])["line-2"]["label"])
        self.assertEqual(points["promotion"]["world"]["units"][1]["damage"], 10)
        self.assertEqual(self.elements(points["milestone"])["dialog-control"]["label"], "BACK")
        self.assertEqual(self.elements(points["gallery"])["dialog-control"]["label"], "CLOSE")
        result = points["resolved"]
        self.assertEqual(result["selection"], [1, 0])
        self.assertEqual(result["morale"], [{"slot": 6, "value": 3}])
        expected = deepcopy(points["prepared"]["world"])
        expected["units"].pop(1)
        for row in expected["units"]:
            if row["runtime_id"] > 1:
                row["runtime_id"] -= 1
            if row["runtime_id"] == 6:
                row.update(damage=2, movement_spent=24)
        self.assertEqual(result["world"], expected)

    def test_all_player_guard_and_original_painted_element_bounds(self):
        for output in (self.plain, self.tactical):
            for point in output["trace"]:
                self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
                self.assertEqual(len(point["world"]["bases"]), 7)
                self.assertEqual(point["world"]["turn"], 1)
                self.assertEqual(point["energy"], output["opening"]["energy"])
                self.assertEqual(point["editor"], {"active": False, "used": True})
            layouts = [row["locations"] for row in [*output["trace"], *output["workshop"]]]
            layouts.extend(output["placement"][key] for key in
                           ("warning", "warning_yes", "menu", "opening", "scrolled", "focused"))
            layouts.append(output["odds_preferences"])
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
