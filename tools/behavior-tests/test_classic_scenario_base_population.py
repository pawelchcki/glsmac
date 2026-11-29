"""Verify the original Classic Scenario Editor population change and reversal."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicScenarioBasePopulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-base-population.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-base-population.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds):
        x, y = self.steps[step]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_original_activation_and_city_tour(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 20)
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        city = validate_observations(read_json(UI / "observations/smac-gog-classic-city-production-locations.json"),
                                     read_json(UI / "cases/classic-city-production-locations.json"))
        original_city = city[self.case["input"]["city_prefix"]]
        tour = original_city["trace"][0]["locations"]
        self.assertEqual(self.output["prefix"], original_city["prefix"])
        self.assertEqual(self.points["city-tour"]["city"], {k: v for k, v in tour.items() if k not in ("size", "space")})
        edit = validate_observations(read_json(UI / "observations/smac-gog-classic-scenario-edit-unit.json"),
                                     read_json(UI / "cases/classic-scenario-edit-unit.json"))
        self.assertEqual(self.trace[3:7], edit[self.case["input"]["editor_prefix"]]["trace"][:4])

    def test_every_visible_editor_command_and_direct_input(self):
        city = self.points["editor-city"]
        menu = self.points["menu-before-increase"]["menu"]
        self.assertEqual(menu["bounds"], [488, 308, 781, 690])
        self.assertEqual([r.get("label") for r in menu["rows"]], [
            "INCREASE BASE POPULATION", "DECREASE BASE POPULATION", None,
            "COPY BASE FACILITIES (FROM ANOTHER BASE)", "COPY BASE FACILITIES (TO ANOTHER BASE)",
            "CLEAR ALL FACILITIES", "ADD ALL AVAILABLE FACILITIES", None, "MARK BASE AS OBJECTIVE",
            None, "EDIT BASE FACILITIES", "EDIT SECRET PROJECTS", None, "EDIT MINERALS", "EDIT NUTRIENT",
            None, "CHANGE OWNER", "CHANGE FORMER OWNER", "DELETE BASE",
        ])
        self.assertEqual([row["bounds"] for row in menu["rows"]],
                         [[488, top, 781, top + 20] for top in range(308, 688, 20)])
        self.assertEqual([r["separator"] for r in menu["rows"] if "separator" in r],
                         [[489, y, 781, y + 2] for y in (359, 459, 499, 559, 619)])
        grow, shrink = menu["rows"][:2]
        self.assertEqual(grow["shortcut"], {"label": "+", "bounds": [761, 315, 769, 323]})
        self.assertEqual(shrink["shortcut"], {"label": "-", "bounds": [765, 340, 770, 342]})
        for identity, prior in (("menu-before-cancel", "editor-city"), ("menu-before-increase", "menu-cancelled"),
                                ("menu-before-decrease", "increased-city-reread")):
            self.assertEqual(self.points[identity]["menu"], menu)
            self.assertEqual(self.points[identity]["population"], self.points[prior]["population"])
            self.inside(identity, self.points[prior]["edit_base"]["bounds"])
        self.inside("population-increased", grow["bounds"])
        self.inside("population-restored", shrink["bounds"])
        self.assertEqual(self.steps["menu-cancelled"]["actions"], ["Escape"])
        self.assertEqual(city["edit_base"]["glyph"]["label"], "EDIT BASE")

    def test_city_badge_portraits_and_consumption_change_and_restore(self):
        baseline = self.points["editor-city"]
        grown = self.points["population-increased"]
        restored = self.points["population-restored"]
        left = {"bounds": [269, 628, 307, 676]}
        right = {"bounds": [317, 628, 355, 676]}
        for point, size, glyph, portraits, demand in (
            (baseline, 1, [468, 152, 476, 164], [left], "002"),
            (grown, 2, [468, 152, 475, 164], [left, right], "004"),
            (restored, 1, [468, 152, 476, 164], [left], "002"),
        ):
            self.assertEqual(point["population"],
                             {"population": size, "bounds": [465, 151, 477, 165],
                              "digit": {"label": str(size), "bounds": glyph}})
            self.assertEqual(point["inhabitants"], portraits)
            self.assertEqual(point["nutrient_consumption"], {"label": demand, "bounds": [487, 334, 506, 343]})
            self.assertEqual(point["year"]["label"], "M.Y. 2101")
            self.assertEqual(point["city"], baseline["city"])
            self.assertEqual(point["production_grid"], [18, 659, 126, 721])
            self.assertEqual(point["city"]["project"], {"label": "FORMERS", "bounds": [43, 643, 98, 652]})
            self.assertEqual(len(point["city"]["queue_rows"]), 8)
        for source, repeat in (("editor-city", "menu-cancelled"), ("population-increased", "increased-city-reread"),
                               ("population-restored", "restored-city-reread")):
            self.assertEqual({k: v for k, v in self.points[source].items() if k != "edit_base"},
                             {k: v for k, v in self.points[repeat].items() if k != "edit_base"})

    def test_world_badge_and_same_stationed_scout(self):
        baseline = self.points["stock-map"]
        grown = self.points["increased-map"]
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True, "treasury": True})
        for identity in ("editor-map", "restored-map", "editor-map-restored"):
            self.assertEqual(self.points[identity], baseline)
        for name, bounds, first, second, coordinates in (
            ("map_population", [-7, -66, 5, -52], [-4, -65, 4, -53], [-4, -65, 3, -53],
             {"space": "base-caption-top-left-pixels"}),
            ("stack_population", [146, 709, 158, 723], [149, 710, 157, 722], [149, 710, 156, 722], {}),
        ):
            self.assertEqual(baseline[name], {"population": 1, "bounds": bounds,
                                             "digit": {"label": "1", "bounds": first}, **coordinates})
            self.assertEqual(grown[name], {"population": 2, "bounds": bounds,
                                          "digit": {"label": "2", "bounds": second}, **coordinates})
        self.assertEqual({k: v for k, v in grown.items() if k not in ("map_population", "stack_population")},
                         {k: v for k, v in baseline.items() if k not in ("map_population", "stack_population")})
        self.assertEqual(baseline["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(baseline["unit"]["moves"]["label"], "MOVES:1")
        self.assertEqual([(item["name"], item["selected"]) for item in baseline["stack"]["occupants"]],
                         [("GAIA'S LANDING", False), ("SCOUT PATROL", True)])


if __name__ == "__main__":
    unittest.main()
