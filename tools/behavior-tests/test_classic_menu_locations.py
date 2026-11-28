"""Verify the original classic menu focus changes and painted control locations."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256 as EXPANSION_SHA256
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")
MAIN = ["START GAME", "QUICK START", "SCENARIO", "LOAD GAME", "MULTIPLAYER", "VIEW CREDITS", "EXIT GAME"]
MAP_TYPE = ["MAKE RANDOM MAP", "CUSTOMIZE RANDOM MAP", "THE MAP OF PLANET", "HUGE MAP OF PLANET", "LOAD MAP FILE"]


class ClassicMenuLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-menu-locations.json")
        cls.record = read_json(UI / "observations/smac-gog-classic-menu-locations.json")
        case, = suite["cases"]
        cls.trace = validate_observations(cls.record, suite)[case["id"]]["trace"]

    def test_original_classic_executable_and_menu_route(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["contract"], "ui.classic_menu_locations.v1")
        self.assertEqual(reference["name"], "smac-classic-original-ui")
        self.assertEqual(reference["executable_sha256"], CLASSIC_SHA256)
        self.assertNotEqual(reference["executable_sha256"], EXPANSION_SHA256)
        self.assertEqual([point["id"] for point in self.trace], [
            "main", "quick-start-focused", "start-game-focused", "map-type", "returned-main",
        ])
        self.assertEqual([[button["label"] for button in point["locations"]["buttons"]]
                          for point in self.trace], [MAIN, MAIN, MAIN, MAP_TYPE, MAIN])

    def test_focus_moves_on_same_rectangles_and_escape_restores_main(self):
        locations = [point["locations"] for point in self.trace]
        self.assertEqual(locations[0], locations[2])
        self.assertEqual(locations[0], locations[4])
        self.assertEqual([[button["label"] for button in frame["buttons"] if button["selected"]]
                          for frame in locations], [
            ["START GAME"], ["QUICK START"], ["START GAME"], ["MAKE RANDOM MAP"], ["START GAME"],
        ])
        for base, shifted in zip(locations[0]["buttons"], locations[1]["buttons"], strict=True):
            self.assertEqual(shifted, {**base, "selected": shifted["selected"]})
        main_plates = [button["plate_bounds"] for button in locations[0]["buttons"]]
        self.assertEqual(main_plates, [[684, y, 971, y + 34] for y in range(269, 720, 75)])
        self.assertEqual([button["plate_bounds"] for button in locations[3]["buttons"]], main_plates[2:])

    def test_all_glyphs_have_measured_viewport_geometry(self):
        self.assertEqual(sum(len(point["locations"]["buttons"]) for point in self.trace), 33)
        for point in self.trace:
            locations = point["locations"]
            self.assertEqual(locations["space"], "viewport-pixels-top-left")
            self.assertEqual(locations["size"], [1024, 768])
            for button in locations["buttons"]:
                left, top, right, bottom = button["plate_bounds"]
                x1, y1, x2, y2 = button["glyph_bounds"]
                self.assertTrue(0 <= left <= x1 < x2 <= right <= 1024)
                self.assertTrue(0 <= top <= y1 < y2 <= bottom <= 768)
                self.assertEqual(button["glyph_measurement"], "palette-glyph-pixels")
                self.assertEqual(button["plate_measurement"], "palette-fill-pixels")
        self.assertEqual(self.trace[0]["locations"]["buttons"][0]["glyph_bounds"], [777, 282, 894, 294])
        self.assertEqual(self.trace[3]["locations"]["buttons"][0]["glyph_bounds"], [744, 432, 926, 444])


if __name__ == "__main__":
    unittest.main()
