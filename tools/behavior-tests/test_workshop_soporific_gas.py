"""Check paired original Soporific Gas combat and its Workshop authoring."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-soporific-gas"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
ABILITY = "SOPORIFIC GAS PODS: -2 ENEMY MORALE VS. NON-NATIVE"


class WorkshopSoporificGasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        cases = validate_observations(cls.record, suite)
        cls.stock, cls.gas = (cases[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def points(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {item["id"]: item for item in point["locations"]["elements"]}

    def test_original_authors_same_recipe_with_soporific_gas(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], attacker_prototype=65), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["Bioadap"])
        self.assertEqual(self.inputs[0]["fixture"]["defender_morale"], 2)
        for key in ("opening", "designs", "workshop", "preferences"):
            self.assertEqual(self.stock[key], self.gas[key])
        self.assertEqual([actor["value"] for actor in self.gas["opening"]["morale"]], [1, 1])
        laser, design = self.gas["designs"]
        self.assertEqual((laser["slot"], laser["name"]), (64, "R-Laser Squad"))
        self.assertEqual((design["slot"], design["name"], design["ability_flags"], design["stored_cost"]),
                         (65, "Gas Scout Infantry", 1 << 24, 1))
        self.assertTrue(design["prototyped"])
        self.assertFalse(design["obsolete_for_player"])
        steps = {point["phase"]: point for point in self.gas["workshop"]}
        original = steps["open-workshop"]["draft"]
        components = ("chassis_id", "weapon_id", "armor_id", "reactor_id")
        self.assertEqual(tuple(original[key] for key in components), (0, 0, 0, 1))
        self.assertEqual(tuple(design[key] for key in components), (0, 0, 0, 1))
        self.assertEqual((original["ability_flags"], steps["choose-soporific"]["draft"]["ability_flags"]), (0, 1 << 24))
        for phase in ("open-workshop", "choose-soporific", "apply"):
            self.assertEqual(steps[phase]["render"]["cost_minerals"], 8)
        for phase, chosen in (("open-ability-picker", 0), ("focus-soporific", 1)):
            options = [item for item in self.elements(steps[phase]).values() if item["role"] == "option"]
            self.assertEqual([item["label"] for item in options], ["NO SPECIAL ABILITY", ABILITY])
            self.assertEqual([item["row"] for item in options if item["selected"]], [chosen])
            self.assertEqual(options[1]["bounds"], [211, 384, 811, 400])
        self.assertTrue(any(item["label"] == "CONFIRM ODDS BEFORE ATTACKING." and item.get("selected")
                            for item in self.gas["preferences"]["elements"]))

    def test_original_odds_show_gas_reducing_defensive_strength(self):
        for output, odds, morale, defense in (
            (self.stock, [3, 2], "DISCIPLINED: +0%", "1.00"),
            (self.gas, [12, 7], "DISCIPLINED: -12%", "0.87"),
        ):
            frames = self.points(output)
            prepared = deepcopy(frames["prepared"]["world"])
            prepared["units"][0]["movement_spent"] = 3
            for phase, focus in (("odds-open", 0), ("proceed-focused", 1)):
                point = frames[phase]
                self.assertEqual((point["odds"], point["selected"]), (odds, focus))
                self.assertEqual(point["world"], prepared)
                self.assertEqual(point["morale"], [{"slot": 0, "value": 1}, {"slot": 1, "value": 2}])
                self.assertEqual((point["battle_view"]["hud_mode"], point["modal"], point["selection"]),
                                 (10, 1, [1, 0]))
                self.assertEqual(point["combat_values"], {
                    "attacker": {"strength": "1.50", "power": "10", "morale": "VERY GREEN (+): -25%"},
                    "defender": {"strength": defense, "power": "10", "morale": morale},
                })
                items = self.elements(point)
                self.assertEqual(items["odds-quote"]["label"], f"{odds[0]} TO {odds[1]}")
                self.assertEqual(items["defender-morale"]["label"], morale)
                self.assertEqual(items["defender-strength"]["label"], f"STRENGTH: {defense}")
                self.assertEqual(items["right-faction-label-0"]["label"], "HUMAN HIVE")
                self.assertEqual(items["defender-name-0"]["label"], "HIVE SCOUT PATROL")
                self.assertEqual([items[f"row-{index}"]["selected"] for index in range(2)],
                                 [focus == 0, focus == 1])
                self.assertEqual(items["row-1"]["bounds"], [183, 442, 838, 462])

    def test_original_confirms_and_applies_seeded_battle_in_both_branches(self):
        for output, prototype, name in ((self.stock, 2, "Scout Patrol"), (self.gas, 65, "Gas Scout Infantry")):
            frames = self.points(output)
            self.assertEqual(list(frames), [
                "prepared", "spotted", "odds-open", "proceed-focused", "promotion", "milestone", "gallery", "resolved",
            ])
            prepared = frames["prepared"]
            self.assertEqual(prepared["world"], frames["spotted"]["world"])
            self.assertEqual(prepared["morale"], [{"slot": 0, "value": 1}, {"slot": 1, "value": 2}])
            units = prepared["world"]["units"]
            self.assertEqual([(unit["owner"], unit["prototype_id"], unit["x"], unit["y"]) for unit in units[:2]],
                             [(1, prototype, 19, 67), (2, 2, 20, 68)])
            self.assertIn("HIVE SCOUT PATROL UNIT SPOTTED", self.elements(frames["spotted"])["spotted"]["label"])

            promoted = frames["promotion"]
            after = deepcopy(frames["proceed-focused"]["world"])
            after["units"][0]["damage"] = 1
            after["units"][1]["damage"] = 10
            self.assertEqual(promoted["world"], after)
            self.assertEqual(promoted["morale"], [{"slot": 0, "value": 2}, {"slot": 1, "value": 2}])
            items = self.elements(promoted)
            self.assertIn(name.upper(), items["report-1"]["label"])
            self.assertEqual(items["report-2"]["label"], "ACHIEVED GREEN STATUS.")
            self.assertEqual(items["defender-damage-on-map"]["bounds"], [75, 698, 106, 707])
            self.assertEqual([items[f"defender-{field}-on-map"]["label"] for field in ("rank", "damage", "tile")],
                             ["DISCIPLINED", "100%", "(20,68)"])

            after["units"].pop(1)
            for unit in after["units"][1:]:
                unit["runtime_id"] -= 1
            for phase in ("milestone", "gallery", "resolved"):
                self.assertEqual(frames[phase]["world"], after)
                self.assertEqual(frames[phase]["morale"], [{"slot": 0, "value": 2}])
            self.assertIn("FIRST PLANETARY BATTLE",
                          " ".join(item["label"] for item in self.elements(frames["milestone"]).values()))
            self.assertEqual(frames["resolved"]["selection"], [0, -1])
            self.assertEqual(self.elements(frames["resolved"])["tile-coordinates"]["label"], "(20,68)")

    def test_all_players_match_across_branches_except_attacker_identity(self):
        stock, gas = self.points(self.stock), self.points(self.gas)
        for phase, original in stock.items():
            paired = deepcopy(original["world"])
            paired["units"][0].update(prototype_id=65, prototype_name="Gas Scout Infantry")
            self.assertEqual(gas[phase]["world"], paired, phase)
            self.assertEqual([player["id"] for player in paired["players"]], list(range(1, 8)))
            for key in ("energy", "relations", "native_minerals", "morale", "tiles"):
                self.assertEqual(original[key], gas[phase][key], (phase, key))

    def test_original_layouts_use_measured_viewport_bounds(self):
        for output in (self.stock, self.gas):
            layouts = [point["locations"] for point in output["workshop"] + output["trace"]]
            for layout in layouts + [output["preferences"]]:
                self.assertEqual((layout["space"], layout["size"]), ("viewport-pixels-top-left", [1024, 768]))
                ids = {item["id"] for item in layout["elements"]}
                self.assertEqual(len(ids), len(layout["elements"]))
                for item in layout["elements"]:
                    left, top, right, bottom = item["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], ids)
        items = self.elements(self.points(self.gas)["odds-open"])
        self.assertEqual(items["defender-morale"]["parent"], "defender")
        self.assertEqual(items["defender-strength"]["parent"], "defender")
        self.assertEqual(items["defender-morale"]["bounds"], [637, 618, 733, 628])
        self.assertEqual(items["defender-strength"]["bounds"], [637, 628, 711, 642])


if __name__ == "__main__":
    unittest.main()
