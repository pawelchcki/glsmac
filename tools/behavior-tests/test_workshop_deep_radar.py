"""Verify original Workshop Deep Radar and the paired native and visible map discovery."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations


DIRECTORY = Path(__file__).resolve().parent / "state_trace"
SLUG = "design-workshop-deep-radar"
EXECUTABLE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
RADAR_TILES = [[19, 71], [20, 72], [21, 71], [22, 70], [23, 67], [23, 69], [24, 68]]


class WorkshopDeepRadarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / f"cases/{SLUG}.json")
        cls.record = read_json(DIRECTORY / f"observations/smacx-gog-2.0-{SLUG}.json")
        outputs = validate_observations(cls.record, suite)
        cls.scout, cls.radar = (outputs[case["id"]] for case in suite["cases"])
        cls.cases = [case["input"] for case in suite["cases"]]

    def test_pinned_original_all_player_control(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE)
        self.assertEqual(dict(self.cases[0], actor_prototype=64), self.cases[1])
        self.assertEqual(self.scout["opening_world"]["players"][0]["owned_tech_ids"], [6, 17])
        for field in ("opening_world", "workshop", "committed_design"):
            self.assertEqual(self.scout[field], self.radar[field])
        for phase in ("ready", "moved"):
            source = deepcopy(self.scout[phase]["world"])
            source["units"][0].update(prototype_id=64, prototype_name="Scout Infantry")
            self.assertEqual(source, self.radar[phase]["world"])
            self.assertEqual([player["id"] for player in source["players"]], list(range(1, 8)))
            self.assertEqual(len(source["units"]), 7)
            self.assertEqual(len(source["bases"]), 7)
            self.assertEqual(source["turn"], 1)
        for branch in (self.scout, self.radar):
            expected = deepcopy(branch["ready"]["world"])
            self.assertEqual((expected["units"][0]["x"], expected["units"][0]["y"]), (19, 67))
            expected["units"][0].update(x=20, y=68, movement_spent=3)
            self.assertEqual(branch["moved"]["world"], expected)
            self.assertEqual(branch["ready"]["selection"], [1, 0])
            self.assertEqual(branch["moved"]["selection"], [0, -1])
            self.assertEqual(branch["ready"]["camera"], branch["moved"]["camera"])

    def test_actual_picker_focus_and_committed_radar_design(self):
        trace = {row["action"]: row for row in self.radar["workshop"]}
        self.assertEqual(list(trace), ["open-workshop", "open-ability-picker", "focus-radar", "choose-radar", "apply-design"])
        for phase in ("open-ability-picker", "focus-radar"):
            items = {row["id"]: row for row in trace[phase]["locations"]["elements"]}
            self.assertEqual(items["option-0"]["label"], "NO SPECIAL ABILITY")
            self.assertEqual(items["option-1"]["label"], "DEEP RADAR: SEES 2 SPACES")
            self.assertEqual(items["option-1-cost"]["label"], "COST: 1 (LAND)")
            self.assertEqual(items["option-2"]["label"], "AAA TRACKING: X2 VS. AIR ATTACKS")
            self.assertEqual(items["option-2-cost"]["label"], "COST: 1")
            self.assertIs(items["option-1"]["selected"], phase == "focus-radar")
            self.assertIs(items["option-0"]["selected"], phase == "open-ability-picker")
            self.assertEqual(trace[phase]["designs"], [])
        self.assertEqual(trace["choose-radar"]["draft"]["ability_flags"], 2)
        self.assertEqual(trace["apply-design"]["render"]["cost_minerals"], 8)
        self.assertEqual(self.radar["committed_design"], {
            "slot": 64, "name": "Scout Infantry", "chassis_id": 0, "weapon_id": 0,
            "armor_id": 0, "reactor_id": 1, "ability_flags": 2, "stored_cost": 1,
            "obsolete_for_player": False, "prototyped": True,
        })
        self.assertEqual(trace["apply-design"]["designs"], [self.radar["committed_design"]])

    def test_native_gaian_discovery_and_other_factions(self):
        self.assertEqual(self.scout["ready"]["known_tiles"], self.radar["ready"]["known_tiles"])
        for branch in (self.scout, self.radar):
            first, last = [branch[phase]["known_tiles"] for phase in ("ready", "moved")]
            self.assertEqual(set(first), {str(i) for i in range(1, 8)})
            self.assertEqual(len(first["1"]), 21)
            for pid in set(first) - {"1"}:
                self.assertEqual(first[pid], last[pid])
            new = sorted({tuple(tile) for tile in last["1"]} - {tuple(tile) for tile in first["1"]})
            self.assertEqual([row["tile_xy"] for row in branch["newly_visible"]], [list(tile) for tile in new])
        self.assertEqual(self.scout["newly_visible"], [])
        self.assertEqual(self.scout["ready"]["known_tiles"], self.scout["moved"]["known_tiles"])
        self.assertEqual([row["tile_xy"] for row in self.radar["newly_visible"]], RADAR_TILES)
        self.assertEqual(len(self.radar["moved"]["known_tiles"]["1"]), 28)

    def test_viewport_has_actual_painted_terrain_and_hud_elements(self):
        for branch in (self.scout, self.radar):
            for point in [*branch["workshop"], branch["ready"], branch["moved"]]:
                layout = point["locations"]
                self.assertEqual(layout["space"], "viewport-pixels-top-left")
                self.assertEqual(layout["size"], [1024, 768])
                elements = {row["id"]: row for row in layout["elements"]}
                self.assertEqual(len(elements), len(layout["elements"]))
                for row in elements.values():
                    x, y, right, bottom = row["bounds"]
                    self.assertTrue(0 <= x < right <= 1024 and 0 <= y < bottom <= 768, row)
                    if row.get("parent") is not None:
                        self.assertIn(row["parent"], elements)
            paint = {tuple(row["tile_xy"]): row for row in branch["moved"]["locations"]["elements"]
                     if row["role"] == "terrain"}
            self.assertEqual(set(paint), {tuple(row["tile_xy"]) for row in branch["newly_visible"]})
            for row in branch["newly_visible"]:
                self.assertEqual(row["before_terrain_pixels"], 0)
                self.assertEqual((row["after_terrain_pixels"], row["interior_pixels"]), (1775, 1807))
                seen = paint[tuple(row["tile_xy"])]
                self.assertEqual(seen["measurement"], "terrain-pixels-in-native-tile-interior")
                left, top, right, bottom = seen["bounds"]
                cx, cy = row["projected_center"]
                self.assertTrue(left < cx < right and top < cy < bottom)
        hud = {row["id"]: row for row in self.radar["moved"]["locations"]["elements"]}
        self.assertEqual(hud["city-name"]["bounds"], [488, 331, 569, 342])
        self.assertEqual(hud["tile-coordinates"]["label"], "(19,67)")
        self.assertEqual(hud["tile-terrain"]["label"], "FLAT & ARID")


if __name__ == "__main__":
    unittest.main()
