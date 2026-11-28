"""Verify repeat-backed classic original Base Operations report evidence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicBaseOperationsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-base-operations.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-base-operations.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside_action(self, identity, bounds):
        action = self.steps[identity]
        x, y = action["double"] if "double" in action else action["clicks"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, identity)

    def test_original_landing_prefix_and_repeatable_route(self):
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
        self.assertEqual(len(self.trace), 13)
        command, = [row for row in self.points["headquarters"]["child"]["rows"]
                    if row.get("label") == "BASE OPERATIONS STATUS..."]
        self.assertEqual(command["bounds"], [140, 560, 423, 580])
        self.inside_action("production-open", command["bounds"])

    def test_upper_tabs_and_original_city_row_paint(self):
        base = self.points["production-open"]
        self.assertEqual(base["title"], {"label": "GAIAN BASE OPERATIONS", "bounds": [427, 13, 596, 24]})
        self.assertEqual(base["panes"]["production-list"], [190, 56, 834, 503])
        controls = {item["id"]: item["bounds"] for item in base["controls"]}
        self.assertEqual(controls, {"production": [193, 31, 403, 51], "citizens": [405, 31, 617, 51],
                                    "garrison": [619, 31, 831, 51], "datalinks": [265, 510, 511, 530],
                                    "close": [513, 510, 759, 530]})
        for point in (item for item in self.trace if item["view"] == "report"):
            with self.subTest(checkpoint=point["id"]):
                paint = point["paint"]
                selected = self.steps[point["id"]]["tab"]
                self.assertEqual([item["id"] for item in paint["controls"] if item.get("selected")], [selected])
                self.assertEqual(paint["row"]["city"],
                                 {"label": "GAIA'S LANDING", "bounds": [240, 65, 330, 74]})
                self.assertEqual(paint["row"]["outline_bounds"], [193, 59, 831, 99])
                self.assertEqual(paint["row"]["city_icon"], [196, 67, 230, 92])
                icons = paint["report_icons"]
                self.assertEqual([item["index"] for item in icons], list(range(7)))
                self.assertEqual([item["index"] for item in icons if item["selected"]], [2])
        self.inside_action("citizens", controls["citizens"])
        self.inside_action("garrison", controls["garrison"])
        self.inside_action("production-restored", controls["production"])
        self.assertEqual(base["row"]["project"], {"label": "FORMERS", "bounds": [493, 74, 539, 83]})
        self.assertEqual(base["row"]["project_cost"], 20)
        self.assertEqual(base["row"]["turns_label"], {"label": "TURNS:", "bounds": [780, 75, 813, 83]})
        self.assertEqual(self.points["citizens"]["row"]["citizen_portrait"], [799, 60, 829, 98])
        self.assertEqual(self.points["garrison"]["row"]["garrison_sprite"], [794, 61, 816, 85])

    def test_lower_tabs_governor_select_all_and_locator(self):
        opening = self.points["production-open"]
        all_selected = self.points["select-all"]
        located = self.points["locate-city"]
        lower = opening["lower_panel"]
        buttons = lower["governor_buttons"]
        self.assertEqual([item["label"]["text"] for item in buttons], [
            "SELECT ALL", "SET TO EXPLORE", "SET TO DISCOVER", "SET TO BUILD",
            "SET TO CONQUER", "ADVANCED SETTINGS", "TURN GOVERNOR OFF",
        ])
        self.assertEqual([item["bounds"] for item in buttons],
                         [[13, y, 236, y + 20] for y in range(602, 735, 22)])
        self.inside_action("select-all", buttons[0]["bounds"])
        self.inside_action("locate-city", all_selected["row"]["outline_bounds"])
        self.assertEqual([(item["row"]["selected"], item["base_locator"]["selection_outline"])
                          for item in (opening, all_selected, located)],
                         [(False, False), (True, False), (True, True)])
        self.assertEqual(located["base_locator"]["map_frame"], [784, 595, 1015, 723])
        best = self.points["best-bases"]["lower_panel"]
        self.assertEqual([item["id"] for item in lower["tabs"] if item["selected"]], ["governor"])
        self.assertEqual([item["id"] for item in best["tabs"] if item["selected"]], ["best-bases"])
        self.inside_action("best-bases", lower["tabs"][1]["bounds"])
        self.inside_action("governor-restored", best["tabs"][0]["bounds"])
        self.assertEqual(self.points["governor-restored"]["lower_panel"], lower)
        self.assertEqual([item["category"]["label"] for item in best["best_bases"]], [
            "MINERALS:", "NUTRIENT:", "ENERGY RESERVES:", "LAB OUTPUT:", "PSYCH OUTPUT:",
            "POPULATION:", "GARRISON:", "INFRASTRUCTURE:",
        ])
        self.assertEqual([item["base"] for item in best["best_bases"]],
                         [{"label": "GAIA'S LANDING", "bounds": [154, y, 235, y + 10]} for y in range(608, 728, 17)])

    def test_city_tour_return_report_and_preserved_values(self):
        production = self.points["production-restored"]
        returned = self.points["report-restored"]
        tour, city = self.points["city-tour"], self.points["city-open"]
        self.inside_action("city-tour", production["row"]["outline_bounds"])
        self.inside_action("city-open", tour["guide"]["buttons"]["tour-close"]["plate_bounds"])
        self.assertEqual(tour["title"], {"label": "GAIA'S LANDING", "bounds": [401, 590, 623, 614]})
        self.assertEqual(city["title"], tour["title"])
        self.assertEqual(city["selected_tab"], "resource-tab")
        self.assertEqual(city["project"]["label"], "FORMERS")
        self.assertEqual(self.steps["report-restored"]["key"], "Escape")
        self.assertEqual(returned, production)
        self.assertEqual(returned, self.points["locate-city"])
        self.assertEqual(returned["summary"]["reserves_label"],
                         {"label": "ENERGY RESERVES:", "bounds": [491, 606, 594, 613]})
        self.assertEqual(returned["campaign_footer"]["globe"], [904, 725, 958, 757])
        self.assertEqual(returned["campaign_footer"]["map_display"], [960, 726, 1014, 757])
        close, = [control for control in returned["controls"] if control["id"] == "close"]
        self.inside_action("map-restored", close["bounds"])
        self.assertEqual(self.points["map-restored"]["labels"][0], returned["campaign_footer"]["year"])
        self.assertEqual(self.trace[-1]["energy"], self.output["opening_energy"])
        self.assertEqual(self.trace[-1]["energy"], returned["campaign_footer"]["energy"])
        self.assertEqual(self.output["preserved"], {"production_progress": True, "treasury": True,
                                                    "locator_position": True})


if __name__ == "__main__":
    unittest.main()
