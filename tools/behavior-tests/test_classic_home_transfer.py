"""Verify original Classic Set Home Base, movement, and city support evidence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
ORIGIN, TARGET = "GAIA'S LANDING", "TEST GROVE"


class ClassicHomeTransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-home-transfer.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-home-transfer.json")
        cls.output = validate_observations(cls.record, cases)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {entry["id"]: entry["paint"] for entry in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}
        cls.founding = validate_observations(
            read_json(UI / "observations/smac-gog-classic-governor-base-scope.json"),
            read_json(UI / "cases/classic-governor-base-scope.json"),
        )[cls.case["input"]["founding_prefix"]]

    def assert_click_inside(self, identity, bounds):
        x, y = self.steps[identity]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def home_rows(self, point):
        return [row for row in self.points[point]["menu"]["child"]["rows"] if row.get("label") == "SET HOME BASE"]

    def test_exact_independent_originals_match_founding_and_route(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 36)
        self.assertEqual(self.output["prefix"], self.founding["prefix"])
        self.assertEqual(self.trace[:12], self.founding["trace"][:12])
        self.assertEqual([(point["id"], point["view"]) for point in self.trace[12:]],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(self.output["guards"], {"same_treasury_during_rehoming": True, "observed_route_tiles": 3,
                                                 "same_support_icon_bounds_within_run": True,
                                                 "same_city_minerals_during_rehoming": True})

    def test_normal_first_assignment_assigns_independent_scout(self):
        orig, = self.home_rows("source-action")
        self.assertEqual(orig["tone"], "light")
        self.assertEqual(orig["bounds"], [140, 221, 418, 241])
        self.assertEqual(orig["shortcut"], {"label": "CTRL+H", "bounds": [365, 225, 405, 237]})
        self.assert_click_inside("source-home-set", orig["bounds"])
        self.assertEqual(self.points["source-action"]["home"]["label"], "INDEPENDENT")
        self.assertEqual(self.points["source-home-set"]["home"]["label"], ORIGIN)
        self.assertFalse(self.points["source-opening"]["support"]["units"])
        self.assertEqual(len(self.points["source-governor-off"]["support"]["units"]), 1)

    def test_original_movement_and_action_availability_preserve_old_home(self):
        for identity, checked in (("tutorial-preferences", True), ("tutorial-messages-off", False)):
            tutorial, = [row for row in self.points[identity]["rows"] if row["label"] == "TUTORIAL MESSAGES."]
            self.assertEqual(tutorial["checked"], checked)
        for step, phase, count, year in (("source-home-set", "source", 0, 2101),
                                          ("field-arrival", "field", 1, 2102),
                                          ("target-arrival", "target", 2, 2103)):
            point = self.points[step]
            self.assertEqual(point["location"], {"tile": phase, "steps_from_origin": count})
            self.assertEqual(point["year"]["label"], f"MISSION YEAR {year}")
            self.assertEqual(point["home"]["label"], ORIGIN)
            self.assertEqual(point["stats"]["label"], "(1-1-1)")
        self.assertEqual(self.steps["field-arrival"]["actions"][-1], {"move": 1})
        self.assertEqual(self.steps["target-arrival"]["actions"][-1], {"move": 2})
        self.assertEqual(self.home_rows("field-action"), [])
        self.assertEqual(self.points["field-action"]["menu"]["child"]["bounds"], [140, 1, 418, 441])
        self.assertEqual(self.home_rows("target-action"), self.home_rows("source-action"))
        self.assert_click_inside("target-home-set", self.home_rows("target-action")[0]["bounds"])
        before, after = (self.points[step] for step in ("target-action", "target-home-set"))
        self.assertEqual(before["location"], after["location"])
        self.assertEqual((before["home"]["label"], after["home"]["label"]), (ORIGIN, TARGET))
        self.assertEqual(self.points["map-reread"]["home"], after["home"])

    def test_support_roster_switches_while_stationed_scout_remains_in_test_grove(self):
        for stem, name, stationed, before_support, after_support in (("source", ORIGIN, 0, 1, 0),
                                                                       ("target", TARGET, 1, 0, 1)):
            before, after = (self.points[f"{stem}-{phase}-support"] for phase in ("before", "after"))
            for point, support in ((before, before_support), (after, after_support)):
                self.assertEqual(point["name"]["label"], name)
                self.assertEqual(point["year"]["label"], "M.Y. 2103")
                self.assertTrue(point["tabs"]["support"]["selected"])
                self.assertEqual(len(point["stationed"]["units"]), stationed)
                self.assertEqual(len(point["support"]["units"]), support)
                if support:
                    self.assertEqual(point["support"]["units"], [{"slot": 1, "unit": "SCOUT PATROL"}])
                self.assertEqual(point["mineral_flow"], {"bounds": [456, 355, 507, 364], "consumption": 0})
                self.assertEqual(point["stock_grid"]["capacity"], 20)
                self.assertEqual(len(point["stock_grid"]["cells"]), 20)
            self.assertEqual(before["stock_grid"], after["stock_grid"])
            self.assertEqual(before["stationed"], after["stationed"])

    def test_normal_production_and_both_city_report_stocks_survive_rehome(self):
        card = self.points["formers-focus"]["cards"][2]
        self.assertEqual(card["option"]["label"], "FORMERS")
        self.assert_click_inside("target-formers", self.points["formers-focus"]["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["target-formers"]["stock_grid"]["stock"], 10)
        self.assertEqual(self.points["production-before"], self.points["production-reread"])
        rows = self.points["production-reread"]["rows"]
        self.assertEqual([(row["name"]["label"], row["project"]["label"], row["stock"]["cost"]) for row in rows],
                         [(ORIGIN, "FORMERS", 20), (TARGET, "FORMERS", 20)])
        self.assertEqual([row["status"]["label"] for row in rows], ["GOVERNOR OFF", "GOVERNOR OFF"])


if __name__ == "__main__":
    unittest.main()
