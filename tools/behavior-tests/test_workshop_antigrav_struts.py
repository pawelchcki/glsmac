"""Check the original Workshop's paired Antigrav Struts movement."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-antigrav-struts"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
ABILITY = "ANTIGRAV STRUTS: +1 MOVEMENT RATE (OR +REACTOR*2 FOR AIR)"


class WorkshopAntigravStrutsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        cases = validate_observations(cls.record, suite)
        cls.stock, cls.grav = (cases[case["id"]] for case in suite["cases"])
        cls.inputs = [case["input"] for case in suite["cases"]]

    @staticmethod
    def phases(output):
        return {point["phase"]: point for point in output["trace"]}

    @staticmethod
    def elements(point):
        return {item["id"]: item for item in point["locations"]["elements"]}

    def test_original_removes_reselects_and_applies_antigrav_struts(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.inputs[0], scout_prototype=65), self.inputs[1])
        self.assertEqual(self.inputs[0]["fixture"]["gaian_added_technologies"], ["Gravity"])
        for key in ("opening", "workshop", "designs"):
            self.assertEqual(self.stock[key], self.grav[key])
        self.assertEqual([(row["slot"], row["name"], row["ability_flags"]) for row in self.grav["designs"]],
                         [(64, "Gun Gravship", 0), (65, "Grav Scout Infantry", 1024)])
        design = self.grav["designs"][1]
        self.assertEqual([design[key] for key in ("chassis_id", "weapon_id", "armor_id", "reactor_id", "stored_cost")],
                         [0, 0, 0, 1, 1])
        self.assertTrue(design["prototyped"])
        self.assertFalse(design["obsolete_for_player"])
        steps = {point["phase"]: point for point in self.grav["workshop"]}
        self.assertEqual([steps[phase]["draft"]["ability_flags"] for phase in steps],
                         [1024, 1024, 0, 0, 0, 1024, 1024])
        self.assertEqual([point["render"]["cost_minerals"] for point in steps.values() if point["render"]], [8] * 4)
        self.assertEqual(steps["clear-struts"]["render"]["preview_name"], "SCOUT INFANTRY")
        self.assertEqual(steps["apply-struts"]["render"]["preview_name"], "GRAV SCOUT INFANTRY")
        for phase, focus in (("open-default-picker", 0), ("reopen-picker", 0), ("focus-struts", 1)):
            items = self.elements(steps[phase])
            self.assertEqual([item["label"] for item in items.values() if item["role"] == "option"],
                             ["NO SPECIAL ABILITY", ABILITY])
            self.assertTrue(items[f"option-{focus}"]["selected"])
            self.assertEqual(items["option-1"]["bounds"], [211, 384, 811, 400])
            self.assertEqual(items["option-1-cost"]["label"], "COST: 1")

    def test_first_key_moves_both_scouts_and_keeps_the_grav_scout_selected(self):
        for output, prototype in ((self.stock, 2), (self.grav, 65)):
            steps = self.phases(output)
            prepared = steps["prepared"]
            self.assertEqual(prepared["selection"], [1, 0])
            self.assertEqual(self.elements(prepared)["unit-name"]["label"], "SCOUT PATROL")
            self.assertEqual(self.elements(prepared)["unit-map-marker"]["bounds"], [499, 270, 501, 291])
            first = steps["move-first"]
            actor = first["world"]["units"][0]
            self.assertEqual((actor["prototype_id"], actor["x"], actor["y"], actor["movement_spent"]),
                             (prototype, 21, 67, 3))
            self.assertEqual(self.elements(first)["unit-map-marker"]["bounds"], [595, 270, 597, 291])
        stock, grav = (self.phases(output)["move-first"] for output in (self.stock, self.grav))
        self.assertEqual(stock["selection"], [0, -1])
        self.assertEqual(grav["selection"], [1, 0])
        self.assertEqual(self.elements(stock)["tile-coordinates"]["label"], "(19,67)")
        self.assertNotIn("unit-name", self.elements(stock))
        paint = self.elements(grav)
        self.assertEqual([paint[key]["label"] for key in ("tile-coordinates", "unit-name", "unit-stats", "unit-movement")],
                         ["(21,67)", "GRAV SCOUT INFANTRY", "(1-1-2, GRAV)", "MOVES: 1"])
        self.assertEqual(paint["unit-movement"]["bounds"], [15, 698, 61, 707])

    def test_second_key_moves_only_the_grav_scout_and_third_inspects_its_tile(self):
        stock, grav = (self.phases(output) for output in (self.stock, self.grav))
        for output, loc, spent, marker in ((stock, 21, 3, [595, 270, 597, 291]),
                                           (grav, 23, 6, [691, 270, 693, 291])):
            for phase, viewed in (("move-second", "(21,67)"), ("inspect-second-tile", "(23,67)")):
                point = output[phase]
                actor = point["world"]["units"][0]
                self.assertEqual((actor["x"], actor["y"], actor["movement_spent"]), (loc, 67, spent))
                self.assertEqual(point["selection"], [0, -1])
                items = self.elements(point)
                self.assertEqual((items["tile-coordinates"]["label"], items["unit-map-marker"]["bounds"]),
                                 (viewed, marker))
                flagged_tiles = [row["tile_xy"] for row in point["tiles"] if row["items"] & 2]
                self.assertEqual(flagged_tiles, [[loc, 67]])
        self.assertEqual(self.elements(stock["move-second"])["unit-movement"]["label"], "ALREADY MOVED")
        self.assertNotIn("unit-name", self.elements(grav["move-second"]))
        self.assertNotIn("unit-name", self.elements(stock["inspect-second-tile"]))
        final = self.elements(grav["inspect-second-tile"])
        self.assertEqual(final["unit-movement"]["label"], "ALREADY MOVED")
        self.assertEqual(final["unit-movement"]["bounds"], [14, 698, 112, 707])

    def test_all_seven_players_world_and_treasuries_are_guarded(self):
        stock, grav = (self.phases(output) for output in (self.stock, self.grav))
        self.assertEqual(list(stock), ["prepared", "move-first", "move-second", "inspect-second-tile"])
        self.assertEqual(list(stock), list(grav))
        for phase, baseline in stock.items():
            original_world = deepcopy(baseline["world"])
            treatment = grav[phase]["world"]["units"][0]
            for key in ("x", "y", "movement_spent", "prototype_id", "prototype_name"):
                original_world["units"][0][key] = treatment[key]
            self.assertEqual(grav[phase]["world"], original_world)
            self.assertEqual([player["id"] for player in original_world["players"]], list(range(1, 8)))
            for key in ("energy", "native_minerals", "editor", "selected_unit_morale"):
                self.assertEqual(baseline[key], self.stock["opening"][key])
                self.assertEqual(baseline[key], grav[phase][key])

    def test_original_locations_use_measured_viewport_bounds(self):
        for output in (self.stock, self.grav):
            for point in output["workshop"] + output["trace"]:
                layout = point["locations"]
                self.assertEqual((layout["space"], layout["size"]), ("viewport-pixels-top-left", [1024, 768]))
                ids = {item["id"] for item in layout["elements"]}
                self.assertEqual(len(ids), len(layout["elements"]))
                for item in layout["elements"]:
                    left, top, right, bottom = item["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768, item)
                    if item.get("parent") is not None:
                        self.assertIn(item["parent"], ids)
        ready = self.elements(self.phases(self.grav)["prepared"])
        self.assertEqual(ready["city-name"]["bounds"], [488, 331, 569, 342])
        self.assertEqual(ready["minimap"]["bounds"], [827, 679, 965, 716])


if __name__ == "__main__":
    unittest.main()
