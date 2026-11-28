"""Verify classic original Energy Banks and Laboratory report evidence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicHeadquartersReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-hq-reports.json")
        cls.record = read_json(UI / "observations/smac-gog-classic-hq-reports.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside_action(self, identity, bounds):
        x, y = self.steps[identity]["clicks"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, identity)

    def test_classic_executable_landing_and_two_equal_repeats(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        result = validate_observations(read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
                                       read_json(UI / "cases/classic-landing-locations.json"))
        self.assertEqual(self.output["prefix"], result[self.case["input"]["prefix"]])
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.case["input"]["steps"]])
        self.assertEqual(len(self.trace), 9)
        for item in self.trace:
            self.assertEqual(item["size"], [1024, 768])
            self.assertEqual(item["space"], "viewport-pixels-top-left")

    def test_energy_budget_glyphs_and_original_return(self):
        menu = self.points["headquarters"]["paint"]["child"]
        command = next(row for row in menu["rows"] if row.get("label") == "ENERGY BANKS...")
        self.assertEqual(command["bounds"], [140, 520, 423, 540])
        self.inside_action("energy-open", command["bounds"])
        energy = self.points["energy-open"]["paint"]
        self.assertEqual(energy, self.points["energy-returned"]["paint"])
        self.assertEqual({key: row["label"] for key, row in energy["observed_values"].items()}, {
            "total-maintenance": "-0", "total-loan": "0", "headquarters": "0", "total-cost": "0",
        })
        self.assertEqual(len(energy["elements"]), 42)
        self.assertTrue(energy["elements"]["reserves-label"]["bounds"])
        self.assertEqual(energy["elements"]["datalinks"]["bounds"], [265, 510, 511, 530])
        self.assertEqual(energy["elements"]["close"]["bounds"], [513, 510, 759, 530])
        self.inside_action("closed-map", energy["elements"]["close"]["bounds"])

    def test_report_icons_and_lab_tab_switches(self):
        energy = self.points["energy-open"]["paint"]
        lab, bases, restore = (self.points[key]["paint"] for key in ("lab-from-budget", "bases-tab", "technology-tab"))
        for side, selected in ((energy, 1), (lab, 0)):
            icons = side["report_icons"]
            self.assertEqual([item["index"] for item in icons], list(range(7)))
            self.assertEqual([item["index"] for item in icons if item["selected"]], [selected])
        self.inside_action("lab-from-budget", energy["report_icons"][0]["bounds"])
        self.inside_action("energy-returned", lab["report_icons"][1]["bounds"])
        self.inside_action("bases-tab", lab["tabs"]["bases"]["bounds"])
        self.inside_action("technology-tab", bases["tabs"]["technology"]["bounds"])
        self.assertTrue(lab["tabs"]["technology"]["selected"])
        self.assertTrue(bases["tabs"]["bases"]["selected"])
        self.assertEqual(lab["list_row"], {"label": "CENTAURI ECOLOGY", "bounds": [15, 609, 107, 619]})
        self.assertEqual(bases["list_row"], {"label": "GAIA'S LANDING", "bounds": [15, 609, 96, 619]})
        self.assertEqual(bases["graph"], lab["graph"])
        self.assertEqual(restore, lab)

    def test_graph_links_and_opening_readbacks(self):
        start = self.points["lab-from-budget"]["paint"]
        empathy = self.points["empathy-link"]["paint"]
        restored = self.points["ecology-restored"]["paint"]
        for data, title, left, right in ((start, "CENTAURI ECOLOGY", 0, 2), (empathy, "CENTAURI EMPATHY", 2, 1)):
            graph = data["graph"]
            self.assertEqual(graph["card"]["title"]["label"], title)
            self.assertEqual(len(graph["left_links"]), left)
            self.assertEqual(len(graph["right_links"]), right)
            self.assertEqual(len(graph["card"]["detail_lines"]), 5)
            self.assertEqual(data["breakthrough"], {"tech_cost": 13, "accumulated": 0})
            self.assertEqual(data["year_caption"]["label"], "GAIAN LABORATORY SUMMARY, M.Y. 2101")
            self.assertEqual({name: item["label"]["label"] for name, item in data["tech_progress"].items()},
                             {"explore": "EXPLORE 4%", "discover": "DISCOVER 0%", "build": "BUILD 0%", "conquer": "CONQUER 0%"})
        self.inside_action("empathy-link", start["graph"]["right_links"][0]["bounds"])
        self.inside_action("ecology-restored", empathy["graph"]["left_links"][1]["bounds"])
        self.assertEqual(restored, start)
        self.assertEqual(self.output["preserved"], {"budget": True, "laboratory_forecasts": True, "map_reserves": True,
                                                    "map_budget_reserves_agree": True})
        after = self.points["closed-map"]
        self.assertEqual(after["reserve_readback"], self.output["map_reserves_before"])
        self.assertEqual(after["reserve_readback"], {"label": "ENERGY:", "bounds": [789, 743, 828, 754]})
        self.assertEqual(after["paint"]["labels"][0]["label"], "MISSION YEAR 2101")
