"""Check original Governor mode locations and immediate project selection."""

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


class FirstCityGovernorModesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.output = evidence("first-city-governor-modes")
        cls.points = {point["id"]: point for point in cls.output["trace"]}

    def test_original_repeat_and_seven_faction_baseline(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.first_city_governor_modes.v1")
        self.assertEqual((self.output["space"], self.output["size"]), ("viewport-pixels-top-left", [1024, 768]))
        _, prior = evidence("first-city-hurry")
        self.assertEqual(self.output["world"], prior["initial_world"])
        self.assertEqual(list(self.points), [
            "start-map", "city-open", "main-off", "main-on", "select-explore", "select-discover", "select-build",
            "select-conquer", "disable-conquer", "return-map",
        ])

    def test_all_four_actual_project_choices_match_native_and_paint(self):
        expected = [
            ("select-explore", "explore", 0x81, 0, "COLONY POD", 15),
            ("select-discover", "discover", 0x82, 1, "FORMERS", 7),
            ("select-build", "build", 0x84, 1, "FORMERS", 7),
            ("select-conquer", "conquer", 0x88, 2, "SCOUT PATROL", 0),
        ]
        for name, mode, native, project, label, turns in expected:
            step = self.points[name]
            self.assertEqual(step["native_city"], {"governor_byte": native, "project_id": project, "minerals": 9,
                                                   "queue_size": 0, "modal_state": 0})
            paint = step["paint"]
            self.assertEqual((paint["highlighted_mode"], paint["production"], paint["turns"]), (mode, label, turns))
            x, y = step["action"]
            left, top, right, bottom = paint["controls"][f"governor-{mode}"]["painted_bounds"]
            self.assertTrue(left <= x < right and top <= y < bottom)

    def test_native_toggle_retains_prior_project_and_clears_highlight(self):
        self.assertEqual([point["native_city"]["governor_byte"] for point in self.points.values()],
                         [0xC0, 0xC0, 0x40, 0x80, 0x81, 0x82, 0x84, 0x88, 0x08, 0x08])
        city = self.points["city-open"]["paint"]
        self.assertEqual(self.points["main-off"]["paint"], city)
        self.assertEqual(self.points["main-on"]["paint"], city)
        conquest = self.points["select-conquer"]["paint"]
        self.assertEqual(self.points["disable-conquer"]["paint"], {**conquest, "highlighted_mode": None})
        self.assertEqual(self.points["return-map"]["native_city"], self.points["disable-conquer"]["native_city"])
        self.assertIsNone(self.points["return-map"]["paint"])

    def test_governor_locations_keep_the_independent_native_and_painted_bounds(self):
        _, registry = evidence("base-window-widget-tree")
        before = registry["trace"][1]
        native = {row["id"]: row["viewport_bounds"] for row in before["nodes"] if row["id"].startswith("governor")}
        self.assertEqual(len(native), 7)
        for point in self.points.values():
            if point["paint"] is not None:
                measured = point["paint"]["controls"]
                for name, native_box in native.items():
                    self.assertEqual(measured[name], {"native_bounds": native_box, "painted_bounds": before["paint"][name]})
