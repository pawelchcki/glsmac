"""Verify the original gameplay menu's complete first-city painted row trace."""

from collections import Counter
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")
HEADERS = ["GAME", "HQ", "NETWORK", "MAP", "ACTION", "TERRAFORM", "SCENARIO", "EDIT MAP", "HELP"]
CHILDREN = [
    ("game", [140, 362, 421, 662], 15),
    ("hq", [140, 380, 423, 740], 18),
    ("network", [140, 398, 396, 598], 10),
    ("map", [140, 1, 453, 481], 24),
    ("action", [140, 1, 418, 461], 23),
    ("terraform", [140, 1, 450, 481], 24),
    ("scenario", [140, 1, 427, 681], 34),
    ("edit-map", [140, 1, 475, 721], 36),
    ("help", [140, 1, 416, 541], 27),
]


class IngameMenuLocationsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/ingame-menu-locations.json")
        cls.record = read_json(UI / "observations/smacx-gog-2.0-ingame-menu-locations.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]

    def test_actual_category_and_dismissal_lifecycle(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual([state["id"] for state in self.trace],
                         ["first-city", "menu-open"] + [name for name, _, _ in CHILDREN]
                         + ["child-dismissed", "menu-dismissed"])
        for frame in (self.trace[0], self.trace[-1]):
            self.assertEqual(frame["headers"], [])
            self.assertIsNone(frame["menu_bounds"])
            self.assertIsNone(frame["child"])
        first, after = self.trace[1], self.trace[-2]
        self.assertIsNone(first["child"])
        self.assertIsNone(after["child"])
        self.assertEqual(first["headers"], after["headers"])
        self.assertEqual(first["menu_bounds"], after["menu_bounds"])

    def test_all_category_clicks_bind_to_visible_labels(self):
        inputs = self.case["input"]["steps"][2:11]
        for index, (input_step, frame) in enumerate(zip(inputs, self.trace[2:11], strict=True)):
            labels = [header["label"] for header in frame["headers"]]
            self.assertEqual(labels, HEADERS)
            self.assertEqual([header["index"] for header in frame["headers"] if header["active"]], [index])
            self.assertEqual(frame["child"]["parent_index"], index)
            x, y = input_step["click"]
            l, t, r, b = frame["headers"][index]["bounds"]
            self.assertTrue(l <= x < r and t <= y < b)

    def test_all_child_rows_have_measured_pitch_and_paint(self):
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(self.output["size"], [1024, 768])
        tally = Counter()
        right_glyph_count = 0
        for frame, (name, bounds, count) in zip(self.trace[2:11], CHILDREN, strict=True):
            with self.subTest(category=name):
                child = frame["child"]
                self.assertEqual(child["bounds"], bounds)
                self.assertEqual(len(child["rows"]), count)
                left, top, right, _ = bounds
                for index, row in enumerate(child["rows"]):
                    y = top + 20 * index
                    self.assertEqual(row["index"], index)
                    self.assertEqual(row["bounds"], [left, y, right, y + 20])
                    tally[row.get("tone", "separator")] += 1
                    if row.get("separator"):
                        self.assertIsNone(row["glyph_bounds"])
                        self.assertIsNone(row["right_glyph_bounds"])
                        continue
                    x1, y1, x2, y2 = row["glyph_bounds"]
                    self.assertTrue(left <= x1 < x2 <= right)
                    self.assertTrue(y <= y1 < y2 <= y + 20)
                    if row["right_glyph_bounds"]:
                        a, b, c, d = row["right_glyph_bounds"]
                        self.assertTrue(x1 < a < c <= x2 and y1 <= b < d <= y2)
                        right_glyph_count += 1
        self.assertEqual(tally, {"light": 96, "dark": 74, "separator": 41})
        self.assertEqual(right_glyph_count, 134)

    def test_stock_context_observes_all_factions(self):
        world = self.output["world"]
        owners = set(range(1, 8))
        self.assertEqual(world["turn"], 1)
        self.assertEqual(world["map"], {"width": 40, "height": 80})
        self.assertEqual({player["id"] for player in world["players"]}, owners)
        for group in ("bases", "units"):
            self.assertEqual(len(world[group]), 7)
            self.assertEqual({actor["owner"] for actor in world[group]}, owners)
        terraform = self.trace[7]["child"]["rows"]
        self.assertTrue(all(row.get("tone") == "dark" for row in terraform if "label" in row))


if __name__ == "__main__":
    unittest.main()
