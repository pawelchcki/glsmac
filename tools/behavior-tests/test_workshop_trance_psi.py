"""Verify actual original Workshop authoring and the matched Hive psi encounter."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-trance-psi"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
DESCRIPTION = "HYPNOTIC TRANCE: +50% DEFENSE VS. PSI COST: 1 (ATTACK/DEFENSE)"


class WorkshopTrancePsiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, cls.suite)
        cls.scout, cls.trance = (outputs[case["id"]] for case in cls.suite["cases"])

    def test_pin_and_paired_world_guard(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        first, second = (case["input"] for case in self.suite["cases"])
        self.assertEqual(dict(first, defender_prototype=64), second)
        self.assertEqual(first["defender_prototype"], 2)
        for key in ("opening_world", "workshop", "committed_design", "held_world"):
            self.assertEqual(self.scout[key], self.trance[key])
        plain = self.scout["prepared"]
        trance = self.trance["prepared"]
        adjusted = deepcopy(plain["world"])
        adjusted["units"][0].update(prototype_id=64, prototype_name="Trance Scout Infantry")
        self.assertEqual(adjusted, trance["world"])
        self.assertEqual(plain["encounter"], trance["encounter"])
        self.assertEqual(self.scout["opening_world"]["players"][0]["owned_tech_ids"], [6, 48])
        for output in (self.scout, self.trance):
            for phase in ("prepared", "resolved"):
                self.assertEqual([row["id"] for row in output[phase]["world"]["players"]], list(range(1, 8)))
                self.assertEqual(len(output[phase]["world"]["bases"]), 7)
        self.assertEqual([(tile["role"], tile["x"], tile["y"]) for tile in plain["encounter"]["tiles"]],
                         [("attacker_tile", 1, 5), ("defender_tile", 2, 6)])

    def test_original_picker_cancel_and_commit_with_painted_selection(self):
        trace = {row["action"]: row for row in self.trance["workshop"]}
        for point in ("open-ability-picker", "focus-trance", "reopen-picker", "refocus-trance"):
            row = trace[point]
            self.assertEqual(row["draft"]["ability_flags"], 0)
            self.assertEqual(row["designs"], [])
            elements = {element["id"]: element for element in row["locations"]["elements"]}
            self.assertEqual(elements["dialog"]["bounds"], [199, 325, 825, 445])
            self.assertEqual(elements["option-0"]["label"], "NO SPECIAL ABILITY")
            self.assertEqual(elements["option-1"]["label"], DESCRIPTION)
            self.assertEqual(elements["option-1"]["bounds"], [211, 384, 811, 400])
            self.assertEqual(elements["option-1-label"]["bounds"], [218, 386, 807, 400])
            focused = point in ("focus-trance", "refocus-trance")
            self.assertIs(elements["option-1"]["selected"], focused)
            self.assertIs(elements["option-0"]["selected"], not focused)
            self.assertEqual(elements["cancel"]["bounds"], [514, 415, 811, 435])
            self.assertEqual(elements["ok"]["bounds"], [211, 415, 508, 435])
        self.assertEqual(trace["cancel-picker"]["draft"], trace["open-workshop"]["draft"])
        self.assertEqual(trace["choose-trance"]["draft"]["ability_flags"], 262144)
        self.assertEqual(trace["choose-trance"]["designs"], [])
        self.assertEqual(trace["apply-design"]["designs"], [self.trance["committed_design"]])
        self.assertEqual(self.trance["committed_design"], {
            "slot": 64, "name": "Trance Scout Infantry", "chassis_id": 0, "weapon_id": 0,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 262144, "stored_cost": 1,
            "obsolete_for_player": False, "prototyped": True,
        })

    def test_each_measured_element_is_in_the_original_viewport(self):
        for output in (self.scout, self.trance):
            for point in [*output["workshop"], output["prepared"], *output["notices"], output["resolved"]]:
                geometry = point["locations"]
                self.assertEqual(geometry["space"], "viewport-pixels-top-left")
                self.assertEqual(geometry["size"], [1024, 768])
                identifiers = {element["id"] for element in geometry["elements"]}
                self.assertEqual(len(geometry["elements"]), len(identifiers))
                for element in geometry["elements"]:
                    left, top, right, bottom = element["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, element)
                    if element["parent"] is not None:
                        self.assertIn(element["parent"], identifiers)

    def test_control_reproduces_actual_native_hive_encounter(self):
        events = self.scout["events"]
        calculations = self.calculations(self.scout)
        self.assertEqual([(row["offense"], row["defense"]) for row in calculations], [(672, 448)] * 4)
        self.assertEqual([(row["option"], row["target"]) for row in events if row["kind"] == "battle-fight"],
                         [(0, [2, 6]), (1, [2, 6])])
        removed, = [row["unit"] for row in events if row["kind"] == "vehicle-remove"]
        self.assertEqual((removed["owner"], removed["prototype_id"], removed["x"], removed["y"], removed["damage"]),
                         (1, 2, 2, 6, 13))
        self.assertFalse(any(unit["owner"] == 1 for unit in self.scout["resolved"]["world"]["units"]))
        worm, = [unit for unit in self.scout["resolved"]["world"]["units"] if unit["prototype_id"] == 8]
        self.assertEqual((worm["owner"], worm["x"], worm["y"], worm["damage"], worm["movement_spent"]),
                         (2, 1, 5, 3, 3))
        layout = {element["id"]: element for element in self.scout["resolved"]["locations"]["elements"]}
        self.assertEqual(layout["tile-terrain"]["label"], "UNEXPLORED")
        self.assertEqual(layout["tile-coordinates"]["label"], "(2,6)")
        self.assertEqual(layout["tile-coordinates"]["bounds"], [203, 681, 232, 692])

    def test_trance_changes_the_actual_psi_calculation_and_draws_a_promotion(self):
        events = self.trance["events"]
        calculations = self.calculations(self.trance)
        self.assertEqual([(row["offense"], row["defense"]) for row in calculations], [(672, 672)] * 4)
        self.assertEqual([(row["option"], row["target"]) for row in events if row["kind"] == "battle-fight"],
                         [(0, [2, 6]), (1, [2, 6])])
        self.assertEqual({(row["defender"]["prototype_id"], row["defender"]["morale"], row["defender"]["damage"])
                          for row in calculations}, {(64, 1, 9)})
        self.assertEqual(self.scout["notices"], [])
        promotion, milestone, gallery = self.trance["notices"]
        self.assertEqual([row["phase"] for row in self.trance["notices"]], ["promotion", "milestone", "gallery"])
        self.assertEqual([row["dismiss"] for row in self.trance["notices"]], [[510, 432], [925, 759], [925, 759]])
        self.assertEqual([row["world"]["turn"] for row in self.trance["notices"]], [1, 1, 1])
        self.assertEqual([row["defender_morale"] for row in self.trance["notices"]], [2, 2, 2])
        self.assertEqual([row["locations"]["elements"][0]["label"] for row in (milestone, gallery)], ["BACK", "CLOSE"])
        promoted = {element["id"]: element for element in promotion["locations"]["elements"]}
        self.assertEqual(promoted["caption"]["label"], "SECURITY CHIEF")
        self.assertEqual(promoted["dialog"]["bounds"], [168, 255, 852, 548])
        self.assertEqual(promoted["report-2"]["label"], "NOW ACHIEVED GREEN STATUS.")
        self.assertEqual(promoted["unit-morale"]["label"], "Green")
        self.assertEqual(promoted["ok"]["bounds"], [182, 422, 840, 442])
        self.assertEqual(promoted["unit-damage"]["bounds"], [15, 726, 99, 737])

    def test_trance_survives_and_removes_the_original_mind_worm(self):
        events = self.trance["events"]
        removed, = [row for row in events if row["kind"] == "vehicle-remove"]
        self.assertEqual((removed["active"], removed["turn"], removed["unit"]["owner"],
                          removed["unit"]["prototype_id"], removed["unit"]["damage"]), (2, 1, 2, 8, 10))
        self.assertEqual(events[events.index(removed) + 1]["faction"], 3)
        promotion = self.trance["notices"][0]
        poised, = [unit for unit in promotion["world"]["units"] if unit["prototype_id"] == 8]
        self.assertEqual((poised["x"], poised["y"], poised["damage"]), (1, 5, 10))
        actual = self.trance["resolved"]
        self.assertEqual(actual["world"]["turn"], 2)
        self.assertNotIn(8, [unit["prototype_id"] for unit in actual["world"]["units"]])
        defender, = [unit for unit in actual["world"]["units"] if unit["owner"] == 1]
        self.assertEqual((defender["prototype_id"], defender["x"], defender["y"], defender["damage"],
                          defender["order_code"], defender["movement_spent"]), (64, 2, 6, 9, 2, 0))
        self.assertEqual(actual["unit_morale"][0], {"runtime_id": defender["runtime_id"], "value": 2})
        control = self.scout["resolved"]["world"]
        for key in ("players", "bases", "map"):
            self.assertEqual(control[key], actual["world"][key])
        def others(world):
            return [{key: value for key, value in unit.items() if key != "runtime_id"}
                    for unit in world["units"] if unit["owner"] not in (1, 2)]

        self.assertEqual(others(control), others(actual["world"]))
        self.assertEqual(len(others(actual["world"])), 5)

    @staticmethod
    def calculations(output):
        return [event for event in output["events"] if event["kind"] == "battle-compute-return"
                and event["attacker"].get("owner") == 2 and event["attacker"].get("prototype_id") == 8
                and event["defender"].get("slot") == 0]


if __name__ == "__main__":
    unittest.main()
