"""Verify the original Energy Banks layout and native first-turn reserve change."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")


class EnergyBanksLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/energy-banks-locations.json")
        cls.record = read_json(UI / "observations/smacx-gog-2.0-energy-banks-locations.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]

    def test_repeat_and_actual_report_lifecycle(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual([point["id"] for point in self.trace], [
            "first-city", "first-budget", "first-budget-closed", "scout-held",
            "second-year", "second-budget", "second-budget-closed",
        ])
        self.assertEqual([point["world"]["turn"] for point in self.trace], [1] * 4 + [2] * 3)
        self.assertEqual([point["report"] is not None for point in self.trace],
                         [False, True, False, False, False, True, False])
        for phase in (self.trace[:3], self.trace[4:]):
            self.assertTrue(all(point["world"] == phase[0]["world"] for point in phase))
            self.assertTrue(all(point["reserves"] == phase[0]["reserves"] for point in phase))

    def test_visible_reserves_match_the_original_all_faction_counters(self):
        before = {"1": 11, "2": 10, "3": 10, "4": 110, "5": 10, "6": 10, "7": 10}
        after = {"1": 12, "2": 10, "3": 11, "4": 111, "5": 11, "6": 11, "7": 11}
        self.assertEqual([point["reserves"] for point in self.trace], [before] * 4 + [after] * 3)
        for index, year in ((1, 2101), (5, 2102)):
            point = self.trace[index]
            self.assertEqual(point["report"]["budget_values"], {"reserves": point["reserves"]["1"]})
            elements = point["report"]["elements"]
            self.assertEqual(int(elements["reserves-value"]["text"]), point["reserves"]["1"])
            self.assertIn(str(year), elements["allocation-title"]["text"])
        owners = set(range(1, 8))
        for point in self.trace:
            world = point["world"]
            self.assertEqual({row["id"] for row in world["players"]}, owners)
            for group in ("bases", "units"):
                self.assertEqual(len(world[group]), 7)
                self.assertEqual({actor["owner"] for actor in world[group]}, owners)

    def test_budget_panes_values_and_controls_have_measured_locations(self):
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(self.output["size"], [1024, 768])
        before, after = (self.trace[index]["report"]["elements"] for index in (1, 5))
        self.assertEqual(set(before), set(after))
        self.assertEqual(len(before), 46)
        self.assertEqual({key for key in before if before[key] != after[key]}, {"reserves-value", "allocation-title"})
        for identity, bounds in {
            "report-frame": [190, 6, 834, 503], "header-frame": [193, 9, 831, 29],
            "summary-pane": [193, 54, 511, 500], "base-budget-pane": [514, 54, 831, 500],
            "expenditures-pane": [7, 570, 242, 760], "maintenance-pane": [782, 570, 1017, 760],
            "reserves-value": [492, 62, 504, 71], "report-icon-1": [304, 714, 332, 748],
            "datalinks": [265, 510, 511, 530], "close": [513, 510, 759, 530],
        }.items():
            self.assertEqual(before[identity]["bounds"], bounds)
            self.assertEqual(after[identity]["bounds"], bounds)
        for elements in (before, after):
            for element in elements.values():
                left, top, right, bottom = element["bounds"]
                self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)


if __name__ == "__main__":
    unittest.main()
