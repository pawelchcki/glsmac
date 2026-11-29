"""Verify original facility toggles and the separately painted Resource totals."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicScenarioBaseFacilitiesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-base-facilities.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-base-facilities.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds):
        x, y = self.steps[step]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_reference_receipt_and_prior_city_prefix(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 25)
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        cached = validate_observations(read_json(UI / "observations/smac-gog-classic-scenario-base-population.json"),
                                       read_json(UI / "cases/classic-scenario-base-population.json"))
        accepted = cached[self.case["input"]["city_editor_prefix"]]
        self.assertEqual(self.output["prefix"], accepted["prefix"])
        self.assertEqual(self.trace[:9], accepted["trace"][:9])
        self.assertEqual(self.points["facility-menu"]["menu"], accepted["trace"][9]["paint"]["menu"])

    def test_inventory_geometry_focus_status_and_original_controls(self):
        first = self.points["removed-reread"]["inventory"]
        rows = first["rows"]
        self.assertEqual(first["title"], {"label": "EDIT FACILITIES (GAIA'S LANDING)", "bounds": [392, 243, 624, 256]})
        self.assertEqual(first["title_frame"], [120, 236, 904, 260])
        self.assertEqual(first["list_frame"], [123, 267, 899, 498])
        self.assertEqual([r["label"]["label"] for r in rows], [
            "HEADQUARTERS", "CHILDREN'S CRECHE", "RECYCLING TANKS", "PERIMETER DEFENSE", "TACHYON FIELD",
            "RECREATION COMMONS", "ENERGY BANK", "NETWORK NODE", "BIOLOGY LAB", "SKUNKWORKS",
            "HOLOGRAM THEATRE", "PARADISE GARDEN",
        ])
        self.assertEqual([row["bounds"] for row in rows],
                         [[126, top, 876, top + 16] for top in range(270, 480, 19)])
        self.assertEqual(first["scrollbar"], {
            "up": [878, 274, 894, 288], "track": [876, 290, 895, 476],
            "thumb": [877, 292, 895, 310], "down": [878, 477, 894, 490],
        })
        self.assertEqual({k: v["bounds"] for k, v in first["buttons"].items()},
                         {"toggle": [126, 510, 508, 530], "done": [514, 510, 896, 530]})
        for identity, focus, tanks in (
            ("facilities-baseline", 0, False), ("recycling-focused", 2, False),
            ("recycling-toggled-on", 2, True), ("installed-reread", 0, True),
            ("installed-focused", 2, True), ("recycling-toggled-off", 2, False),
            ("removed-reread", 0, False),
        ):
            with self.subTest(identity=identity):
                panel = self.points[identity]["inventory"]
                stable = ("title", "title_frame", "list_frame", "buttons")
                self.assertEqual({k: panel[k] for k in stable}, {k: first[k] for k in stable})
                covered = identity in ("facilities-baseline", "recycling-focused")
                if covered:
                    self.assertEqual(panel["tooltip"], {
                        "label": "EDIT: EDIT THIS BASE WHEN CREATING A SCENARIO", "bounds": [654, 282, 905, 296],
                    })
                    self.assertEqual(panel["scrollbar"], {**first["scrollbar"], "up": [881, 274, 891, 282],
                                                          "thumb": [877, 296, 895, 310]})
                else:
                    self.assertIsNone(panel["tooltip"])
                    self.assertEqual(panel["scrollbar"], first["scrollbar"])
                self.assertEqual([index for index, row in enumerate(panel["rows"]) if row["selected"]], [focus])
                self.assertEqual([index for index, row in enumerate(panel["rows"]) if row["status"] is None],
                                 [0, 1] if covered else [])
                present = [index for index, row in enumerate(panel["rows"])
                           if row["status"] is not None and row["status"]["label"] == "PRESENT"]
                self.assertEqual(present, [] if covered else ([0, 2] if tanks else [0]))
                self.assertEqual(panel["rows"][2]["status"],
                                 {"label": "PRESENT", "bounds": [805, 310, 872, 322]} if tanks else
                                 {"label": "NOT AVAILABLE", "bounds": [784, 310, 873, 322]})
        option, = (row for row in self.points["facility-menu"]["menu"]["rows"]
                   if row.get("label") == "EDIT BASE FACILITIES")
        self.inside("facility-menu", self.points["editor-city"]["edit_base"]["bounds"])
        self.inside("facilities-baseline", option["bounds"])
        for p in ("recycling-focused", "installed-focused"):
            self.inside(p, rows[2]["bounds"])
        for p in ("recycling-toggled-on", "recycling-toggled-off"):
            self.inside(p, first["buttons"]["toggle"]["bounds"])
        for p in ("install-editor-done", "remove-editor-done", "restored-editor-done"):
            self.inside(p, first["buttons"]["done"]["bounds"])

    def test_facilities_paint_changes_before_resource_totals_refresh(self):
        title = {"label": "BASE FACILITIES", "bounds": [721, 106, 834, 116]}
        original = {"title": title, "rows": [{"label": "HEADQUARTERS", "bounds": [720, 126, 794, 137]}]}
        installed = {**original, "rows": [*original["rows"], {"label": "RECYCLING TANKS", "bounds": [720, 140, 808, 151]}]}
        for name, facilities in (
            ("facilities-baseline", original), ("recycling-focused", original),
            ("recycling-toggled-on", installed), ("install-editor-done", installed),
            ("installed-city-reopened", installed), ("installed-reread", installed),
            ("recycling-toggled-off", original), ("remove-editor-done", original),
            ("removed-city-reopened", original), ("removed-reread", original),
        ):
            self.assertEqual(self.points[name]["facilities"], facilities)
        labels = {"nutrients": [348, 334, 411, 343], "minerals": [351, 355, 409, 364], "energy": [357, 376, 401, 385]}
        for name, delta in (("install-editor-done", 0), ("installed-city-reopened", 1), ("remove-editor-done", 1),
                            ("removed-city-reopened", 0), ("restored-editor-done", 0)):
            paint = self.points[name]
            self.assertEqual(paint["intakes"], {
                k: {"label": {"label": k.upper(), "bounds": v}, "change_from_start": delta} for k, v in labels.items()
            })
            self.assertEqual(paint["year"]["label"], "M.Y. 2101")
            self.assertEqual(paint["city"]["project"], self.points["editor-city"]["city"]["project"])
            self.assertEqual(paint["inhabitants"], self.points["editor-city"]["inhabitants"])
        self.assertEqual(self.steps["installed-city-reopened"]["actions"], ["Enter"])
        self.assertEqual(self.steps["removed-city-reopened"]["actions"], ["Enter"])

    def test_fixed_mineral_stock_and_same_visible_map(self):
        self.assertEqual(self.output["preserved"], {
            "selected_tile": True, "map_base_anchor": True, "visible_treasury": True,
        })
        for identity in ("editor-map", "installed-map", "removed-map", "restored-map"):
            self.assertEqual(self.points[identity], self.points["stock-map"])
        grid = self.points["facilities-baseline"]["stock_grid"]
        self.assertEqual(grid["stock"], 12)
        self.assertEqual(len(grid["cells"]), 20)
        self.assertEqual([cell["index"] for cell in grid["cells"] if cell["filled"]], list(range(1, 13)))
        for identity, paint in self.points.items():
            if "stock_grid" in paint:
                self.assertEqual(paint["stock_grid"], grid, identity)


if __name__ == "__main__":
    unittest.main()
