"""Verify original Classic Governor buttons, production changes, and independent readback."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicCityGovernorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-city-governor.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-city-governor.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds):
        x, y = self.steps[step]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_independent_repeats_and_frozen_city_tour(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 16)
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        evidence = validate_observations(read_json(UI / "observations/smac-gog-classic-city-production-locations.json"),
                                         read_json(UI / "cases/classic-city-production-locations.json"))
        city = evidence[self.case["input"]["city_prefix"]]
        self.assertEqual(self.output["prefix"], city["prefix"])
        tour = city["trace"][0]["locations"]
        self.assertEqual(self.points["city-tour"]["city"], {k: v for k, v in tour.items() if k not in ("space", "size")})
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True, "treasury": True})

    def test_governor_strip_native_highlights_and_toggles(self):
        bounds = {
            "governor-explore": [180, 73, 290, 91], "governor-discover": [294, 73, 404, 91],
            "governor-previous": [407, 72, 427, 92], "governor": [430, 73, 594, 91],
            "governor-next": [597, 72, 617, 92], "governor-build": [620, 73, 730, 91],
            "governor-conquer": [734, 73, 844, 91],
        }
        for identity, active, focus in (
            ("default-city", True, None), ("default-governor-off", False, None),
            ("off-formers-reopened", False, None), ("explore", True, "EXPLORE"), ("discover", True, "DISCOVER"),
            ("build", True, "BUILD"), ("conquer", True, "CONQUER"), ("conquer-city-reopened", True, "CONQUER"),
            ("conquer-clicked-again", True, "CONQUER"), ("conquer-governor-off", False, None),
        ):
            with self.subTest(identity=identity):
                strip = self.points[identity]["governor"]
                self.assertEqual({key: entry["bounds"] for key, entry in strip.items()}, bounds)
                self.assertEqual(strip["governor"]["enabled"], active)
                self.assertEqual(strip["governor"]["label"], {"label": "GOVERNOR", "bounds": [472, 77, 551, 87]})
                selected = [value["label"]["label"] for value in strip.values() if value.get("selected")]
                self.assertEqual(selected, [focus] if focus else [])
        self.assertEqual(self.points["default-governor-off"], self.points["off-formers-reopened"])
        self.assertEqual(self.points["conquer"], self.points["conquer-city-reopened"])
        self.assertEqual(self.points["conquer"], self.points["conquer-clicked-again"])
        for p in ("default-governor-off", "conquer-governor-off"):
            self.inside(p, bounds["governor"])
        for p in ("explore", "discover", "build", "conquer"):
            self.inside(p, bounds[f"governor-{p}"])
        self.inside("conquer-clicked-again", bounds["governor-conquer"])

    def test_direct_production_changes_at_mission_year_2101(self):
        for name, project, glyph in (
            ("default-city", "FORMERS", [43, 643, 98, 652]),
            ("default-governor-off", "FORMERS", [43, 643, 98, 652]),
            ("explore", "COLONY POD", [32, 643, 108, 652]),
            ("discover", "COLONY POD", [32, 643, 108, 652]),
            ("build", "FORMERS", [43, 643, 98, 652]),
            ("conquer", "SCOUT PATROL", [25, 643, 115, 652]),
            ("conquer-governor-off", "SCOUT PATROL", [25, 643, 115, 652]),
        ):
            with self.subTest(name=name):
                p = self.points[name]
                self.assertEqual(p["production"]["project"], {"label": project, "bounds": glyph})
                self.assertEqual(p["production"]["queue_rows"], self.points["default-city"]["production"]["queue_rows"])
                self.assertEqual(p["inhabitants"], [{"bounds": [269, 628, 307, 676]}])
                self.assertEqual(p["population"]["population"], 1)
                self.assertEqual(p["year"]["label"], "M.Y. 2101")
        for p in ("default-city", "default-governor-off", "build"):
            self.assertEqual(self.points[p]["production"]["grid"], [18, 659, 126, 721])
        conquer = self.points["conquer"]["production"]
        self.assertEqual(conquer, self.points["conquer-governor-off"]["production"])
        self.assertEqual(conquer["turns"], {"label": "TURNS: 0", "bounds": [43, 729, 101, 738]})
        self.assertTrue(conquer["red_cells_visible"])

    def test_governor_off_report_and_same_visible_map_state(self):
        space = "base-caption-top-left-pixels"
        baseline = self.points["off-formers-map"]
        self.assertEqual(baseline["map_population"], {
            "space": space, "population": 1, "bounds": [-7, -66, 5, -52],
            "digit": {"label": "1", "bounds": [-4, -65, 4, -53]},
        })
        for p in ("conquer-map", "off-scout-map", "governor-route-closed"):
            self.assertEqual(self.points[p]["year"]["label"], "MISSION YEAR 2101")
            self.assertEqual(self.points[p], baseline)
        report = self.points["off-scout-report"]
        self.assertEqual(report["row"], {
            "bounds": [193, 59, 831, 99], "city": {"label": "GAIA'S LANDING", "bounds": [240, 65, 330, 74]},
            "status": {"label": "GOVERNOR OFF", "bounds": [260, 85, 332, 94]},
            "project": {"label": "SCOUT PATROL", "bounds": [492, 74, 561, 83]},
            "stock": {"meets_cost": True, "cost": 10, "bounds": [730, 74, 767, 85]},
            "turns": {"label": "TURNS: 0", "bounds": [780, 74, 825, 83]},
        })
        self.assertEqual(report["campaign_footer"]["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(len(report["governor"]["governor_buttons"]), 7)


if __name__ == "__main__":
    unittest.main()
