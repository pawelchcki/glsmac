"""Verify original Nerve Gas Pods authoring and the matched call-off boundary."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-nerve-gas"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
ABILITY_LABEL = "NERVE GAS PODS: CAN +50% OFFENSE (ATROCITY)"
COMPONENTS = ("chassis_id", "weapon_id", "armor_id", "reactor_id")


class WorkshopNerveGasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        indexed = validate_observations(cls.record, suite)
        cls.stock, cls.conventional, cls.armed = (indexed[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def checkpoints(branch):
        return {row["phase"]: row for row in branch["trace"]}

    @staticmethod
    def elements(row):
        return {item["id"]: item for item in row["locations"]["elements"]}

    def test_original_workshop_applies_the_ability_to_the_same_eight_mineral_recipe(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["Chemist"])
        self.assertEqual(dict(self.inputs[0], attacker_prototype=65, pods_choice="conventional"), self.inputs[1])
        self.assertEqual(dict(self.inputs[1], pods_choice="arm"), self.inputs[2])
        for key in ("opening", "workshop", "designs", "preferences"):
            self.assertEqual(self.stock[key], self.conventional[key])
            self.assertEqual(self.stock[key], self.armed[key])
        steps = {row["phase"]: row for row in self.armed["workshop"]}
        for focus, phase in enumerate(("open-ability-picker", "focus-nerve-gas")):
            items = self.elements(steps[phase])
            self.assertEqual(items["option-1"]["label"], ABILITY_LABEL)
            self.assertEqual(items["option-1"]["bounds"], [211, 384, 811, 400])
            self.assertTrue(items[f"option-{focus}"]["selected"])
            self.assertEqual(steps[phase]["draft"]["ability_flags"], 0)
        for phase in ("open-workshop", "choose-nerve-gas", "apply-nerve-gas"):
            row = steps[phase]
            self.assertEqual(row["render"]["cost_minerals"], 8)
            self.assertEqual(tuple(row["draft"][field] for field in COMPONENTS), (0, 0, 0, 1))
        self.assertEqual(steps["choose-nerve-gas"]["designs"], self.armed["designs"][:-1])
        design = self.armed["designs"][-1]
        self.assertEqual((design["slot"], design["name"], design["ability_flags"], design["stored_cost"]),
                         (65, "X Scout Infantry", 1 << 20, 1))
        self.assertTrue(design["prototyped"])
        self.assertFalse(design["obsolete_for_player"])

    def test_pods_prompt_preserves_pre_attack_state_and_records_both_original_focuses(self):
        self.assertNotIn("pods-choice", self.checkpoints(self.stock))
        self.assertIn("pods-choice", self.checkpoints(self.conventional))
        self.assertNotIn("arm-focused", self.checkpoints(self.conventional))
        self.assertIn("pods-choice", self.checkpoints(self.armed))
        self.assertIn("arm-focused", self.checkpoints(self.armed))
        for branch in (self.conventional, self.armed):
            points = self.checkpoints(branch)
            for phase, focus in (("pods-choice", 0), ("arm-focused", 1)):
                if phase not in points:
                    continue
                row = points[phase]
                items = self.elements(row)
                self.assertEqual(row["gas_selection"], focus)
                self.assertEqual(row["modal"], 1)
                self.assertEqual(row["battle_view"]["hud_mode"], 0)
                self.assertEqual(row["world"], points["prepared"]["world"])
                self.assertEqual(row["standings"], points["prepared"]["standings"])
                self.assertEqual(items["gas-dialog"]["bounds"], [173, 255, 850, 546])
                self.assertEqual(items["gas-row-0"]["label"], "NEGATIVE. CONVENTIONAL ATTACK ONLY.")
                self.assertEqual(items["gas-row-1"]["label"], "YES! ARM CHEMICAL WEAPONS!")
                self.assertEqual(items["gas-row-0"]["bounds"], [183, 420, 838, 440])
                self.assertEqual(items["gas-row-1"]["bounds"], [183, 442, 838, 462])
                self.assertEqual([items[f"gas-row-{i}"]["selected"] for i in range(2)], [focus == 0, focus == 1])

    def test_actual_conventional_choice_matches_stock_and_armed_choice_changes_the_forecast(self):
        for branch, effect in ((self.stock, False), (self.conventional, False), (self.armed, True)):
            points = self.checkpoints(branch)
            forecast = points["attack-forecast"]
            self.assertEqual((forecast["odds"], forecast["selected"], forecast["modal"]),
                             ([18, 7] if effect else [12, 7], 0, 1))
            self.assertEqual(forecast["combat_values"]["defender"], {"strength": "0.87", "power": "10", "modifiers": []})
            self.assertEqual(forecast["combat_values"]["attacker"],
                             {"strength": "2.25" if effect else "1.50", "power": "10",
                              "modifiers": ["NERVE GAS +50%"] if effect else []})
            values = self.elements(forecast)
            self.assertEqual(values["row-0"]["label"], "NO. CALL OFF THE ATTACK.")
            self.assertTrue(values["row-0"]["selected"])
            self.assertEqual(forecast["world"]["units"][0]["movement_spent"], 3)
            self.assertEqual([actor["damage"] for actor in forecast["world"]["units"][:2]], [0, 0])
            if effect:
                self.assertEqual(values["attacker-modifier-1"]["bounds"], [389, 646, 481, 655])

    def test_real_call_off_restores_movement_and_records_the_queued_contact(self):
        for branch in (self.stock, self.conventional, self.armed):
            points = self.checkpoints(branch)
            before, after = (points[phase] for phase in ("prepared", "attack-called-off"))
            self.assertEqual(before["world"], after["world"])
            self.assertEqual(before["morale"], after["morale"])
            self.assertEqual(after["selection"], [1, 0])
            self.assertEqual(after["battle_view"]["hud_mode"], 0)
            self.assertEqual(after["relations"], points["attack-forecast"]["relations"])
            self.assertEqual(after["standings"], points["attack-forecast"]["standings"])
            items = self.elements(after)
            self.assertIn("CHAIRMAN YANG OF THE HIVE", items["contact-message"]["label"])
            self.assertEqual([items[f"contact-choice-{i}"]["label"] for i in range(3)],
                             ["YES, SWITCH TO MAIN VIEWSCREEN.", "NO, CLOSE THE CHANNEL.",
                              "DISPLAY FACTION LEADER PROFILE."])

    def test_world_snapshots_stay_matched_and_every_location_is_in_the_recorded_viewport(self):
        common = self.checkpoints(self.stock)
        for branch in (self.conventional, self.armed):
            points = self.checkpoints(branch)
            for name, plain in common.items():
                boosted = points[name]
                expected = deepcopy(plain["world"])
                expected["units"][0].update(prototype_id=65, prototype_name="X Scout Infantry")
                self.assertEqual(boosted["world"], expected)
                self.assertEqual([row["id"] for row in boosted["world"]["players"]], list(range(1, 8)))
                for key in ("relations", "standings", "energy", "native_minerals", "tiles", "selection"):
                    self.assertEqual(plain[key], boosted[key], (name, key))
        for branch in (self.stock, self.conventional, self.armed):
            for index in branch["workshop"] + branch["trace"] + [{"locations": branch["preferences"]}]:
                geometry = index["locations"]
                self.assertEqual((geometry["space"], geometry["size"]), ("viewport-pixels-top-left", [1024, 768]))
                ids = self.elements(index)
                self.assertEqual(len(ids), len(geometry["elements"]))
                for item in ids.values():
                    left, top, right, bottom = item["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], ids)


if __name__ == "__main__":
    unittest.main()
