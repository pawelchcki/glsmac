"""Verify the original Classic Scout completion, queue advance and new mineral stock."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
WAITING = ["COLONY POD", "FORMERS"]


class ClassicQueueTurnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases/classic-queue-turn.json")
        cls.case, = cases["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-queue-turn.json")
        cls.output = validate_observations(cls.record, cases)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, identity, bounds):
        x, y = self.steps[identity]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_fresh_repeat_and_frozen_threshold_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 40)
        earlier = validate_observations(read_json(UI / "observations/smac-gog-classic-city-governor-turn.json"),
                                        read_json(UI / "cases/classic-city-governor-turn.json"))
        prior = earlier[self.case["input"]["setup_prefix"]]
        self.assertEqual(self.output["prefix"], prior["prefix"])
        self.assertEqual(self.trace[:25], prior["trace"][:25])
        self.assertEqual([(point["id"], point["view"]) for point in self.trace[25:]],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        self.assertEqual(self.output["preserved"],
                         {"selected_tile": True, "map_base_anchor": True, "pre_turn_treasury": True})

    def test_waiting_orders_leave_current_scout_and_ready_minerals(self):
        for identity, waiting, focus in (
            ("queue-open", [], 1), ("colony-pod-inserted", WAITING[:1], 2),
            ("two-waiting", WAITING, 3), ("queued-city-ready", WAITING, None),
        ):
            point = self.points[identity]
            queue = point["queue"]
            self.assertEqual(point["project"]["label"], "SCOUT PATROL")
            self.assertEqual(queue["waiting"], waiting)
            self.assertEqual(queue["focused_slot"], focus)
            self.assertEqual([row["item"] for row in queue["rows"]], waiting + [None] * (8 - len(waiting)))
            if focus:
                top = 598 + 14 * (focus - 1)
                self.assertEqual(queue["rows"][focus - 1]["focus_bounds"], [148, top, 233, top + 14])
        self.assertEqual(self.points["colony-pod-focused"]["picker"]["focus"], 1)
        self.assertEqual(self.points["formers-focused"]["picker"]["focus"], 2)
        self.inside("colony-pod-inserted", self.points["colony-pod-focused"]["picker"]["buttons"]["insert"]["bounds"])
        self.inside("two-waiting", self.points["formers-focused"]["picker"]["buttons"]["insert"]["bounds"])
        city = self.points["queued-city-ready"]
        self.assertEqual(city["red_grid_bounds"], [18, 691, 38, 720])
        self.assertEqual(city["ready"]["label"], "TURNS: 0")
        self.assertFalse(city["governor"]["governor"]["enabled"])
        report = self.points["queued-report-ready"]["row"]
        self.assertEqual(report["status"]["label"], "GOVERNOR OFF")
        self.assertEqual(report["production"],
                         {"stock": 11, "cost": 10, "meets_cost": True, "ready": True, "bounds": [730, 74, 767, 85]})

    def test_genuine_turn_warning_completion_and_scout_birth(self):
        warning = self.points["warning-default"]["dialog"]
        affirmative = self.points["warning-yes"]["dialog"]
        self.assertTrue(warning["choices"]["cancel"]["selected"])
        self.assertFalse(warning["choices"]["yes"]["selected"])
        self.assertTrue(affirmative["choices"]["yes"]["selected"])
        self.inside("warning-default", self.points["queued-map-ready"]["turn_complete"]["bounds"])
        self.inside("warning-yes", warning["choices"]["yes"]["bounds"])
        self.inside("scout-completed", affirmative["ok"]["bounds"])
        build = self.points["scout-completed"]
        self.assertEqual(build["year"]["label"], "MISSION YEAR 2102")
        self.assertEqual(build["completion"],
                         {"label": "GAIA'S LANDING BUILDS SCOUT PATROL.", "bounds": [294, 589, 484, 599]})
        self.assertEqual(build["queue_notice"],
                         {"label": "2 ITEMS LEFT IN PRODUCTION QUEUE.", "bounds": [489, 589, 662, 599]})
        self.assertEqual([unit["flag"] for unit in build["units"]],
                         [[216, 713, 232, 736], [282, 713, 298, 736]])
        pre = self.points["queued-city-ready"]["roster"]
        after = self.points["promoted-city"]["roster"]
        self.assertEqual((len(pre["stationed"]), pre["supported_count"]), (1, 0))
        self.assertEqual((len(after["stationed"]), after["supported_count"]), (2, 1))
        self.assertEqual([unit["flag"] for unit in after["stationed"]], [[252, 711, 268, 734], [313, 711, 329, 734]])

    def test_promotion_shifts_waiting_row_and_stock_agrees_across_views(self):
        resource = self.points["promoted-city"]
        support = self.points["promoted-support"]
        for point in (resource, support):
            self.assertEqual(point["year"]["label"], "M.Y. 2102")
            self.assertEqual(point["project"], {"label": "COLONY POD", "bounds": [32, 643, 108, 652]})
            self.assertEqual(point["queue"]["waiting"], ["FORMERS"])
            self.assertEqual(point["queue"]["rows"][0]["label"],
                             {"label": "1. FORMERS", "bounds": [149, 601, 207, 610]})
            self.assertEqual(point["queue"]["rows"][1]["item"], None)
            self.assertFalse(point["governor"]["governor"]["enabled"])
            grid = point["stock_grid"]
            self.assertEqual((grid["amount"], grid["cost_cells"]), (2, 30))
            self.assertEqual([cell["index"] for cell in grid["cells"] if cell["filled"]], [1, 2])
            self.assertEqual([cell["bounds"] for cell in grid["cells"][:2]],
                             [[18, 660, 27, 679], [29, 660, 38, 679]])
        self.assertTrue(resource["tabs"]["resource"]["selected"])
        self.assertTrue(support["tabs"]["support"]["selected"])
        self.inside("promoted-support", resource["tabs"]["support"]["bounds"])
        row = self.points["promoted-report"]["row"]
        self.assertEqual(row["project"]["label"], "COLONY POD")
        self.assertEqual(row["status"]["label"], "GOVERNOR OFF")
        self.assertEqual(row["stock"], {"amount": 2, "cost": 30, "bounds": [730, 74, 760, 85]})
        self.assertEqual(self.points["promoted-map"]["units"], self.points["scout-completed"]["units"])


if __name__ == "__main__":
    unittest.main()
