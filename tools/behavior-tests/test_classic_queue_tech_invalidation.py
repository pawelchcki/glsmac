"""Check the original Classic queue after Biogenetics is revoked."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
TANKS = "RECYCLING TANKS"
FORMERS = "FORMERS"
SCOUT = "SCOUT PATROL"


class ClassicQueueTechInvalidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-queue-tech-invalidation.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-queue-tech-invalidation.json")
        cls.output = validate_observations(cls.record, cases)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {entry["id"]: entry["paint"] for entry in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}
        eligible = validate_observations(read_json(UI / "observations/smac-gog-classic-queued-facility.json"),
                                         read_json(UI / "cases/classic-queued-facility.json"))
        cls.eligible = eligible[cls.case["input"]["setup_prefix"]]
        cls.control = {entry["id"]: entry["paint"] for entry in cls.eligible["trace"]}

    def assert_click_inside(self, step, bounds):
        x, y = self.steps[step]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, bounds))

    def test_exact_original_repeat_and_eligible_fork(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 52)
        self.assertEqual(self.output["prefix"], self.eligible["prefix"])
        self.assertEqual(self.trace[:35], self.eligible["trace"][:35])
        self.assertEqual([(point["id"], point["view"]) for point in self.trace[35:]],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(self.output["preserved"],
                         {"selected_tile": True, "map_base_anchor": True, "pre_turn_treasury": True})

    def test_revocation_persists_in_the_actual_editor(self):
        before, after, reopened = (self.points[step] for step in
                                   ("reopen-discovered", "revoke-biogenetics", "revocation-reread"))
        for point in (before, after, reopened):
            row = point["row"]
            self.assertEqual(row["name"]["label"], "BIOGENETICS")
            self.assertTrue(row["selected"])
            self.assertEqual(row["bounds"], [126, 422, 876, 438])
        self.assertEqual(before["row"]["status"]["label"], "DISCOVERED")
        self.assertEqual(after["row"]["status"]["label"], "AVAILABLE")
        self.assertEqual(after, reopened)
        self.assert_click_inside("revoke-biogenetics", before["buttons"]["toggle"]["bounds"])
        self.assertEqual(self.points["editor-off-map"]["editor_off"]["label"], "SCENARIO EDITOR DEACTIVATED.")

    def test_picker_omits_facility_and_cancel_preserves_its_waiting_position(self):
        city, opened, canceled = (self.points[step] for step in
                                  ("waiting-after-revocation", "unavailable-in-picker", "picker-cancel"))
        self.assertEqual(city, canceled)
        self.assertEqual(city["project"]["label"], SCOUT)
        self.assert_click_inside("unavailable-in-picker", city["queue"]["button"]["bounds"])
        for point in (city, opened, canceled):
            waiting = point["queue"]
            self.assertEqual(waiting["waiting"], [TANKS, FORMERS])
            self.assertEqual([row["item"] for row in waiting["rows"]], [TANKS, FORMERS] + [None] * 6)
            self.assertEqual(waiting["rows"][0]["label"]["bounds"], [149, 602, 232, 611])
        picker = opened["picker"]
        self.assertEqual(opened["queue"]["focused_slot"], 3)
        self.assertEqual(picker["focus"], 1)
        self.assertEqual([card["option"]["label"] for card in picker["cards"] if card["option"]],
                         [SCOUT, "COLONY POD", FORMERS, "STOCKPILE ENERGY", "THE WEATHER PARADIGM"])
        original = self.control["facility-and-unit-waiting"]["cards"]
        self.assertEqual([card["option"]["label"] for card in original if card["option"]],
                         [SCOUT, "COLONY POD", FORMERS, TANKS, "STOCKPILE ENERGY",
                          "THE HUMAN GENOME PROJECT", "THE WEATHER PARADIGM"])
        self.assert_click_inside("picker-cancel", picker["buttons"]["cancel"]["bounds"])

    def test_ordinary_turn_discards_tanks_and_reports_one_waiting_item(self):
        self.assertEqual(self.points["stock-before-turn"], self.control["scout-report"])
        row = self.points["stock-before-turn"]["row"]
        self.assertEqual((row["project"]["label"], row["production"]["stock"], row["production"]["cost"]),
                         (SCOUT, 11, 10))
        warning, yes = (self.points[step]["dialog"] for step in ("end-turn-warning", "end-turn-yes"))
        self.assertTrue(warning["choices"]["cancel"]["selected"])
        self.assertTrue(yes["choices"]["yes"]["selected"])
        self.assert_click_inside("end-turn-yes", warning["choices"]["yes"]["bounds"])
        self.assert_click_inside("scout-done-after-revocation", yes["ok"]["bounds"])
        after = self.points["scout-done-after-revocation"]
        self.assertEqual(after["year"]["label"], "MISSION YEAR 2102")
        self.assertEqual(after["notice"], {
            "label": "GAIA'S LANDING BUILDS SCOUT PATROL. 1 ITEM LEFT IN PRODUCTION QUEUE.",
            "bounds": [294, 589, 655, 599],
        })
        self.assertEqual(after["project"], {"label": "(FORMERS)", "bounds": [15, 14, 68, 25],
                                             "space": "base-caption-top-left-pixels"})
        control = self.control["scout-finished"]
        self.assertIn("2 ITEMS LEFT", control["completion"]["label"])
        self.assertEqual(after["units"], control["units"])
        self.assertEqual(self.control["promoted-tanks-city"]["project"]["label"], TANKS)

    def test_city_grid_roster_and_report_agree_after_skip(self):
        original = self.points["picker-cancel"]
        active, support = (self.points[step] for step in ("formers-active", "formers-support"))
        for point in (active, support):
            self.assertEqual(point["project"]["label"], FORMERS)
            self.assertEqual(point["queue"]["waiting"], [])
            self.assertEqual([row["item"] for row in point["queue"]["rows"]], [None] * 8)
            self.assertEqual([row["label"] for row in point["facilities"]["rows"]], ["HEADQUARTERS"])
            self.assertEqual(point["intake_changes"], {"nutrients": 0, "minerals": 0, "energy": 0})
            self.assertFalse(point["governor"]["governor"]["enabled"])
            self.assertEqual((len(point["roster"]["stationed"]), point["roster"]["supported_count"]), (2, 1))
            grid = point["stock_grid"]
            self.assertEqual((grid["stock"], len(grid["cells"])), (2, 20))
            self.assertEqual([cell["index"] for cell in grid["cells"] if cell["filled"]], [1, 2])
        self.assertEqual(active["population"], original["population"])
        self.assertTrue(support["tabs"]["support"]["selected"])
        row = self.points["formers-at-two"]["row"]
        self.assertEqual((row["project"]["label"], row["status"]["label"]), (FORMERS, "GOVERNOR OFF"))
        self.assertEqual(row["stock"], {"amount": 2, "cost": 20, "bounds": [737, 74, 767, 85]})
        self.assertEqual(self.points["back-on-map"]["project"], self.points["scout-done-after-revocation"]["project"])


if __name__ == "__main__":
    unittest.main()
