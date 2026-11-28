"""Check real original production tooltip geometry and the hover lifecycle."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")


def recorded(name):
    request = read_json(UI / "cases" / f"{name}.json")
    record = read_json(UI / "observations" / f"smacx-gog-2.0-{name}.json")
    output, = validate_observations(record, request).values()
    return record, output


class FirstCityTooltipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.output = recorded("first-city-tooltips")
        cls.points = {point["id"]: point for point in cls.output["trace"]}

    def test_native_original_stock_city_and_player_state(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.first_city_tooltips.v1")
        self.assertEqual((self.output["space"], self.output["size"]), ("viewport-pixels-top-left", [1024, 768]))
        _, hurry = recorded("first-city-hurry")
        self.assertEqual(self.output["world"], hurry["initial_world"])
        self.assertEqual(self.output["native_city"], {key: hurry["trace"][0][key] for key in (
            "energy", "modal_state", "project_id", "raw_minerals",
        )})
        self.assertTrue(self.output["returned_to_map"])

    def test_tooltips_appear_and_clear_at_each_real_pointer_location(self):
        self.assertEqual(list(self.points), ["outside", "hover-hurry", "leave-hurry", "hover-change", "leave-change"])
        base = self.points["outside"]
        self.assertIsNone(base["tooltip"])
        self.assertEqual(self.points["leave-hurry"], {**base, "id": "leave-hurry"})
        self.assertEqual(self.points["leave-change"], {**base, "id": "leave-change"})
        for identity, control in (("hover-hurry", "hurry"), ("hover-change", "change")):
            point = self.points[identity]
            x, y = point["pointer"]
            left, top, right, bottom = base["controls"][control]
            self.assertTrue(left <= x < right and top <= y < bottom)
            tip = point["tooltip"]
            self.assertLessEqual(tip["bounds"][3], top)
            self.assertLess(tip["bounds"][0], x)
            self.assertGreater(tip["bounds"][2], x)

    def test_hurry_tooltip_covers_the_lower_twelve_pixels_of_change(self):
        before = self.points["outside"]["controls"]
        self.assertEqual(before, {"change": [139, 714, 237, 734], "hurry": [139, 736, 237, 756]})
        hurry = self.points["hover-hurry"]
        change = self.points["hover-change"]
        self.assertEqual(hurry["tooltip"], {
            "bounds": [104, 722, 271, 736], "glyph_bounds": [108, 725, 270, 735],
            "observed_prefix": "HURRIES THIS BASE'S",
        })
        self.assertEqual(change["tooltip"], {
            "bounds": [80, 700, 295, 714], "glyph_bounds": [84, 703, 294, 713],
            "observed_prefix": "CHANGES THIS BASE'S PRODUCTION ORDERS",
        })
        self.assertEqual(hurry["controls"], {**before, "change": [139, 714, 237, 722]})
        self.assertEqual(change["controls"], before)
