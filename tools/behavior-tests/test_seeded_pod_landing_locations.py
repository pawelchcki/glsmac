"""Check exact repeat-backed viewport positions of original landing samples."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")


def evidence(name):
    suite = read_json(UI / "cases" / f"{name}.json")
    record = read_json(UI / "observations" / f"smacx-gog-2.0-{name}.json")
    output, = validate_observations(record, suite).values()
    return record, output


class SeededPodLandingLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.output = evidence("seeded-pod-landing-locations")
        cls.points = cls.output["trace"]
        cls.frames = cls.points[1:6]

    def test_original_two_repeats_and_first_city_on_verified_native_tile(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], "ui.seeded_pod_landing_locations.v1")
        self.assertRegex(reference["pod_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual((self.output["space"], self.output["size"]), ("viewport-pixels-top-left", [1024, 768]))
        self.assertEqual(self.points[0], {"id": "planetfall", "native_turn": 0})
        self.assertEqual(self.points[-1], {"id": "first-city", "native_turn": 1, "native_tile": [19, 67]})
        _, prior = evidence("first-city-hurry")
        self.assertEqual(self.output["world"], prior["initial_world"])

    def test_absolute_positions_and_exact_matched_pixel_extents(self):
        self.assertEqual([frame["asset_index"] for frame in self.frames], [1, 7, 15, 21, 27])
        self.assertEqual([frame["asset_origin"] for frame in self.frames], [
            [638, 132], [545, 63], [450, 28], [399, 43], [366, 94],
        ])
        self.assertEqual([frame["verified_painted_bounds"] for frame in self.frames], [
            [733, 239, 964, 436], [652, 188, 837, 346], [574, 175, 700, 284],
            [537, 205, 618, 276], [519, 272, 555, 296],
        ])
        for frame in self.frames:
            x, y = frame["asset_origin"]
            self.assertEqual(frame["asset_rectangle"], [x, y, x + 351, y + 407])
            left, top, right, bottom = frame["verified_painted_bounds"]
            self.assertTrue(x <= left < right <= x + 351 and y <= top < bottom <= y + 407)
            self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)

    def test_measured_frames_precede_original_name_prompt(self):
        self.assertEqual([frame["opaque_source_pixels"] for frame in self.frames], [25848, 16808, 7830, 3311, 698])
        self.assertEqual([frame["verified_pixels"] for frame in self.frames], [22527, 14323, 6535, 2833, 547])
        for frame in self.frames:
            self.assertGreaterEqual(4 * frame["verified_pixels"], 3 * frame["opaque_source_pixels"])
        self.assertEqual(self.points[-2], {"id": "first-base-name", "follows_all_samples": True})
