"""Check the original paired Blink Displacer and defended-base combat preview."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-blink-displacer"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopBlinkDisplacerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.stock, cls.blink = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(case):
        return {point["phase"]: point for point in case["trace"]}

    @staticmethod
    def elements(checkpoint):
        return {item["id"]: item for item in checkpoint["locations"]["elements"]}

    def test_pinned_fixture_and_same_original_workshop_authoring(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], attacker_design=64), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["Matter"])
        for key in ("opening", "workshop", "committed", "preferences"):
            self.assertEqual(self.stock[key], self.blink[key])
        points = {point["phase"]: point for point in self.blink["workshop"]}
        for phase, selected in (("open-ability-picker", False), ("focus-blink", True)):
            options = self.elements(points[phase])
            ability = options["option-1"]
            self.assertEqual(ability["label"], "BLINK DISPLACER: BYPASS BASE DEFENSES")
            self.assertEqual(ability["bounds"], [211, 384, 811, 400])
            self.assertIs(ability["selected"], selected)
        for phase in ("open-workshop", "choose-blink", "apply"):
            self.assertEqual(points[phase]["render"]["cost_minerals"], 8)
        self.assertEqual(points["open-workshop"]["draft"]["ability_flags"], 0)
        self.assertEqual(points["choose-blink"]["draft"]["ability_flags"], 131072)
        self.assertEqual(self.blink["committed"], {
            "ability_flags": 131072, "armor_id": 0, "chassis_id": 0, "name": "Blink Scout Infantry",
            "obsolete_for_player": False, "prototyped": True, "reactor_id": 1, "slot": 64,
            "stored_cost": 1, "weapon_id": 0,
        })
        checkbox, = [item for item in self.blink["preferences"]["elements"]
                     if item["role"] == "checkbox" and item["label"] == "CONFIRM ODDS BEFORE ATTACKING."]
        self.assertTrue(checkbox["selected"])

    def test_paired_conventional_combat_and_installed_perimeter(self):
        for output, ratio, strength, perimeter in ((self.stock, [15, 14], "1.75", True),
                                                    (self.blink, [15, 7], "0.87", False)):
            phases = self.phases(output)
            for checkpoint, focus in (("odds-open", 0), ("proceed-focused", 1), ("cancel-focused", 0)):
                state = phases[checkpoint]
                elements = self.elements(state)
                self.assertEqual(state["odds"], ratio)
                self.assertEqual(state["selected"], focus)
                self.assertEqual(state["facilities"]["1"], [1, 4])
                self.assertEqual(state["target_name"], "The Hive")
                self.assertEqual(state["combat_values"], {"attacker": {"power": "10", "strength": "1.87"},
                                                         "defender": {"power": "10", "strength": strength}})
                self.assertEqual(elements["attacker-line-642"]["label"], "INFANTRY VS. BASE")
                self.assertEqual(elements["attacker-line-656"]["label"], "+25%")
                modifiers = [item for item in elements.values() if item["label"] == "PERIMETER +100%"]
                self.assertEqual(len(modifiers), int(perimeter))
                if perimeter:
                    self.assertEqual(modifiers[0]["bounds"], [637, 632, 732, 641])
                self.assertEqual(elements["odds-quote"]["label"], f"{ratio[0]} TO {ratio[1]}")
                self.assertEqual(state["battle_view"]["hud_mode"], 10)
                rectangles = state["battle_view"]["battle_rectangles"]
                self.assertEqual(rectangles["defender-panel"], [514, 70, 759, 230])
                self.assertEqual(rectangles["left-faction-panel"], [8, 60, 123, 248])
                self.assertEqual(rectangles["right-faction-panel"], [126, 60, 241, 248])

    def test_forecast_cancel_restores_actor_and_faction_contact_closes(self):
        for output, prototype in ((self.stock, 2), (self.blink, 64)):
            phases = self.phases(output)
            staged, preview = phases["staged-approach"], phases["odds-open"]
            self.assertEqual(staged["world"]["units"][0]["prototype_id"], prototype)
            self.assertEqual([(row["owner"], row["x"], row["y"]) for row in staged["world"]["units"][:2]],
                             [(1, 1, 5), (2, 1, 3)])
            prepared = deepcopy(staged["world"])
            prepared["units"][0]["movement_spent"] = 3
            self.assertEqual(preview["world"], prepared)
            self.assertEqual(preview["world"], phases["cancel-focused"]["world"])
            self.assertEqual(preview["world"], phases["proceed-focused"]["world"])
            for name, selected in (("attack-cancelled-contact", 0), ("close-contact-focused", 1)):
                point = phases[name]
                elements = self.elements(point)
                self.assertEqual(point["world"], staged["world"])
                self.assertEqual(elements["contact-caption"]["label"], "COMMUNICATIONS OFFICER")
                self.assertIn("CHAIRMAN YANG OF THE HIVE", elements["contact-message"]["label"])
                self.assertTrue(elements[f"contact-choice-{selected}"]["selected"])
            returned = phases["return-to-approach"]
            self.assertEqual(returned["world"], staged["world"])
            self.assertEqual(returned["modal"], 0)
            self.assertEqual(returned["battle_view"]["camera"][1:3], [1, 5])
            elements = self.elements(returned)
            self.assertEqual((elements["moves"]["label"], elements["orders"]["label"]), ("MOVES: 1", "NO ORDERS"))
            self.assertEqual(elements["map-coordinates"]["label"], "(1,5)")
            self.assertEqual(elements["target-city-label"]["label"], "THE HIVE")

    def test_paired_all_player_state_and_sampled_tile_flags(self):
        stock, blink = self.phases(self.stock), self.phases(self.blink)
        self.assertEqual(list(stock), list(blink))
        participants = list(range(1, 8))
        for phase in stock:
            stock_point, blink_point = stock[phase], blink[phase]
            self.assertEqual([row["id"] for row in stock_point["world"]["players"]], participants)
            self.assertEqual([row["id"] for row in blink_point["world"]["players"]], participants)
            same_world = deepcopy(stock_point["world"])
            same_world["units"][0].update(prototype_id=64, prototype_name="Blink Scout Infantry")
            self.assertEqual(blink_point["world"], same_world)
            for key in ("facilities", "energy", "native_minerals", "relations", "morale"):
                self.assertEqual(stock_point[key], blink_point[key], (phase, key))
            tiles = deepcopy(stock_point["tiles"])
            if phase == "return-to-approach":
                approach, = [tile for tile in tiles if (tile["x"], tile["y"]) == (1, 5)]
                self.assertEqual(approach["items"], 4098)
                approach["items"] = 1052674
            self.assertEqual(tiles, blink_point["tiles"], phase)

    def test_all_measured_viewport_bounds_are_valid(self):
        for output in (self.stock, self.blink):
            layouts = [item["locations"] for item in output["trace"] + output["workshop"]]
            layouts.append(output["preferences"])
            for layout in layouts:
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                ids = {element["id"] for element in layout["elements"]}
                self.assertEqual(len(ids), len(layout["elements"]))
                for item in layout["elements"]:
                    x1, y1, x2, y2 = item["bounds"]
                    self.assertTrue(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], ids)


if __name__ == "__main__":
    unittest.main()
