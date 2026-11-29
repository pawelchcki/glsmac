"""Validate original High Morale production and the first infantry encounter."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-high-morale"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopHighMoraleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.stock, cls.trained = (outputs[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {row["phase"]: row for row in output["trace"]}

    @staticmethod
    def elements(point):
        return {row["id"]: row for row in point["locations"]["elements"]}

    @staticmethod
    def morale(point, slot):
        return {row["slot"]: row["value"] for row in point["morale"]}[slot]

    def test_pinned_fixture_and_original_high_morale_recipe(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], production_prototype=64), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["Integ"])
        for field in ("opening", "workshop", "designs", "odds_preferences"):
            self.assertEqual(self.stock[field], self.trained[field])
        workshop = {row["phase"]: row for row in self.trained["workshop"]}
        for phase, active in (("open-ability-picker", False), ("focus-high-morale", True)):
            items = self.elements(workshop[phase])
            self.assertEqual(items["option-1-label"]["label"], "HIGH MORALE: GAINS MORALE UPGRADE")
            self.assertEqual(items["option-1-label"]["bounds"], [218, 376, 462, 390])
            self.assertEqual(items["option-1-cost"]["label"], "COST: 1")
            self.assertIs(items["option-1"]["selected"], active)
        self.assertEqual(workshop["choose-high-morale"]["draft"]["ability_flags"], 16384)
        self.assertEqual(self.trained["designs"], [{
            "slot": 64, "name": "Trained Scout Infantry", "chassis_id": 0, "weapon_id": 0,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 16384, "stored_cost": 1,
            "obsolete_for_player": False, "prototyped": True,
        }])

    def test_matched_city_production_and_natural_birth(self):
        for output, recipe, name, column in ((self.stock, 2, "Scout Patrol", 1),
                                             (self.trained, 64, "Trained Scout Infantry", 0)):
            phases = self.phases(output)
            initial = phases["open-production-picker"]["picker"]
            self.assertEqual(initial["selected_index"], 3)
            self.assertEqual([(item["native_id"], item["label"]) for item in initial["options"][:2]],
                             [(64, "Trained Scout Infantry"), (2, "Scout Patrol")])
            self.assertEqual(phases["highlight-production"]["picker"]["selected_index"], column)
            self.assertTrue(self.elements(phases["highlight-production"])[f"option-{column}"]["selected"])
            self.assertEqual(self.elements(phases["open-base"])["turn-estimate"]["label"], "TURNS: 7")
            self.assertEqual(self.elements(phases["confirm-production"])["turn-estimate"]["label"], "TURNS: 0")
            confirmed = phases["confirm-production"]
            self.assertEqual(confirmed["queue"], {"size": 0, "current": recipe, "waiting": []})
            before, birth = (phases[phase] for phase in ("ready-for-build", "birth"))
            self.assertEqual((before["city"]["raw_minerals"], birth["city"]["raw_minerals"]), (9, 1))
            self.assertEqual((before["world"]["turn"], birth["world"]["turn"]), (1, 2))
            self.assertEqual(len(birth["world"]["units"]), len(before["world"]["units"]) + 1)
            born = birth["world"]["units"][7]
            self.assertEqual((born["runtime_id"], born["owner"], born["prototype_id"], born["prototype_name"],
                              born["home_base_id"], born["x"], born["y"], born["damage"], born["movement_spent"]),
                             (7, 1, recipe, name, 0, 19, 67, 0, 0))
            items = self.elements(birth)
            self.assertIn("BUILDS " + name.upper(), items["production-notice"]["label"])
            self.assertEqual(items["home-base"]["label"], "GAIA'S LANDING")
            self.assertEqual(items["tile-coordinates"]["label"], "(19,67)")
            self.assertEqual(items["unit-morale"]["label"], "GREEN" if recipe == 64 else "VERY GREEN (+)")
            self.assertEqual(self.morale(birth, 7), 2 if recipe == 64 else 1)
            self.assertEqual(birth["selection"], [1, 7])

        stock_world = deepcopy(self.phases(self.stock)["birth"]["world"])
        stock_world["bases"][0]["project_id"] = 64
        stock_world["units"][7].update(prototype_id=64, prototype_name="Trained Scout Infantry")
        self.assertEqual(self.phases(self.trained)["birth"]["world"], stock_world)

    def test_matched_original_first_engagement_and_true_outcome(self):
        for output, odds, attack, penalty, rank, rank_name, damage in (
            (self.stock, [12, 7], "1.50", "VERY GREEN (+): -25%", 2, "GREEN", 1),
            (self.trained, [14, 7], "1.75", "GREEN: -12%", 3, "DISCIPLINED", 2),
        ):
            phases = self.phases(output)
            birth, prepared = phases["birth"], phases["prepared"]
            expected = deepcopy(birth["world"])
            enemy = expected["units"][1]
            self.assertEqual((enemy["owner"], enemy["prototype_id"], enemy["x"], enemy["y"],
                              enemy["movement_spent"]), (2, 2, 3, 3, 3))
            enemy.update(x=20, y=68)
            self.assertEqual(prepared["world"], expected)
            self.assertEqual(prepared["relations"], [24, 24])
            self.assertEqual(phases["spotted"]["world"], expected)
            quote = phases["odds"]
            self.assertEqual(quote["odds"], odds)
            for phase, selected in (("odds", 0), ("proceed-selected", 1)):
                point = phases[phase]
                self.assertEqual((point["odds"], point["selected"]), (quote["odds"], selected))
                self.assertEqual(point["world"]["units"][7]["movement_spent"], 3)
                self.assertEqual(point["battle_view"]["hud_mode"], 10)
                items = self.elements(point)
                self.assertEqual(items["attacker-strength"]["value"], attack)
                self.assertEqual(items["attacker-morale"]["label"], penalty)
                self.assertEqual(items["defender-strength"]["value"], "0.87")
            self.assertEqual(phases["promotion"]["world"]["units"][1]["damage"], 10)
            notice = " ".join(item["label"] for item in self.elements(phases["promotion"]).values()
                              if item["id"].startswith("line-"))
            self.assertIn(f"ACHIEVED {rank_name} STATUS", notice)
            self.assertEqual(self.elements(phases["milestone"])["dialog-control"]["label"], "BACK")
            self.assertEqual(self.elements(phases["gallery"])["dialog-control"]["label"], "CLOSE")
            settled = phases["resolved"]
            self.assertEqual(settled["selection"], [0, -1])
            self.assertFalse(any(row["owner"] == 2 for row in settled["world"]["units"]))
            unit = settled["world"]["units"][6]
            self.assertEqual((unit["runtime_id"], unit["owner"], unit["home_base_id"], unit["x"], unit["y"],
                              unit["movement_spent"]), (6, 1, 0, 19, 67, 3))
            self.assertEqual(unit["damage"], damage)
            self.assertEqual(self.morale(settled, 6), rank)
            for after in output["trace"][6:]:
                self.assertEqual(after["energy"], birth["energy"])
                self.assertEqual(after["queue"], birth["queue"])

    def test_original_all_player_state_and_measured_geometry(self):
        for output in (self.stock, self.trained):
            for point in output["trace"]:
                self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))
                self.assertEqual(len(point["world"]["bases"]), 7)
                self.assertEqual(point["editor"], {"active": False, "used": False})
            layouts = [row["locations"] for row in [*output["trace"], *output["workshop"]]]
            layouts.append(output["odds_preferences"])
            for layout in layouts:
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                names = {row["id"] for row in layout["elements"]}
                self.assertEqual(len(names), len(layout["elements"]))
                for item in layout["elements"]:
                    x1, y1, x2, y2 = item["bounds"]
                    self.assertTrue(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], names)


if __name__ == "__main__":
    unittest.main()
