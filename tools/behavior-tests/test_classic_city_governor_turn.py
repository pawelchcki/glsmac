"""Verify original Governor on/off branches through one ordinary turn."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicCityGovernorTurnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(UI / "cases/classic-city-governor-turn.json")
        cls.record = read_json(UI / "observations/smac-gog-classic-city-governor-turn.json")
        outputs = validate_observations(cls.record, cls.suite)
        cls.modes = {case["input"]["governor_active"]: case for case in cls.suite["cases"]}
        cls.outputs = {mode: outputs[case["id"]] for mode, case in cls.modes.items()}
        cls.points = {mode: {point["id"]: point["paint"] for point in output["trace"]}
                      for mode, output in cls.outputs.items()}
        cls.steps = {mode: {step["id"]: step for step in case["input"]["steps"]}
                     for mode, case in cls.modes.items()}

    def inside(self, mode, step, bounds):
        x, y = self.steps[mode][step]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (mode, step, (x, y), bounds))

    def test_fresh_cases_match_frozen_setup_and_have_one_input_difference(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        accepted = validate_observations(read_json(UI / "observations/smac-gog-classic-city-governor.json"),
                                         read_json(UI / "cases/classic-city-governor.json"))
        self.assertEqual(set(self.modes), {True, False})
        for mode, case in self.modes.items():
            output = self.outputs[mode]
            self.assertEqual(self.record["reference"]["contract"], case["algorithm"])
            self.assertEqual((output["size"], output["space"]), ([1024, 768], "viewport-pixels-top-left"))
            prefix = accepted[case["input"]["governor_prefix"]]
            self.assertEqual(output["prefix"], prefix["prefix"])
            self.assertEqual(output["trace"][:8], prefix["trace"][:8])
            self.assertEqual(len(output["trace"]), 36)
            self.assertEqual([(p["id"], p["view"]) for p in output["trace"]],
                             [(step["id"], step["view"]) for step in case["input"]["steps"]])
            self.assertEqual(output["preserved"], {"selected_tile": True, "map_base_anchor": True,
                                                   "pre_turn_treasury": True})
        differences = [identity for identity, entry in self.steps[True].items() if entry != self.steps[False][identity]]
        self.assertEqual(differences, ["ready-city"])
        self.assertEqual(self.steps[True]["ready-city"]["actions"], ["Enter"])
        self.inside(False, "ready-city", self.points[True]["conquer"]["governor"]["governor"]["bounds"])
        for points in self.points.values():
            self.assertEqual(points["conquer"]["project"]["label"], "SCOUT PATROL")
            self.assertTrue(points["conquer"]["governor"]["governor-conquer"]["selected"])
            self.assertEqual(points["fixture-eleven-draft"]["field"]["value"], 11)
            self.assertIsNone(points["fixture-eleven-draft"]["field"]["selection"])
            self.assertEqual(points["fixture-eleven-reread"]["field"]["value"], 11)
            self.assertEqual(points["fixture-eleven-reread"]["field"]["selection"], [252, 370, 268, 390])
            rows = points["fixture-editor-disabled"]["menu"]["child"]["rows"]
            row, = (r for r in rows if r.get("label") == "OMNISCIENT VIEW")
            self.assertEqual(row["tone"], "dark")

    def test_same_ready_stock_and_empty_queue_before_ordinary_warning(self):
        on, off = (self.points[mode]["ready-city"] for mode in (True, False))
        self.assertEqual({k: v for k, v in on.items() if k != "governor"},
                         {k: v for k, v in off.items() if k != "governor"})
        self.assertEqual(on["project"]["label"], "SCOUT PATROL")
        self.assertEqual(on["turns"]["label"], "TURNS: 0")
        self.assertEqual([row["label"] for row in on["queue"]], [f"{i}. EMPTY SLOT" for i in range(1, 9)])
        self.assertEqual(len(on["roster"]["stationed"]), 1)
        self.assertEqual(on["roster"]["supported_count"], 0)
        for mode, status in ((True, "CONQUER"), (False, "GOVERNOR OFF")):
            points = self.points[mode]
            self.assertEqual(points["ready-city"]["governor"]["governor"]["enabled"], mode)
            self.assertEqual(points["ready-report"]["row"]["status"]["label"], status)
            self.assertEqual(points["ready-report"]["row"]["production"], {
                "stock": 11, "cost": 10, "ready": True, "meets_cost": True, "bounds": [730, 74, 767, 85],
            })
            self.assertEqual(points["ready-report"]["year"]["label"], "MISSION YEAR 2101")
            ready_map = points["ready-report-closed"]
            self.assertEqual(ready_map["turn_complete"]["bounds"], [783, 572, 1016, 595])
            warning = points["turn-warning"]["dialog"]
            confirm = points["turn-warning-confirm-focused"]["dialog"]
            self.assertTrue(warning["choices"]["cancel"]["selected"])
            self.assertTrue(confirm["choices"]["yes"]["selected"])
            self.inside(mode, "turn-warning", ready_map["turn_complete"]["bounds"])
            self.inside(mode, "turn-warning-confirm-focused", warning["choices"]["yes"]["bounds"])
            self.inside(mode, "scout-built", confirm["ok"]["bounds"])

    def test_one_new_scout_in_both_branches_and_real_support_view(self):
        for mode, line, bounds in (
            (True, "GOVERNOR OF GAIA'S LANDING BUILDS SCOUT PATROL.", [294, 589, 550, 599]),
            (False, "GAIA'S LANDING BUILDS SCOUT PATROL.", [294, 589, 484, 599]),
        ):
            points = self.points[mode]
            built = points["scout-built"]
            self.assertEqual(built["completion"], {"label": line, "bounds": bounds})
            self.assertEqual(built["year"]["label"], "MISSION YEAR 2102")
            self.assertEqual([entry["flag"] for entry in built["units"]], [[216, 713, 232, 736], [282, 713, 298, 736]])
            self.assertEqual([entry["stats"]["label"] for entry in built["units"]], ["1-1-1", "1-1-1"])
            for identity, tab in (("post-turn-city", "resource"), ("post-turn-support", "support")):
                p = points[identity]
                self.assertEqual([key for key, panel in p["tabs"].items() if panel["selected"]], [tab])
                self.assertEqual([unit["flag"] for unit in p["roster"]["stationed"]],
                                 [[252, 711, 268, 734], [313, 711, 329, 734]])
                self.assertEqual([unit["stats"]["label"] for unit in p["roster"]["stationed"]], ["1-1-1", "1-1-1"])
                self.assertEqual(p["roster"]["supported_count"], 1)
                self.assertEqual(p["roster"]["support_title"]["label"], "FORCES SUPPORTED")
                self.assertEqual(p["year"]["label"], "M.Y. 2102")
                self.assertEqual(p["queue"], points["ready-city"]["queue"])
            self.inside(mode, "post-turn-support", points["post-turn-city"]["tabs"]["support"]["bounds"])
            self.assertEqual(points["turn-route-closed"], points["post-turn-map"])
            self.assertEqual(points["turn-route-closed"]["units"], built["units"])

    def test_follow_on_project_changes_only_in_governed_branch(self):
        for mode, project, bounds, cost, status in (
            (True, "COLONY POD", [32, 643, 108, 652], 30, "CONQUER"),
            (False, "SCOUT PATROL", [25, 643, 115, 652], 10, "GOVERNOR OFF"),
        ):
            p = self.points[mode]
            for panel in ("post-turn-city", "post-turn-support"):
                self.assertEqual(p[panel]["project"], {"label": project, "bounds": bounds})
                self.assertEqual(p[panel]["governor"]["governor"]["enabled"], mode)
            report = p["next-project-report"]
            self.assertEqual(report["row"]["project"]["label"], project)
            self.assertEqual(report["row"]["status"]["label"], status)
            self.assertEqual(report["row"]["production"], {"cost": cost, "meets_cost": False, "ready": False})
            self.assertEqual(report["year"]["label"], "MISSION YEAR 2102")


if __name__ == "__main__":
    unittest.main()
