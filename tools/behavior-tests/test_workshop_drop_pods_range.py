"""Verify original right-click Drop Pods range, repeat landing, and subsequent ground move."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-drop-pods-range"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
ACTOR = 7


class WorkshopDropPodsRangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        case, = suite["cases"]
        cls.config = case["input"]
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        cls.output = validate_observations(cls.record, suite)[case["id"]]
        cls.trace = {row["phase"]: row for row in cls.output["trace"]}

    @staticmethod
    def features(layout):
        return {row["id"]: row for row in layout["elements"]}

    def test_original_workshop_and_real_editor_placement(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        work = {row["action"]: row for row in self.output["workshop"]}
        for phase in ("open-ability-picker", "focus-drop"):
            elements = self.features(work[phase]["locations"])
            self.assertEqual(elements["option-1"]["label"], "DROP PODS: MAKES AIR DROPS")
            self.assertEqual(elements["option-1-label"]["bounds"], [218, 386, 412, 400])
            self.assertEqual(elements["option-1-cost"]["label"], "COST: 2")
            self.assertIs(elements["option-1"]["selected"], phase == "focus-drop")
        self.assertEqual(work["apply-design"]["render"]["cost_minerals"], 16)
        self.assertEqual(self.output["committed_design"], {
            "slot": 65, "name": "Drop Scout Infantry", "chassis_id": 0, "weapon_id": 0,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 16, "stored_cost": 2,
            "obsolete_for_player": False, "prototyped": True,
        })
        self.assertEqual([(row["slot"], row["name"]) for row in work["apply-design"]["designs"]],
                         [(64, "Gun Copter"), (65, "Drop Scout Infantry")])
        placement = self.output["placement"]
        picked = self.features(placement["picker"])["create-option-2"]
        self.assertEqual(picked["label"], "DROP SCOUT INFANTRY")
        self.assertTrue(picked["selected"])
        unit = placement["native"]
        self.assertEqual((unit["runtime_id"], unit["owner"], unit["prototype_id"], unit["home_base_id"],
                          unit["x"], unit["y"]), (ACTOR, 1, 65, 0, 19, 67))
        opening = deepcopy(self.output["opening"]["world"])
        opening["units"].append(unit)
        self.assertEqual(self.trace["ready"]["world"], opening)

    def test_actual_context_focus_range_refusal_and_verified_point(self):
        for name, area in (
            ("over_range", [708, 97, 961, 339]), ("at_range", [660, 121, 913, 363]),
            ("repeat", [769, 193, 1022, 435]),
        ):
            default = self.features(self.trace[name + "-menu"]["locations"])
            highlighted = self.features(self.trace[name + "-focus"]["locations"])
            self.assertEqual(default["context-menu"]["bounds"], area)
            self.assertEqual(highlighted["context-menu"]["bounds"], area)
            self.assertEqual(default["drop"]["label"], "AIRDROP HERE")
            self.assertFalse(default["drop"]["selected"])
            self.assertTrue(highlighted["drop"]["selected"])
            x, y = self.config[name]["action"]
            left, top, right, bottom = highlighted["drop"]["bounds"]
            self.assertTrue(left <= x < right and top <= y < bottom)
        rejected = self.trace["over-range-refusal"]
        dialog = self.features(rejected["locations"])
        self.assertEqual(dialog["notice-0"]["label"], "OPERATIONS DIRECTOR")
        self.assertIn("8 SQUARE RANGE", dialog["notice-1"]["label"])
        self.assertIn("ORBITAL INSERTION", dialog["notice-2"]["label"])
        self.assertEqual(dialog["ok"]["bounds"], [182, 422, 840, 442])
        self.assertEqual(rejected["world"], self.trace["ready"]["world"])
        self.assertEqual(rejected["actor_state_word"], self.trace["ready"]["actor_state_word"])
        stock = self.features(self.trace["stock-context"]["locations"])
        self.assertNotIn("drop", stock)
        verified = self.trace["verify-far-cursor"]
        self.assertEqual(verified["world"], self.trace["ground-moved"]["world"])
        self.assertEqual(verified["camera"][1:3], self.config["over_range"]["tile"])
        self.assertEqual(self.features(verified["locations"])["tile-coordinates"]["label"], "(28,58)")

    def test_both_original_landings_and_ground_move_preserve_other_world_state(self):
        self.assertEqual(list(self.trace), [
            "ready", "over_range-menu", "over_range-focus", "over-range-refusal", "at_range-menu",
            "at_range-focus", "at_range-landed", "repeat-menu", "repeat-focus", "repeat-landed",
            "ground-moved", "stock-context", "verify-far-cursor",
        ])
        initial = self.trace["ready"]["world"]
        self.assertEqual([self.trace[phase]["actor_state_word"]
                          for phase in ("ready", "at_range-landed", "repeat-landed", "ground-moved")],
                         [0x04000000, 0x04000020, 0x04000020, 0x04010024])
        opening_energy = self.output["opening"]["energy"]
        for row in self.trace.values():
            self.assertEqual(row["energy"], opening_energy)
            self.assertEqual(row["editor"], {"active": False, "used": True})
            self.assertEqual([p["id"] for p in row["world"]["players"]], list(range(1, 8)))
            self.assertEqual(row["world"]["turn"], 1)
        expected_states = (
            ("at_range-landed", [27, 59], 2, 0, [1, 7]), ("repeat-landed", [24, 62], 4, 0, [1, 7]),
            ("ground-moved", [25, 63], 4, 3, [1, 0]),
        )
        for phase, (x, y), damage, spent, selection in expected_states:
            point = self.trace[phase]
            expected = deepcopy(initial)
            expected["units"][ACTOR].update(x=x, y=y, damage=damage, movement_spent=spent)
            self.assertEqual(point["world"], expected)
            self.assertEqual(point["selection"], selection)
            landing, = [tile for tile in point["tiles"] if tile["tile_xy"] == [x, y]]
            self.assertEqual(landing["occupant"], 1)
            self.assertTrue(landing["items"] & 2)
            self.assertEqual(landing["visibility_mask"], 2)
            if not spent:
                layout = self.features(point["locations"])
                self.assertEqual(layout["unit-moves"]["label"], "MOVES: 1")
                self.assertEqual(layout["unit-damage"]["label"], f"DAMAGED: {damage * 10}%")
                self.assertEqual(layout["unit-damage"]["bounds"], [15, 712, 99, 723])

    def test_original_viewport_measurements_are_bounded(self):
        layouts = [row["locations"] for row in [*self.output["workshop"], *self.trace.values()]]
        layouts.extend(layout for key, layout in self.output["placement"].items() if key != "native")
        for layout in layouts:
            self.assertEqual(layout["space"], "viewport-pixels-top-left")
            self.assertEqual(layout["size"], [1024, 768])
            elements = self.features(layout)
            self.assertEqual(len(elements), len(layout["elements"]))
            for item in elements.values():
                left, top, right, bottom = item["bounds"]
                self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, item)
                if item.get("parent") is not None:
                    self.assertIn(item["parent"], elements)


if __name__ == "__main__":
    unittest.main()
