"""Verify Original Classic coastal terrain changes and spatial readbacks."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
CASE = "classic-conquer-coastal-elevation-and-removal"


class ClassicCoastalElevationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-coastal-elevation.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-coastal-elevation.json")
        cls.output = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.output["trace"]
        cls.points = {entry["id"]: entry for entry in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def paint(self, identity):
        return self.points[identity]["locations"]

    def labels(self, identity):
        return [line["label"] for line in self.paint(identity)["terrain_lines"]]

    def native_tile(self, identity, x, y):
        point, = [tile for tile in self.points[identity]["neighborhood"]["tiles"] if (tile["x"], tile["y"]) == (x, y)]
        return point

    def assert_click(self, identity, bounds):
        x, y = self.steps[identity]["actions"][0]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_two_original_repetitions_match_frozen_launch(self):
        path = UI / "observations/smac-gog-classic-conquer-capture.json"
        old = validate_observations(read_json(path), read_json(UI / "cases/classic-conquer-capture.json"))
        launch = self.output["launch"]
        self.assertEqual(launch["case"], self.case["input"]["launch_prefix"])
        self.assertEqual(launch["checkpoints"], 8)
        self.assertEqual(old[launch["case"]]["trace"][7]["id"], "editor-warning")
        self.assertEqual(launch["observation_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 22)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])

    def test_visible_menu_and_single_square_brush_drive_both_edits(self):
        for phase, action, label in (
            ("edit-map-open", "elevation-tool-selected", "PLACE ELEVATIONS"),
            ("place-command-visible", "place-updates-coast-first", "PLACE AT CURSOR"),
            ("remove-command-visible", "remove-updates-coast-first", "REMOVE AT CURSOR"),
        ):
            menu = self.paint(phase)["menu"]
            item, = [row for row in menu["child"]["rows"] if row.get("label") == label]
            self.assertEqual(item["tone"], "light")
            self.assert_click(action, item["bounds"])
        for phase in ("place-updates-coast-first", "remove-updates-coast-first"):
            self.assertTrue(self.steps[phase]["seed_before"])
            self.assertEqual(self.points[phase]["seed_readback"], {"crt": 1, "game": 1})
        panel = self.paint("elevation-tool-selected")["editor"]
        self.assertEqual(panel["mode"]["label"], "EDITING: ELEVATIONS")
        self.assertEqual(panel["brush_value"]["amount"], 0)
        self.assertEqual(len(panel["tools"]), 25)

    def test_shore_paint_updates_before_the_terrain_hud_is_refreshed(self):
        for action, surface, previous in (("place-updates-coast-first", "land", "initial-shelf"),
                                          ("remove-updates-coast-first", "shelf", "target-raised-refreshed")):
            self.assertEqual(self.paint(action)["coast"]["surface"], surface)
            self.assertEqual(self.paint(action)["terrain_lines"], self.paint(previous)["terrain_lines"])
            self.assertEqual(self.paint(action)["tile"]["coordinates"], [24, 14])
        for checkpoint, surface, labels in (
            ("initial-shelf", "shelf", ["OCEANSHELF", "DEPTH:750M"]),
            ("target-raised-refreshed", "land", ["ELEV:50M", "FLAT&MOIST"]),
            ("target-lowered-refreshed", "shelf", ["OCEANSHELF", "DEPTH:950M"]),
        ):
            point = self.paint(checkpoint)
            self.assertEqual(self.labels(checkpoint), labels)
            self.assertEqual(point["coast"]["surface"], surface)
            self.assertEqual(point["coast"]["anchor"]["label"], "VIRGIN SOIL")
            self.assertEqual(point["tile"]["coordinates"], [24, 14])
            self.assertTrue(point["thumbnail"])

    def test_full_census_anchors_two_changed_cells_and_the_target_depth_delta(self):
        self.assertEqual(self.output["terrain_fields"], ["altitude_band", "contour", "rainfall", "region"])
        self.assertEqual(self.output["scanned_tiles_per_checkpoint"], 1152)
        before = self.points["initial-shelf"]
        raised = self.points["target-raised-refreshed"]
        lowered = self.points["target-lowered-refreshed"]
        self.assertEqual(before["terrain_changes"], [])
        edits = raised["terrain_changes"]
        self.assertEqual([row["xy"] for row in edits], [[24, 14], [26, 14]])
        self.assertEqual(edits[0]["before"], {"altitude_band": 2, "contour": 45, "rainfall": 2, "region": 65})
        self.assertEqual(edits[0]["after"], {"altitude_band": 3, "contour": 61, "rainfall": 1, "region": 1})
        self.assertEqual(edits[1]["before"], {"altitude_band": 3, "contour": 71, "rainfall": 1, "region": 1})
        self.assertEqual(edits[1]["after"], {"altitude_band": 3, "contour": 71, "rainfall": 0, "region": 1})
        self.assertEqual(lowered["terrain_changes"], [
            {"xy": [24, 14], "before": edits[0]["before"], "after": {**edits[0]["before"], "contour": 41}},
        ])
        for point in self.trace:
            tiles = point["neighborhood"]["tiles"]
            self.assertEqual({(t["x"], t["y"]) for t in tiles},
                             {(24, 14), (22, 14), (26, 14), (24, 12), (24, 16), (23, 13), (25, 13), (23, 15), (25, 15)})
            for tile in tiles:
                x, y = tile["x"], tile["y"]
                self.assertEqual(tile["address_offset_bytes"], (24 * y + x // 2) * 44)

    def test_east_moisture_changes_while_north_and_west_readbacks_and_actors_are_fixed(self):
        for checkpoint, condition in (("east-neighbor-before", "FLAT&MOIST"),
                                      ("east-neighbor-became-arid", "FLAT&ARID"),
                                      ("east-neighbor-moist-again", "FLAT&MOIST")):
            self.assertEqual(self.paint(checkpoint)["tile"]["coordinates"], [26, 14])
            self.assertEqual(self.labels(checkpoint), ["ELEV:576M", condition, "XENOFUNGUS"])
        for side, xy, labels in (("north", (24, 12), ["ELEV:416M", "ROLLING&MOIST"]),
                                 ("west", (22, 14), ["OCEANSHELF", "DEPTH:626M"])):
            initial, later = (f"{side}-neighbor-{s}" for s in ("before", "raised"))
            for phase in (initial, later):
                self.assertEqual(self.paint(phase)["tile"]["coordinates"], list(xy))
                self.assertEqual(self.labels(phase), labels)
            self.assertEqual(self.native_tile(initial, *xy), self.native_tile(later, *xy))
        world = self.output["world"]
        self.assertEqual(self.output["verified_equal_actor_snapshots"], len(self.trace))
        self.assertEqual((len(world["bases"]), len(world["units"])), (6, 9))
        self.assertEqual([player["slot"] for player in world["players"]], list(range(1, 8)))
        east, = [actor for actor in world["units"] if (actor["x"], actor["y"]) == (26, 14)]
        self.assertEqual((east["owner"], east["prototype_name"], east["home_slot"]), (1, "Unity Rover", 4))
        for point in self.trace:
            self.assertEqual(point["locations"]["campaign"]["year"]["label"], "MISSION YEAR 2169")
            self.assertEqual(point["locations"]["campaign"]["energy"]["amount"], 91)


if __name__ == "__main__":
    unittest.main()
