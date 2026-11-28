"""Verify repeat-backed classic Secret Project Reports and Satellite Survey evidence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicProjectOrbitalReportsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-project-orbital-reports.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-project-orbital-reports.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside_action(self, identity, bounds):
        x, y = self.steps[identity]["clicks"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, identity)

    def test_classic_fingerprint_landing_and_two_matching_runs(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
            read_json(UI / "cases/classic-landing-locations.json"),
        )[self.case["input"]["prefix"]]
        self.assertEqual(self.output["prefix"], prefix)
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(len(self.trace), 20)
        menu = {row["label"]: row["bounds"] for row in self.points["headquarters"]["child"]["rows"]
                if row.get("label")}
        self.assertEqual(menu["SECRET PROJECT DATA..."], [140, 580, 423, 600])
        self.assertEqual(menu["ORBITAL AND SPACE STATUS..."], [140, 600, 423, 620])
        self.inside_action("empty-projects", menu["SECRET PROJECT DATA..."])
        self.inside_action("weather-building", menu["SECRET PROJECT DATA..."])

    def test_empty_projects_orbital_tabs_and_empty_targets(self):
        projects = self.points["empty-projects"]
        summary = self.points["satellite-summary"]
        attack = self.points["orbital-attack-view"]
        self.assertEqual(projects["title"], {"label": "GAIAN SECRET PROJECT REPORTS", "bounds": [398, 13, 626, 24]})
        self.assertEqual(projects["panes"], {"heading": [190, 6, 834, 30], "main": [190, 29, 834, 503],
                                           "footer": [262, 507, 762, 533], "summary": [266, 581, 759, 679]})
        self.assertEqual(projects["rows"], [])
        self.assertEqual(projects, self.points["empty-project-click"])
        for report, icon in ((projects, 3), (summary, 4), (attack, 4)):
            self.assertEqual([item["index"] for item in report["report_icons"]], list(range(7)))
            self.assertEqual([item["index"] for item in report["report_icons"] if item["selected"]], [icon])
            self.assertIn("M.Y. 2101", report["summary"]["title"]["label"])
        self.inside_action("satellite-summary", projects["report_icons"][4]["bounds"])
        self.assertEqual(summary["spaceflight_prerequisite"], {
            "label": "ORBITAL SPACEFLIGHT NOT YET ACHIEVED.", "bounds": [404, 249, 616, 263],
        })
        self.assertEqual({name: len(item["lines"]) for name, item in summary["explanation"].items()},
                         {"satellite_summary": 9, "defense_pods": 5})
        self.assertEqual([(tab["id"], tab["bounds"], tab["selected"]) for tab in summary["tabs"]], [
            ("satellite-summary", [193, 31, 511, 51], True),
            ("orbital-attack-view", [513, 31, 831, 51], False),
        ])
        self.inside_action("orbital-attack-view", summary["tabs"][1]["bounds"])
        self.assertEqual([tab["id"] for tab in attack["tabs"] if tab["selected"]], ["orbital-attack-view"])
        self.assertEqual(attack["orbital_view"], {"frame": [224, 169, 800, 379], "globe": [455, 217, 569, 331]})
        self.assertEqual([panel["title"]["label"] for panel in attack["target_panels"].values()],
                         ["SELECT FACTION TARGET", "SELECT SATELLITE TARGET"])
        for stage, target in (("empty-faction-target", "faction"), ("empty-satellite-target", "satellite")):
            self.assertEqual(attack["target_panels"][target]["rows"], [])
            self.inside_action(stage, attack["target_panels"][target]["frame"])
            self.assertEqual(attack, self.points[stage])
        self.inside_action("satellite-summary-restored", attack["tabs"][0]["bounds"])
        self.assertEqual(summary, self.points["satellite-summary-restored"])
        self.assertEqual(summary, self.points["satellite-after-building"])

    def test_weather_paradigm_start_row_selection_and_restore(self):
        before = self.points["city-open"]
        pending = self.points["production-open"]
        focused = self.points["weather-focused"]
        after = self.points["weather-confirmed"]
        self.assertEqual(before["project"]["label"], "FORMERS")
        self.inside_action("production-open", before["controls"]["change-production"])
        self.assertEqual((pending["selected_index"], focused["selected_index"]), (2, 4))
        self.assertEqual(len(focused["cards"]), 20)
        card = focused["cards"][4]
        self.assertEqual(card["option"]["id"], "weather-paradigm")
        self.assertEqual(card["focus_outline"], [717, 70, 847, 173])
        self.assertEqual(len(card["option"]["detail_bounds"]), 1)
        self.assertEqual(len(focused["cards"][3]["option"]["detail_bounds"]), 2)
        self.inside_action("weather-focused", card["bounds"])
        self.inside_action("weather-confirmed", focused["buttons"]["ok"]["bounds"])
        self.assertEqual([line["label"] for line in after["project"]], ["THE WEATHER", "PARADIGM"])
        self.assertTrue(after["forecast_visible"])
        self.inside_action("map-project-started", after["controls"]["ok"])
        building = self.points["weather-building"]
        selected = self.points["weather-selected"]
        row, = building["rows"]
        self.assertEqual(row["bounds"], [193, 31, 511, 85])
        self.assertEqual(row["icon"], [196, 33, 246, 83])
        self.assertEqual([row[key]["label"] for key in ("title", "base", "status")],
                         ["THE WEATHER PARADIGM", "GAIA'S LANDING", "UNDER CONSTRUCTION"])
        self.inside_action("weather-selected", row["bounds"])
        self.assertEqual(selected["rows"], [{**row, "selected": True}])
        self.assertFalse(row["selected"])
        self.assertEqual(len(building["description"]["lines"]), 2)
        self.assertEqual(len(selected["description"]["lines"]), 6)
        self.assertTrue(selected["locator"]["viewport_outline_visible"])
        self.assertTrue(selected["locator"]["city_marker_observed"])
        self.assertEqual(selected["locator"]["map_frame"], [784, 595, 1015, 723])
        self.inside_action("weather-report-restored", self.points["satellite-after-building"]["report_icons"][3]["bounds"])
        self.assertEqual(building, self.points["weather-report-restored"])

    def test_return_to_map_preserves_observed_tile_and_treasury(self):
        final = self.points["weather-report-restored"]
        close, = [item for item in final["buttons"] if item["id"] == "close"]
        self.assertEqual(close["bounds"], [513, 510, 759, 530])
        self.inside_action("map-restored", close["bounds"])
        for identity in ("map-before-production", "map-project-started", "map-restored"):
            self.assertEqual(self.points[identity]["labels"][0]["label"], "MISSION YEAR 2101")
        self.assertEqual(self.trace[-1]["energy"], self.output["opening_energy"])
        self.assertEqual(self.trace[-1]["energy"], final["campaign_footer"]["energy"])
        self.assertEqual(self.output["preserved"], {"treasury": True, "tile_panel_paint": True,
                                                    "picker_forecasts_on_focus": True})


if __name__ == "__main__":
    unittest.main()
