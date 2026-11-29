"""Verify original Classic menu geometry across two physical viewports."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, main, walk_geometry
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/classic-menu-viewport.json"
RECORD = UI / "observations/smac-gog-classic-menu-viewport.json"
BASE_CASES = UI / "cases/classic-menu-locations.json"
BASE_RECORD = UI / "observations/smac-gog-classic-menu-locations.json"


class ClassicMenuViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.original, = validate_observations(cls.record, read_json(CASES)).values()
        cls.baseline, = validate_observations(read_json(BASE_RECORD), read_json(BASE_CASES)).values()

    def test_original_provenance_and_real_focus_transitions(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_menu_viewport.v1")
        self.assertEqual(self.original["size"], [800, 600])
        self.assertEqual([point["id"] for point in self.original["trace"]],
                         ["main", "quick-start-focused", "start-game-focused", "map-type", "returned-main"])
        self.assertEqual([button["label"] for point in self.original["trace"] for button in point["locations"]["buttons"]
                          if button["selected"]], ["START GAME", "QUICK START", "START GAME", "MAKE RANDOM MAP", "START GAME"])

    def test_small_viewport_preserves_dimensions_through_observed_translation(self):
        count = 0
        for smaller, larger in zip(self.original["trace"], self.baseline["trace"], strict=True):
            self.assertEqual(smaller["id"], larger["id"])
            for measured, previous in zip(smaller["locations"]["buttons"], larger["locations"]["buttons"], strict=True):
                self.assertEqual((measured["label"], measured["selected"]), (previous["label"], previous["selected"]))
                for name in ("glyph_bounds", "plate_bounds"):
                    self.assertEqual([value + offset for value, offset in zip(measured[name], (224, 168, 224, 168))],
                                     previous[name])
                count += 1
        self.assertEqual(count, 33)

    def test_location_index_retains_small_viewport_pixels(self):
        indexed = list(walk_geometry(self.original, ("rectangle",)))
        self.assertEqual(len(indexed), 66)
        self.assertTrue(all(row[4] == VIEWPORT_SPACE and row[5][2] <= 800 and row[5][3] <= 600 for row in indexed))
        self.assertTrue(any(row[2:] == ("START GAME", "main", VIEWPORT_SPACE, [460, 101, 747, 135]) for row in indexed))

    def test_index_filters_actual_viewports_and_preserves_size_on_rows(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--edition", "classic", "--viewport", "800x600",
                                   "--case", "classic-title-and-map-type-800-by-600",
                                   "--checkpoint", "map-type"]), 0)
        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(rows), 10)
        self.assertTrue(all(row["case"] == "classic-title-and-map-type-800-by-600" and
                            row["viewport_size"] == [800, 600] for row in rows))
