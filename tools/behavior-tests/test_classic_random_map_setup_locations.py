"""Verify the original classic map-size and difficulty locations and focus."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")
SIZE = ["TINY PLANET", "SMALL PLANET", "STANDARD PLANET", "LARGE PLANET", "HUGE PLANET", "CUSTOM SIZE"]
DIFFICULTY = ["CITIZEN", "SPECIALIST", "TALENT", "LIBRARIAN", "THINKER", "TRANSCEND"]


class ClassicRandomMapSetupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-random-map-setup-locations.json")
        cls.record = read_json(UI / "observations/smac-gog-classic-random-map-setup-locations.json")
        case, = suite["cases"]
        cls.trace = validate_observations(cls.record, suite)[case["id"]]["trace"]
        cls.locations = [point["locations"] for point in cls.trace]

    def test_classic_executable_and_complete_route(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["contract"], "ui.classic_random_map_setup_locations.v1")
        self.assertEqual(reference["name"], "smac-classic-original-ui")
        self.assertEqual(reference["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual([point["id"] for point in self.trace], [
            "main", "map-type", "size-default", "size-large-focused", "size-standard-focused",
            "difficulty-default", "difficulty-specialist-focused", "difficulty-citizen-focused",
        ])
        self.assertEqual([len(frame["buttons"]) for frame in self.locations], [7, 5, 6, 6, 6, 6, 6, 6])

    def test_all_size_and_difficulty_labels_keep_their_rectangles_as_focus_moves(self):
        for frames, labels, selected in (
            (self.locations[2:5], SIZE, [2, 3, 2]),
            (self.locations[5:8], DIFFICULTY, [0, 1, 0]),
        ):
            initial, moved, restored = frames
            self.assertEqual(initial, restored)
            for frame, focus in zip(frames, selected, strict=True):
                buttons = frame["buttons"]
                self.assertEqual([button["label"] for button in buttons], labels)
                self.assertEqual([index for index, button in enumerate(buttons) if button["selected"]], [focus])
            for before, after in zip(initial["buttons"], moved["buttons"], strict=True):
                self.assertEqual(after, {**before, "selected": after["selected"]})

    def test_painted_plate_and_glyph_rectangles_stay_inside_the_viewport(self):
        plates = [[684, y, 971, y + 34] for y in range(269, 720, 75)]
        for index, frame in enumerate(self.locations):
            self.assertEqual(frame["space"], "viewport-pixels-top-left")
            self.assertEqual(frame["size"], [1024, 768])
            first = 0 if index == 0 else 2 if index == 1 else 1
            self.assertEqual([button["plate_bounds"] for button in frame["buttons"]], plates[first:])
            for button in frame["buttons"]:
                left, top, right, bottom = button["plate_bounds"]
                x1, y1, x2, y2 = button["glyph_bounds"]
                self.assertTrue(left <= x1 < x2 <= right and top <= y1 < y2 <= bottom)
                self.assertEqual(button["glyph_measurement"], "palette-glyph-pixels")
                self.assertEqual(button["plate_measurement"], "palette-fill-pixels")
