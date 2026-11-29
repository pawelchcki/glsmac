"""Check original compact Laboratory, Base Operations and contextual Datalinks."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/crossfire-report-navigation.json"
OBSERVATIONS = UI / "observations"


class CrossfireReportNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-report-navigation.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {point["id"]: point for point in cls.output["trace"]}
        original_icons, = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-report-icons.json")["observations"]
        cls.icon_route = original_icons["output"]
        cls.prior = {item["id"]: item["locations"] for item in cls.icon_route["trace"]}

    def view(self, phase):
        return self.trace[phase]["locations"]

    def elements(self, phase):
        return {row["id"]: row for row in self.view(phase)["elements"]}

    def test_repeat_and_shared_stock_original_opening(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["contract"], "ui.crossfire_report_navigation.v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])
        self.assertEqual(len(self.trace), 19)
        world = self.output["world"]
        self.assertEqual(world, self.icon_route["world"])
        self.assertEqual(self.output["energy_reserves"], self.icon_route["energy_reserves"])
        self.assertEqual([row["id"] for row in world["players"]], list(range(1, 8)))
        self.assertEqual([len(world[kind]) for kind in ("bases", "units")], [7, 7])
        for identity in ("map", "menu", "headquarters", "map-return"):
            self.assertEqual(self.view(identity), self.prior[identity])

    def test_laboratory_tab_swaps_the_visible_list_and_preserves_the_card(self):
        tech = self.view("lab")
        bases = self.view("lab-bases")
        self.assertEqual((tech["tab"], bases["tab"]), ("technology", "bases"))
        self.assertEqual(tech["card"], "BIOGENETICS")
        previous_card = next(row["label"] for row in self.prior["laboratory"]["elements"]
                             if row["id"] == "technology-title")
        self.assertEqual(previous_card, "CENTAURI ECOLOGY")
        card = self.elements("lab")["technology-card"]
        self.assertEqual(card, self.elements("lab-bases")["technology-card"])
        self.assertEqual(card["bounds"], [302, 122, 500, 283])
        self.assertEqual(self.elements("lab")["owned-technology"]["label"], "CENTAURI ECOLOGY")
        self.assertNotIn("owned-technology", self.elements("lab-bases"))
        self.assertEqual(self.elements("lab-bases")["laboratory-base"]["label"], "GAIA'S LANDING")
        output = self.elements("lab-bases")["base-lab-output"]
        self.assertEqual((output["label"], output["bounds"]), ("+1 (1)/YEAR", [177, 441, 234, 451]))
        self.assertTrue(self.elements("lab")["technology"]["selected"])
        self.assertTrue(self.elements("lab-bases")["bases"]["selected"])
        for identity in ("lab-tech", "lab-after-base"):
            self.assertEqual(self.view(identity), tech)

    def test_base_operations_switches_visible_rows_and_lower_tab_independently(self):
        for phase, tab, lower in (
            ("base-production", "production", "governor"),
            ("base-citizens", "citizens", "governor"),
            ("base-garrison", "garrison", "governor"),
            ("base-best", "garrison", "best-bases"),
            ("base-governor", "garrison", "governor"),
            ("base-production-return", "production", "governor"),
        ):
            with self.subTest(phase=phase):
                view = self.view(phase)
                self.assertEqual((view["tab"], view["lower_tab"]), (tab, lower))
                self.assertEqual([row["id"] for row in view["elements"] if row.get("selected")], [tab, lower])
                self.assertEqual([icon["index"] for icon in view["report_icons"] if icon["selected"]], [2])
                self.assertEqual(self.elements(phase)["base-name"]["label"], "GAIA'S LANDING")
        self.assertEqual(self.view("base-production"), self.view("base-production-return"))
        self.assertEqual(self.view("base-garrison"), self.view("base-governor"))
        self.assertEqual(self.elements("base-production")["build-progress"]["label"], "(9/16) TURNS: 7")
        self.assertEqual(self.elements("base-citizens")["citizen-portrait"]["bounds"], [687, 72, 717, 110])
        self.assertEqual(self.elements("base-garrison")["garrison-scout"]["bounds"], [682, 73, 704, 97])
        ranks = self.elements("base-best")
        self.assertEqual([ranks[f"rank-{i}"]["label"] for i in range(8)], [
            "MINERALS:", "NUTRIENT:", "ENERGY RESERVES:", "LAB OUTPUT:", "PSYCH OUTPUT:",
            "POPULATION:", "GARRISON:", "INFRASTRUCTURE:",
        ])
        self.assertTrue(all(ranks[f"rank-base-{i}"]["label"] == "GAIA'S LANDING" for i in range(8)))

    def test_contextual_datalinks_follows_link_and_back_in_the_original_history(self):
        segments = (
            ("biogenetics-in-datalinks", 0, 0, [140000], "BIOGENETICS", [33, 186, 207, 200]),
            ("gene-splicing", 49, 14, [140000, 140049], "GENE SPLICING", [33, 298, 207, 312]),
            ("back-to-biogenetics", 0, 11, [140000], "BIOGENETICS", [33, 32, 207, 46]),
        )
        for phase, article, top, history, title, bounds in segments:
            with self.subTest(phase=phase):
                native = self.trace[phase]["datalinks_native"]
                self.assertEqual(native, {"visible": True, "category": 14, "article": article,
                                          "history": history, "list_updating": 0,
                                          "list": {"top": top, "visible_rows": 20, "count": 86}})
                view = self.view(phase)
                self.assertEqual(view["article"]["title"]["label"], title)
                self.assertEqual(view["library"]["selected_row"]["label"], title)
                self.assertEqual(view["library"]["selected_row"]["highlight_bounds"], bounds)
                self.assertEqual(len(view["category_controls"]), 16)
                self.assertEqual([row["label"] for row in view["category_controls"] if row["selected"]],
                                 ["TECH ADVANCES"])
                self.assertEqual(view["footer"]["back"]["bounds"], [152, 334, 398, 354])
                self.assertEqual(view["footer"]["exit"]["bounds"], [402, 334, 648, 354])
        self.assertEqual(self.trace["gene-splicing"]["action"], {"target": "gene-splicing", "position": [687, 217]})
        self.assertEqual(self.trace["back-to-biogenetics"]["action"], {"target": "back", "position": [275, 344]})

    def test_exit_reopens_technology_before_original_close_returns_to_map(self):
        self.assertEqual(self.view("lab-bases-for-datalinks")["tab"], "bases")
        self.assertEqual(self.trace["exit-to-lab"]["action"], {"target": "exit", "position": [525, 344]})
        self.assertEqual(self.trace["exit-to-lab"]["datalinks_native"], {"visible": False})
        self.assertEqual(self.view("exit-to-lab"), self.view("lab"))
        self.assertEqual(self.trace["map-return"]["action"], {"target": "close", "position": [524, 352]})
        self.assertEqual(self.trace["map-return"]["datalinks_native"], {"visible": False})
        self.assertEqual(self.view("map-return"), self.view("map"))
        self.assertEqual(self.view("map-return")["year"]["label"], "MISSION YEAR 2101")

    def test_all_measured_viewport_rectangles_are_in_bounds(self):
        rectangles = list(walk_geometry(self.output, ("rectangle",)))
        self.assertEqual(len(rectangles), 905)
        for _, _, _, phase, space, (x1, y1, x2, y2) in rectangles:
            self.assertIn(phase, self.trace)
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= x1 < x2 <= 800 and 0 <= y1 < y2 <= 600)
