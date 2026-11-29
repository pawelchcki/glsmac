"""Check original mineral editor confirmation, cancellation, and production readbacks."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicScenarioBaseMineralsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-base-minerals.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-base-minerals.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds, action=-1):
        x, y = self.steps[step]["actions"][action]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_repeat_and_stock_classic_opening(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 30)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        prior = validate_observations(read_json(UI / "observations/smac-gog-classic-scenario-base-population.json"),
                                      read_json(UI / "cases/classic-scenario-base-population.json"))
        original = prior[self.case["input"]["city_editor_prefix"]]
        self.assertEqual(self.output["prefix"], original["prefix"])
        self.assertEqual(self.trace[:9], original["trace"][:9])
        self.assertEqual(self.points["mineral-menu"]["menu"], original["trace"][9]["paint"]["menu"])

    def test_mineral_field_draft_cancel_commit_and_restore(self):
        menu = self.points["mineral-menu"]["menu"]
        option, = (row for row in menu["rows"] if row.get("label") == "EDIT MINERALS")
        self.inside("mineral-menu", self.points["editor-city"]["edit_base"]["bounds"])
        self.inside("minerals-baseline", option["bounds"])
        baseline = self.points["minerals-baseline"]["editor"]
        self.assertEqual(baseline["title"], {"label": "SET MINERALS ACCUMULATED", "bounds": [403, 342, 614, 352]})
        self.assertEqual((baseline["title_frame"], baseline["field_frame"]), ([175, 335, 849, 359], [178, 366, 843, 398]))
        self.assertEqual(baseline["label"], {"label": "MINERALS:", "bounds": [185, 374, 245, 386]})
        self.assertEqual(baseline["value"], 12)
        self.assertEqual(baseline["value_bounds"], [253, 374, 267, 386])
        self.assertEqual(baseline["selection"], [252, 370, 268, 390])
        self.assertEqual({key: item["bounds"] for key, item in baseline["buttons"].items()},
                         {"ok": [181, 410, 508, 430], "cancel": [514, 410, 841, 430]})
        for point in ("baseline-reread", "restore-reread"):
            self.assertEqual(self.points[point]["editor"], baseline)
        for point in ("increase-reread", "restore-editor"):
            self.assertEqual(self.points[point]["editor"], {**baseline, "value": 19})
        for point, value in (("cancel-draft", 19), ("increase-draft", 19), ("restore-draft", 12)):
            self.assertEqual(self.points[point]["editor"], {**baseline, "value": value, "selection": None})
            self.inside(point, baseline["selection"], 0)
        for point in ("minerals-cancelled", "increase-form-closed", "restore-form-closed"):
            self.inside(point, baseline["buttons"]["cancel"]["bounds"])
        for point in ("minerals-increased", "minerals-restored"):
            self.inside(point, baseline["buttons"]["ok"]["bounds"])

    def test_active_formers_grid_matches_original_stock(self):
        for identity, stock in (
            ("minerals-baseline", 12), ("cancel-draft", 12), ("minerals-cancelled", 12),
            ("baseline-reread", 12), ("increase-draft", 12), ("minerals-increased", 19),
            ("increase-reread", 19), ("increase-form-closed", 19), ("increased-city-reread", 19),
            ("restore-editor", 19), ("restore-draft", 19), ("minerals-restored", 12),
            ("restore-reread", 12), ("restore-form-closed", 12),
        ):
            with self.subTest(identity=identity):
                paint = self.points[identity]
                cells = [{"index": row * 10 + col + 1, "filled": row * 10 + col < stock,
                          "bounds": [18 + 11 * col, top, 27 + 11 * col, top + 30]}
                         for row, top in enumerate((659, 691)) for col in range(10)]
                self.assertEqual(paint["grid"], {"stock": stock, "cells": cells})
                self.assertEqual(paint["population"]["population"], 1)
                self.assertEqual(paint["inhabitants"], [{"bounds": [269, 628, 307, 676]}])
                self.assertEqual(paint["year"]["label"], "M.Y. 2101")
                project = paint["city"]["project"] if "city" in paint else paint["project"]
                self.assertEqual(project, {"label": "FORMERS", "bounds": [43, 643, 98, 652]})
                if "city" in paint:
                    self.assertEqual(paint["city"], self.points["editor-city"]["city"])
                if "city" in paint and stock == 19:
                    self.assertEqual(paint["turn_estimate"], {"amount": 1, "bounds": [43, 729, 100, 738]})

    def test_independent_production_report_and_unchanged_map(self):
        increased = self.points["report-increased"]
        restored = self.points["report-restored"]
        self.assertEqual(increased["project_stock"], {"amount": 19, "cost": 20, "bounds": [730, 74, 767, 85]})
        self.assertEqual(restored["project_stock"], {"amount": 12, "cost": 20, "bounds": [730, 74, 767, 85]})
        self.assertEqual(increased["turn_estimate"], {"amount": 1, "bounds": [820, 74, 825, 83]})
        self.assertEqual({k: v for k, v in increased.items() if k not in ("project_stock", "turn_estimate")},
                         {k: v for k, v in restored.items() if k != "project_stock"})
        self.assertEqual(restored["row"]["project"]["label"], "FORMERS")
        self.assertEqual(restored["row"]["city"]["label"], "GAIA'S LANDING")
        self.assertEqual(restored["campaign_footer"]["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(self.output["preserved"], {
            "selected_tile": True, "map_base_anchor": True, "treasury": True, "city_mineral_intake": True,
        })
        for point in ("editor-map", "increased-map", "increased-report-closed", "restored-map", "editor-map-restored"):
            self.assertEqual(self.points[point], self.points["stock-map"])


if __name__ == "__main__":
    unittest.main()
