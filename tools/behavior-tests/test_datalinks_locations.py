"""Verify original Datalinks category, list, article and history locations."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")
CATEGORIES = [
    "BASIC CONCEPTS", "ADVANCED CONCEPTS", "ALL CATEGORIES", "BASIC UNIT TYPES",
    "CHASSIS TYPES", "REACTOR TYPES", "WEAPONS AND MODULES", "ARMOR TYPES",
    "FACTION PROFILES", "TECH ADVANCES", "SOCIETY EFFECTS", "SOCIETY MODELS",
    "SECRET PROJECTS", "BASE FACILITIES", "TERRAFORMING", "SPECIAL ABILITIES",
]


class DatalinksLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/datalinks-locations.json")
        cls.record = read_json(UI / "observations/smacx-gog-2.0-datalinks-locations.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.panels = [step["panel"] for step in cls.trace[1:-1]]

    def test_original_route_and_history(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual([step["id"] for step in self.trace], [
            "first-city-map", "datalinks-open", "technologies", "adaptive-economics",
            "back-to-doctrine", "back-to-zone", "datalinks-closed",
        ])
        self.assertIsNone(self.trace[0]["panel"])
        self.assertIsNone(self.trace[-1]["panel"])
        self.assertEqual([(panel["library"]["title"], panel["article"]["title"]) for panel in self.panels], [
            ("ALL CATEGORIES", "ZONE OF CONTROL"), ("TECH ADVANCES", "ADAPTIVE DOCTRINE"),
            ("TECH ADVANCES", "ADAPTIVE ECONOMICS"), ("TECH ADVANCES", "ADAPTIVE DOCTRINE"),
            ("BASIC CONCEPTS", "ZONE OF CONTROL"),
        ])
        self.assertEqual(self.panels[1], self.panels[3])
        self.assertEqual(self.panels[0]["article"], self.panels[4]["article"])

    def test_category_controls_and_footer_use_fixed_painted_viewport_locations(self):
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        first = self.panels[0]
        for panel in self.panels:
            buttons = panel["category_controls"]
            self.assertEqual([tab["label"] for tab in buttons], CATEGORIES)
            self.assertEqual([tab["label"] for tab in buttons if tab["selected"]], [panel["library"]["title"]])
            for tab, prior in zip(buttons, first["category_controls"], strict=True):
                self.assertEqual(tab, {**prior, "selected": tab["selected"]})
                x1, y1, x2, y2 = tab["bounds"]
                a, b, c, d = tab["glyph_bounds"]
                self.assertTrue(0 <= x1 <= a < c <= x2 <= 1024 and 0 <= y1 <= b < d <= y2 <= 768)
            self.assertEqual(panel["footer"], first["footer"])
        self.assertEqual(first["footer"]["back"]["bounds"], [264, 502, 510, 522])
        self.assertEqual(first["footer"]["exit"]["bounds"], [514, 502, 760, 522])

    def test_selection_scroll_and_article_card_locations(self):
        library = [panel["library"] for panel in self.panels]
        self.assertEqual([view["selected_rows"] for view in library], [
            [], [[145, 63, 319, 78]], [[145, 78, 319, 94]], [[145, 63, 319, 78]], [[145, 462, 319, 478]],
        ])
        self.assertEqual([view["scroll_thumb"] for view in library],
                         [[320, 84, 338, 102]] * 4 + [[320, 266, 338, 284]])
        first, doctrine, economics = [panel["article"] for panel in self.panels[:3]]
        self.assertEqual(len(first["text_lines"]), 9)
        self.assertEqual(first["quote_lines"], [])
        self.assertIsNone(first["graph"])
        self.assertEqual(doctrine["graph"]["card"], [528, 130, 704, 304])
        self.assertEqual(economics["graph"]["card"], [528, 120, 704, 314])
        for view in (doctrine, economics):
            self.assertEqual(len(view["quote_lines"]), 5)
            diagram = view["graph"]
            self.assertEqual(diagram["left_controls"], [[359, 161, 509, 201], [359, 217, 509, 257]])
            self.assertEqual(diagram["right_controls"], [[724, 189, 874, 229]])
            self.assertEqual(diagram["left_connector"], [513, 181, 528, 237])
            self.assertEqual(diagram["right_connector"], [704, 203, 721, 216])

    def test_all_player_world_is_recorded(self):
        world = self.output["world"]
        self.assertEqual(world["turn"], 1)
        self.assertEqual(world["map"], {"width": 40, "height": 80})
        owners = set(range(1, 8))
        self.assertEqual({row["id"] for row in world["players"]}, owners)
        for group in ("bases", "units"):
            self.assertEqual(len(world[group]), 7)
            self.assertEqual({actor["owner"] for actor in world[group]}, owners)


if __name__ == "__main__":
    unittest.main()
