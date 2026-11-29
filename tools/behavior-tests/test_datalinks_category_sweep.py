"""Verify original native and painted Datalinks category navigation."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/datalinks-category-sweep.json"
RECORD = UI / "observations/smacx-gog-2.0-datalinks-category-sweep.json"
WIDGETS = UI / "observations/smacx-gog-2.0-datalinks-widget-tree.json"


class DatalinksCategorySweepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cls.suite).values()
        cls.trace = cls.output["trace"]
        cls.categories = cls.trace[1:-1]

    def test_two_fresh_originals_exercise_every_observed_lower_hud_category(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], "ui.datalinks_category_sweep.v1")
        self.assertEqual(len(self.trace), 18)
        categories = self.suite["cases"][0]["input"]["categories"]
        self.assertEqual([point["paint"]["library"]["title"] for point in self.categories], categories)
        native_order = [*range(8), *range(15, 7, -1)]
        self.assertEqual([point["dialog"]["category"] for point in self.categories], native_order)
        prior = read_json(WIDGETS)["observations"][0]["output"]
        self.assertEqual(self.output["world"], prior["world"])
        self.assertIsNone(self.trace[-1]["paint"])
        self.assertEqual(self.trace[-1]["registry"]["modal_state"], 0)

    def test_list_row_slots_and_scrollbars_are_distinct_from_entry_count(self):
        counts = [51, 15, 389, 22, 9, 4, 25, 14, 7, 91, 10, 20, 37, 47, 25, 27]
        for point, count in zip(self.categories, counts, strict=True):
            with self.subTest(category=point["paint"]["library"]["title"]):
                native = point["dialog"]["list"]
                self.assertEqual(native, {"top": 0, "visible_row_slots": 26, "count": count})
                scroll = [row for row in point["registry"]["content"]["widgets"]
                          if row["id"] == "library-scroll" and row["subtree_visible"]]
                self.assertEqual(bool(scroll), count > 26)
                library = point["paint"]["library"]
                self.assertEqual({name for name in library if name.startswith("scroll_")},
                                 {"scroll_up", "scroll_down", "scroll_thumb"} if count > 26 else set())

    def test_original_category_entry_uses_real_default_article_and_heading_glyphs(self):
        articles = [
            "ALTITUDE", "BUREAUCRACY", "AAA TRACKING", "ALIEN ARTIFACT", "COPTER", "FISSION PLANT", "CHAOS GUN",
            "ANTIMATTER PLATE", "GAIA'S STEPDAUGHTERS", "ADAPTIVE DOCTRINE", "ECONOMY", "POLITICS",
            "THE ASCENT TO TRANSCENDENCE", "AEROSPACE COMPLEX", "BUILD MAG TUBE", "AAA TRACKING",
        ]
        self.assertEqual([point["paint"]["article"]["title"] for point in self.categories], articles)
        self.assertEqual(self.trace[0]["paint"]["article"]["title"], "ZONE OF CONTROL")
        weapons = self.categories[6]["paint"]["library"]
        self.assertEqual(weapons["title_bounds"], [152, 42, 328, 52])
        self.assertEqual(weapons["title"], "WEAPONS AND MODULES")

    def test_native_categories_and_painted_elements_have_original_locations(self):
        for point in self.categories:
            tab, = [control for control in point["paint"]["category_controls"] if control["selected"]]
            target = f"category-{tab['column']}-{tab['row']}"
            self.assertEqual(target, point["id"])
            native, = [widget for widget in point["registry"]["lower_hud_widgets"] if widget["id"] == target]
            self.assertTrue(native["selected"])
            self.assertEqual(tab["bounds"], native["viewport_bounds"])
        geometry = [entry for entry in walk_geometry(self.output, ("rectangle",)) if entry[3] == "category-1-7"]
        self.assertTrue(any(row[1][-1] == "scroll_up" and row[4] == VIEWPORT_SPACE for row in geometry))
        self.assertTrue(any(row[2] == "SPECIAL ABILITIES" and row[4] == VIEWPORT_SPACE for row in geometry))
