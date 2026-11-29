"""Check the original Workshop Wave pairing against a live Comm Jammer Scout."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-dissociative-wave"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class WorkshopDissociativeWaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        cases = validate_observations(cls.record, suite)
        cls.stock, cls.wave = (cases[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {item["id"]: item for item in point["locations"]["elements"]}

    def test_same_original_workshop_roster_with_wave_and_jammer(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], attacker_prototype=66), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["Mobile", "Subat", "CentPsi"])
        for key in ("opening", "designs", "workshop", "preferences"):
            self.assertEqual(self.stock[key], self.wave[key])
        start = self.wave["opening"]["world"]["units"][0]
        self.assertEqual((start["prototype_id"], start["prototype_name"], start["x"], start["y"]),
                         (64, "Scout Rover", 19, 67))
        designs = self.wave["designs"]
        self.assertEqual([(row["slot"], row["name"], row["ability_flags"], row["stored_cost"]) for row in designs],
                         [(64, "Scout Rover", 0, 2), (65, "ECM Scout Infantry", 512, 1),
                          (66, "Wave Scout Rover", 33554432, 3)])
        for part in ("chassis_id", "armor_id", "weapon_id", "reactor_id"):
            self.assertEqual(designs[0][part], designs[2][part])
        steps = {point["phase"]: point for point in self.wave["workshop"]}
        self.assertEqual(steps["clear-ecm"]["draft"]["ability_flags"], 0)
        self.assertEqual(steps["choose-ecm"]["draft"]["ability_flags"], 512)
        self.assertEqual(steps["choose-wave"]["draft"]["ability_flags"], 33554432)
        self.assertEqual(steps["select-stock-rover"]["render"]["cost_minerals"], 16)
        self.assertEqual(steps["apply-wave"]["render"]["cost_minerals"], 24)
        for phase, ordinal in (("open-ecm-picker", 0), ("focus-ecm", 1), ("focus-wave", 2)):
            choices = [item for item in self.elements(steps[phase]).values() if item["role"] == "option"]
            self.assertEqual([row["label"] for row in choices], [
                "NO SPECIAL ABILITY", "COMM JAMMER: +50% VS. FAST UNITS",
                "DISSOCIATIVE WAVE: FIZZLES SPECIAL ABILITIES",
            ])
            self.assertEqual([choice["row"] for choice in choices if choice["selected"]], [ordinal])
            self.assertEqual(choices[-1]["bounds"], [211, 393, 811, 409])

    def test_wave_suppresses_only_the_sampled_jammer_modifier(self):
        for output, odds, defense, jammer in ((self.stock, [10, 7], "1.31", True),
                                               (self.wave, [15, 7], "0.87", False)):
            frames = self.phases(output)
            for phase, focus in (("odds-open", 0), ("proceed-focused", 1), ("cancel-focused", 0)):
                state = frames[phase]
                items = self.elements(state)
                self.assertEqual((state["odds"], state["selected"]), (odds, focus))
                self.assertEqual(items["odds-quote"]["label"], f"{odds[0]} TO {odds[1]}")
                self.assertEqual(items["attacker-modifier"]["label"], "MOBILE IN OPEN +25%")
                self.assertEqual(items["attacker-modifier"]["bounds"], [389, 646, 503, 656])
                self.assertEqual(state["combat_values"], {
                    "attacker": {"strength": "1.87", "power": "10"},
                    "defender": {"strength": defense, "power": "10"},
                })
                if jammer:
                    self.assertEqual(items["defender-modifier"]["label"], "JAMMER +50%")
                    self.assertEqual(items["defender-modifier"]["bounds"], [636, 632, 717, 641])
                else:
                    self.assertNotIn("defender-modifier", items)
                self.assertEqual(state["world"]["units"][1]["prototype_id"], 65)
                self.assertEqual(state["battle_view"]["hud_mode"], 10)
                self.assertEqual(state["battle_view"]["battle_rectangles"]["defender-panel"], [514, 70, 759, 230])

    def test_original_spotting_attack_focus_and_cancel_keep_actors_in_place(self):
        for output, prototype in ((self.stock, 64), (self.wave, 66)):
            phases = self.phases(output)
            world = phases["prepared"]["world"]
            self.assertEqual([(row["owner"], row["prototype_id"], row["x"], row["y"]) for row in world["units"][:2]],
                             [(1, prototype, 19, 67), (2, 65, 20, 68)])
            self.assertEqual(phases["spotted"]["world"], world)
            self.assertIn("HIVE ECM SCOUT INFANTRY UNIT SPOTTED",
                          self.elements(phases["spotted"])["spotted"]["label"])
            charged = deepcopy(world)
            charged["units"][0]["movement_spent"] = 3
            for key in ("odds-open", "proceed-focused", "cancel-focused"):
                self.assertEqual(phases[key]["world"], charged)
            for phase, selected in (("cancelled-contact", 0), ("close-contact-focused", 1)):
                contact = phases[phase]
                self.assertEqual(contact["world"], world)
                items = self.elements(contact)
                self.assertIn("CHAIRMAN YANG OF THE HIVE", items["contact-message"]["label"])
                self.assertTrue(items[f"contact-choice-{selected}"]["selected"])
            settled = phases["settled-map"]
            self.assertEqual(settled["world"], world)
            self.assertEqual(settled["modal"], 0)
            items = self.elements(settled)
            self.assertEqual((items["unit-movement"]["label"], items["unit-order"]["label"]),
                             ("MOVES: 2", "NO ORDERS"))
            self.assertEqual(items["tile-coordinates"]["label"], "(19,67)")

    def test_worlds_are_paired_for_all_seven_players(self):
        stock, wave = self.phases(self.stock), self.phases(self.wave)
        self.assertEqual(list(stock), list(wave))
        for phase in stock:
            paired = deepcopy(stock[phase]["world"])
            paired["units"][0].update(prototype_id=66, prototype_name="Wave Scout Rover")
            self.assertEqual(wave[phase]["world"], paired)
            self.assertEqual([player["id"] for player in paired["players"]], list(range(1, 8)))
            for key in ("energy", "relations", "native_minerals", "morale", "tiles"):
                self.assertEqual(stock[phase][key], wave[phase][key], (phase, key))

    def test_measured_viewports_have_valid_element_bounds(self):
        for output in (self.stock, self.wave):
            for layout in [row["locations"] for row in output["workshop"] + output["trace"]] + [output["preferences"]]:
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                ids = {item["id"] for item in layout["elements"]}
                self.assertEqual(len(ids), len(layout["elements"]))
                for item in layout["elements"]:
                    x1, y1, x2, y2 = item["bounds"]
                    self.assertTrue(0 <= x1 < x2 <= 1024 and 0 <= y1 < y2 <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], ids)


if __name__ == "__main__":
    unittest.main()
