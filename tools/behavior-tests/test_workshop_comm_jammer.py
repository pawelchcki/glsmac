"""Check the original Comm Jammer two-chassis, two-defender observation."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-comm-jammer"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopCommJammerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.outputs = {(case["input"]["attacker_slot"], case["input"]["defender_prototype"]): outputs[case["id"]]
                       for case in suite["cases"]}
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def points(output):
        return {row["phase"]: row for row in output["trace"]}

    @staticmethod
    def elements(point):
        return {row["id"]: row for row in point["locations"]["elements"]}

    def test_matched_original_workshop_and_editor_setup(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(set(self.outputs), {(7, 2), (7, 65), (8, 2), (8, 65)})
        first_input = self.inputs[0]
        for config in self.inputs:
            self.assertEqual(dict(config, attacker_slot=7, defender_prototype=2), first_input)
        self.assertEqual(first_input["fixture"]["gaian_added_technologies"], ["Mobile", "Subat"])
        first = self.outputs[7, 2]
        self.assertEqual(first["opening"]["world"]["players"][0]["owned_tech_ids"], [5, 6, 12])
        for output in self.outputs.values():
            for field in ("opening", "workshop", "designs", "placement", "odds_preferences"):
                self.assertEqual(output[field], first[field])
        workshop = {point["action"]: point for point in first["workshop"]}
        self.assertEqual(workshop["open-workshop"]["draft"]["ability_flags"], 512)
        self.assertEqual(workshop["clear-draft"]["draft"]["ability_flags"], 0)
        self.assertEqual(workshop["choose-comm-jammer"]["draft"]["ability_flags"], 512)
        for phase, expected in (("reopen-ability-picker", False), ("focus-comm-jammer", True)):
            items = self.elements(workshop[phase])
            self.assertEqual(items["option-1-label"]["label"], "COMM JAMMER: +50% VS. FAST UNITS")
            self.assertEqual(items["option-1-label"]["bounds"], [218, 386, 458, 398])
            self.assertEqual(items["option-1-cost"]["label"], "COST: 1 (ATTACK/DEFENSE)")
            self.assertIs(items["option-1"]["selected"], expected)
        self.assertEqual(first["designs"], [
            {"slot": 64, "name": "Scout Rover", "chassis_id": 1, "weapon_id": 0, "armor_id": 0,
             "reactor_id": 1, "ability_flags": 0, "stored_cost": 2, "obsolete_for_player": False,
             "prototyped": True},
            {"slot": 65, "name": "ECM Scout Infantry", "chassis_id": 0, "weapon_id": 0, "armor_id": 0,
             "reactor_id": 1, "ability_flags": 512, "stored_cost": 1, "obsolete_for_player": False,
             "prototyped": True},
        ])
        for action, slot, prototype in zip(first["placement"]["actions"], (7, 8), (2, 64), strict=True):
            unit = action["unit"]
            self.assertEqual((unit["runtime_id"], unit["owner"], unit["prototype_id"], unit["home_base_id"],
                              unit["x"], unit["y"], unit["movement_spent"]), (slot, 1, prototype, 0, 19, 67, 0))

    def test_definition_changes_only_defense_against_fast_ground_attack(self):
        prepared_world = None
        for (slot, design), output in self.outputs.items():
            points = self.points(output)
            before, quote = (points[name] for name in ("prepared", "odds"))
            self.assertEqual(before["selection"], [1, slot])
            self.assertEqual(self.elements(before)["current-moves"]["label"], "MOVES:1" if slot == 7 else "MOVES:2")
            self.assertEqual(before["relations"], [24, 24])
            morale = {actor["slot"]: actor["value"] for actor in before["morale"]}
            self.assertEqual((morale[1], morale[7], morale[8]), (1, 2, 2))
            self.assertEqual(before["morale"], points["spotted"]["morale"])
            terrain = {tuple(cell["tile_xy"]): cell for cell in before["tiles"]}
            self.assertEqual((terrain[19, 67]["occupant"], terrain[20, 68]["occupant"]), (1, 2))
            self.assertEqual(before["world"], points["spotted"]["world"])
            comparison = deepcopy(before["world"])
            self.assertEqual(comparison["units"][1]["prototype_id"], design)
            comparison["units"][1].update(prototype_id=2, prototype_name="Scout Patrol")
            if prepared_world is None:
                prepared_world = comparison
            self.assertEqual(comparison, prepared_world)
            for phase, selected in (("odds", 0), ("proceed-selected", 1)):
                row = points[phase]
                self.assertEqual((row["odds"], row["selected"]), (quote["odds"], selected))
                self.assertEqual(row["battle_view"]["hud_mode"], 10)
                self.assertEqual(row["world"]["units"][slot]["movement_spent"], 3)
                items = self.elements(row)
                self.assertEqual(items["left-faction-label-0"]["label"], "GAIA'S")
                self.assertEqual(items["right-faction-label-0"]["label"], "HUMAN HIVE")
                self.assertEqual(items["attacker-strength"]["value"], "2.18" if slot == 8 else "1.75")
                self.assertEqual("mobile-modifier" in items, slot == 8)
                active = (slot, design) == (8, 65)
                self.assertEqual("jammer-modifier" in items, active)
                self.assertEqual(items["defender-strength"]["value"], "1.31" if active else "0.87")
                if active:
                    self.assertEqual(row["odds"], [5, 3])
                    self.assertIn("50%", items["jammer-modifier"]["label"])
        scout_quotes = [self.points(self.outputs[7, design])["odds"]["odds"] for design in (2, 65)]
        self.assertEqual(scout_quotes, [[14, 7], [14, 7]])
        self.assertEqual(self.points(self.outputs[8, 2])["odds"]["odds"], [5, 2])

    def test_actual_combat_and_original_world_guard(self):
        for (slot, design), output in self.outputs.items():
            points = self.points(output)
            self.assertIn("ACHIEVED DISCIPLINED STATUS", self.elements(points["promotion"])["line-2"]["label"])
            defeated = points["promotion"]["world"]["units"][1]
            self.assertEqual((defeated["owner"], defeated["prototype_id"], defeated["damage"]), (2, design, 10))
            self.assertFalse(any(row["owner"] == 2 for row in points["milestone"]["world"]["units"]))
            result = points["resolved"]
            self.assertEqual(result["battle_view"]["hud_mode"], 0)
            self.assertEqual(result["selection"], [1, 7] if (slot, design) == (8, 2) else [1, 0])
            self.assertFalse(any(row["owner"] == 2 for row in result["world"]["units"]))
            survivor = result["world"]["units"][slot - 1]
            self.assertEqual((survivor["runtime_id"], survivor["owner"], survivor["home_base_id"]), (slot - 1, 1, 0))
            morale = {actor["slot"]: actor["value"] for actor in result["morale"]}
            self.assertEqual(morale[slot - 1], 3)
            damage = 6 if (slot, design) == (8, 65) else 2
            self.assertEqual((survivor["x"], survivor["y"], survivor["damage"], survivor["movement_spent"]),
                             (19, 67, damage, 3))
            expected = deepcopy(points["prepared"]["world"])
            expected["units"].pop(1)
            for row in expected["units"]:
                prior = row["runtime_id"]
                if prior > 1:
                    row["runtime_id"] -= 1
                if prior == slot:
                    row.update({key: survivor[key] for key in ("x", "y", "damage", "movement_spent")})
            self.assertEqual(result["world"], expected)
            for row in output["trace"]:
                self.assertEqual([player["id"] for player in row["world"]["players"]], list(range(1, 8)))
                self.assertEqual(len(row["world"]["bases"]), 7)
                self.assertEqual(row["energy"], output["opening"]["energy"])
                self.assertEqual(row["editor"], {"active": False, "used": True})

    def test_measured_bounds_are_scoped_to_original_viewports(self):
        for output in self.outputs.values():
            layouts = [row["locations"] for row in [*output["trace"], *output["workshop"]]]
            placement = output["placement"]
            layouts.extend((placement["warning"], placement["warning_yes"], output["odds_preferences"]))
            for action in placement["actions"]:
                layouts.extend(action[key] for key in ("menu", "chooser", "scrolled", "focused") if action[key])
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
