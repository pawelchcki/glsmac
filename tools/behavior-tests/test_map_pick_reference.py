"""Verify original map click pixels, picked native tiles, and unchanged world actors."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}


class MapPickReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / "cases/map-pick-locations.json")
        cls.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-map-pick-locations.json")
        cls.case, = suite["cases"]
        cls.trace = validate_observations(cls.record, suite)[cls.case["id"]]["trace"]
        cls.points = {point["id"]: point for point in cls.trace}

    def test_actual_click_pixels_resolve_to_native_camera_targets(self):
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(list(self.points), ["first-city", "east-picked", "east-previous-cursor", "east-centered",
                                             "northeast-picked", "northeast-previous-cursor", "northeast-centered"])
        for direction, pixel, target, corner in (
            ("east", [624, 312], [21, 67], [10, 54]),
            ("northeast", [576, 289], [20, 66], [9, 53]),
        ):
            picked = self.points[f"{direction}-picked"]
            self.assertEqual(picked["input_xy"], pixel)
            camera = picked["map"]["native_camera"]
            self.assertEqual(camera["target_tile_xy"], target)
            self.assertEqual(camera["top_left_tile_xy"], corner)
            self.assertEqual(self.points[f"{direction}-previous-cursor"]["map"], picked["map"])
            self.assertEqual(self.points[f"{direction}-centered"]["map"], self.points["first-city"]["map"])

    def test_base_label_moves_with_viewport_and_remains_bound_to_its_world_tile(self):
        base = self.trace[0]["map"]["base_label"]
        self.assertEqual(base["tile_xy"], [19, 67])
        self.assertEqual(base["tile_offset_bytes"], 59356)
        original_bounds = [488, 331, 569, 342]
        east = [392, 331, 473, 342]
        northeast = [440, 355, 521, 366]
        states = [original_bounds, east, east, original_bounds, northeast, northeast, original_bounds]
        for point, bounds in zip(self.trace, states, strict=True):
            with self.subTest(checkpoint=point["id"]):
                rendered = point["map"]
                self.assertEqual(rendered["pixel_space"], "viewport-pixels-top-left")
                self.assertEqual(rendered["viewport_size"], [1024, 768])
                self.assertEqual(rendered["native_camera"]["zoom_factor"], 0)
                self.assertEqual(rendered["native_camera"]["pixels_per_tile_xy"], [96, 48])
                self.assertEqual(rendered["base_label"], {**base, "bounds": bounds})

    def test_all_player_world_stays_fixed_when_view_mode_changes(self):
        initial = self.trace[0]["world"]
        self.assertEqual({player["id"] for player in initial["players"]}, OWNERS)
        self.assertEqual({actor["owner"] for actor in initial["units"]}, OWNERS)
        self.assertEqual({actor["owner"] for actor in initial["bases"]}, OWNERS)
        self.assertTrue(all(point["world"] == initial for point in self.trace))
        self.assertEqual([point["selection"]["mode"] for point in self.trace], [1, 1, 0, 0, 0, 0, 0])
        self.assertEqual([point["selection"]["unit_runtime_id"] for point in self.trace], [0] * 7)


if __name__ == "__main__":
    unittest.main()
