"""Verify the pinned original compact Headquarters report icon destinations."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/crossfire-report-icons.json"
OBSERVATIONS = UI / "observations"
DESTINATIONS = (
    ("laboratory", "LABORATORY SUMMARY"),
    ("energy-banks", "GAIA'S STEPDAUGHTERS BUDGET"),
    ("base-operations", "GAIAN BASE OPERATIONS"),
    ("secret-projects", "GAIAN SECRET PROJECT REPORTS"),
    ("satellite-survey", "GAIAN SATELLITE SURVEY"),
    ("security-nexus", "GAIAN SECURITY NEXUS"),
    ("score", "GAIAN ALPHA CENTAURI SCORE"),
)


class CrossfireReportIconsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-report-icons.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {point["id"]: point for point in cls.output["trace"]}

    def view(self, phase):
        return self.trace[phase]["locations"]

    def elements(self, phase):
        return {item["id"]: item for item in self.view(phase)["elements"]}

    def assert_inside(self, position, bounds):
        x, y = position
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (position, bounds))

    def test_two_pinned_original_runs_cover_stock_gaian_world_at_800px(self):
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], "ui.crossfire_report_icons.v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        self.assertEqual(len(self.trace), 12)
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])
        compact, = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-city-viewport.json")["observations"]
        self.assertEqual(self.output["world"], compact["output"]["world"])
        world = self.output["world"]
        self.assertEqual(world["turn"], 1)
        self.assertEqual([player["id"] for player in world["players"]], list(range(1, 8)))
        for kind in ("units", "bases"):
            self.assertEqual(sorted(actor["owner"] for actor in world[kind]), list(range(1, 8)))
        self.assertEqual(self.output["energy_reserves"], dict(zip("1234567", (11, 10, 10, 110, 10, 10, 10))))

    def test_all_seven_icon_positions_open_the_measured_crossfire_destinations(self):
        classic, = read_json(OBSERVATIONS / "smac-gog-classic-report-icons.json")["observations"]
        classic_by_id = {point["id"]: point["locations"] for point in classic["output"]["trace"]}
        previous = self.view("initial-energy")
        for index, (phase, title) in enumerate(DESTINATIONS):
            with self.subTest(phase=phase):
                click = self.trace[phase]["action"]
                self.assertEqual(click["target"], f"icon-{index}")
                self.assertEqual(click["position"], [275 + 39 * index, 563])
                self.assert_inside(click["position"], previous["report_icons"][index]["bounds"])
                opened = self.view(phase)
                self.assertEqual(opened["report"], title)
                self.assertEqual(opened["selected_index"], index)
                self.assertEqual(self.elements(phase)["heading"]["label"], title)
                icons = opened["report_icons"]
                self.assertEqual([item["index"] for item in icons], list(range(7)))
                self.assertEqual([item["label"] for item in icons], [title for _, title in DESTINATIONS])
                self.assertEqual([item["index"] for item in icons if item["selected"]], [index])
                self.assertEqual([item["bounds"] for item in icons],
                                 [item["bounds"] for item in classic_by_id[phase]["report_icons"]])
                previous = opened

    def test_both_visible_footer_buttons_and_menu_and_map_lifecycle(self):
        hq = self.elements("headquarters")["energy-banks"]
        self.assertEqual(hq["label"], "ENERGY BANKS...")
        self.assert_inside(self.trace["initial-energy"]["action"]["position"], hq["bounds"])
        self.assertEqual(self.view("initial-energy"), self.view("energy-banks"))
        for phase, _ in DESTINATIONS:
            with self.subTest(phase=phase):
                elements = self.elements(phase)
                self.assertEqual(elements["datalinks"]["bounds"], [153, 342, 399, 362])
                self.assertEqual(elements["datalinks-label"]["label"], "DATALINKS")
                self.assertEqual(elements["datalinks-label"]["bounds"], [236, 347, 311, 357])
                self.assertEqual(elements["close"]["bounds"], [401, 342, 647, 362])
                self.assertEqual(elements["close-label"]["label"], "CLOSE")
                self.assertEqual(elements["close-label"]["bounds"], [501, 347, 546, 357])
        self.assertEqual(self.trace["map-return"]["action"], {"target": "close", "position": [524, 352]})
        self.assert_inside(self.trace["map-return"]["action"]["position"], self.elements("score")["close"]["bounds"])
        self.assertEqual(self.view("map-return"), self.view("map"))
        self.assertEqual(self.view("map-return")["year"]["label"], "MISSION YEAR 2101")

    def test_stock_report_content_and_tabs_are_witnessed(self):
        sampled = {
            "laboratory": {"CENTAURI ECOLOGY", "CENTAURI EMPATHY", "ECOLOGICAL ENGINEERING", "FIELD MODULATION"},
            "energy-banks": {"ENERGY RESERVES:", "11", "GAIA'S LANDING BUDGET", "GAIAN ENERGY ALLOCATION"},
            "base-operations": {"GAIA'S LANDING", "FORMERS", "(9/16) TURNS: 7", "ADVANCED SETTINGS", "BEST BASES"},
            "secret-projects": {"PROJECT DESCRIPTION", "BASE LOCATOR"},
            "satellite-survey": {"ORBITAL SPACEFLIGHT NOT YET ACHIEVED.", "SATELLITE SUMMARY", "ORBITAL ATTACK VIEW"},
            "security-nexus": {"FORMERS", "SCOUT PATROL", "PLANTING/TERRAFORMING", "AUTOMATE UNITS", "CANCEL ORDERS"},
            "score": {"POPULATION", "TECHNOLOGY", "ALPHA CENTAURI SCORE"},
        }
        for phase, labels in sampled.items():
            with self.subTest(phase=phase):
                self.assertTrue(labels <= {item["label"] for item in self.elements(phase).values()})
        self.assertEqual(self.view("energy-banks")["reserves"], self.output["energy_reserves"]["1"])
        self.assertEqual(self.view("score")["score"], {"population": "+1", "technology": "+1", "total": "2"})
        for phase, expected in (("laboratory", ["technology"]),
                                ("base-operations", ["production", "governor"]),
                                ("satellite-survey", ["satellite-summary"])):
            self.assertEqual([key for key, item in self.elements(phase).items() if item.get("selected")], expected)

    def test_measured_controls_and_glyphs_stay_inside_the_800px_viewport(self):
        geometry = list(walk_geometry(self.output, ("rectangle", "point")))
        rectangles = [item for item in geometry if item[0] == "rectangle"]
        self.assertEqual(len(rectangles), 388)
        for _, _, _, checkpoint, space, (left, top, right, bottom) in rectangles:
            self.assertIn(checkpoint, self.trace)
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600)
        for phase, _ in DESTINATIONS:
            elements = self.elements(phase)
            self.assertEqual(len(elements), len(self.view(phase)["elements"]))
            for item in elements.values():
                if item["parent"] is None:
                    continue
                left, top, right, bottom = item["bounds"]
                x1, y1, x2, y2 = elements[item["parent"]]["bounds"]
                self.assertTrue(x1 <= left < right <= x2 and y1 <= top < bottom <= y2, item)
