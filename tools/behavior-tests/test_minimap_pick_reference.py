"""Verify original minimap inputs, native camera targets and painted map frames."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


DIRECTORY = Path(__file__).with_name("state_trace")
SURFACE = [780, 599, 1019, 718]
HOME = [19, 67]


class MinimapPickReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(DIRECTORY / "cases/minimap-pick-locations.json")
        cls.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-minimap-pick-locations.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]

    def test_original_world_map_clicks_choose_native_camera_tiles(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual([point["id"] for point in self.trace], [
            "first-city", "world-north", "north-centered", "world-east", "east-centered",
            "detail-map", "detail-north-point", "world-map-restored",
        ])
        self.assertEqual([point["camera"]["target_tile_xy"] for point in self.trace],
                         [HOME, [19, 35], HOME, [25, 65], HOME, HOME, HOME, HOME])
        self.assertEqual([point["camera"]["top_left_tile_xy"] for point in self.trace],
                         [[8, 54], [8, 22], [8, 54], [14, 52], [8, 54], [8, 54], [8, 54], [8, 54]])
        home = self.trace[0]["camera"]
        for point in self.trace:
            camera = point["camera"]
            self.assertEqual(camera["zoom_factor"], 0)
            self.assertEqual(camera["pixels_per_tile_xy"], [96, 48])
        self.assertEqual([self.trace[index]["camera"] for index in (2, 4, 5, 6, 7)], [home] * 5)

    def test_same_screen_point_has_different_observed_world_and_detail_responses(self):
        steps = self.case["input"]["steps"]
        self.assertEqual(steps[1]["input"], [895, 650])
        self.assertEqual(steps[6]["input"], steps[1]["input"])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual([point["surface"]["id"] for point in self.trace], [
            "world-map", "world-map", "world-map", "world-map", "world-map", "detail-map", "detail-map", "world-map",
        ])
        for point in self.trace:
            self.assertEqual(point["surface"]["native_bounds"], SURFACE)
        initial = [827, 679, 965, 716]
        self.assertEqual([point["surface"]["painted_bounds"] for point in self.trace], [
            initial, [827, 631, 965, 670], initial, [863, 676, 1001, 715],
            initial, SURFACE, SURFACE, initial,
        ])
        self.assertEqual(self.trace[1]["surface"]["measurement"], "viewport-frame-pixels")
        self.assertEqual(self.trace[6]["surface"]["measurement"], "grid-line-pixels")

    def test_stationary_base_and_world_remain_bound_to_native_tiles(self):
        world = self.output["world"]
        owners = set(range(1, 8))
        self.assertEqual({row["id"] for row in world["players"]}, owners)
        for group in ("units", "bases"):
            self.assertEqual(len(world[group]), 7)
            self.assertEqual({actor["owner"] for actor in world[group]}, owners)
        anchor = self.trace[0]["base_label"]
        self.assertEqual(anchor["tile_xy"], HOME)
        self.assertEqual(anchor["bounds"], [488, 331, 569, 342])
        self.assertEqual(self.trace[1]["base_label"], {**anchor, "bounds": None})
        self.assertEqual(self.trace[3]["base_label"], {**anchor, "bounds": [200, 379, 281, 390]})
        for index in (2, 4, 5, 6, 7):
            self.assertEqual(self.trace[index]["base_label"], anchor)


if __name__ == "__main__":
    unittest.main()
