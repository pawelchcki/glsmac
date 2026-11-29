"""Verify original Advanced Governor Settings and concurrent city priorities."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicAdvancedGovernorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-advanced-governor.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-advanced-governor.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds):
        x, y = self.steps[step]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_original_repeat_and_frozen_governor_city(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 27)
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        observed = validate_observations(read_json(UI / "observations/smac-gog-classic-city-governor.json"),
                                         read_json(UI / "cases/classic-city-governor.json"))
        prior = observed[self.case["input"]["governor_prefix"]]
        self.assertEqual(self.output["prefix"], prior["prefix"])
        self.assertEqual(self.trace[:2], prior["trace"][:2])
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True, "treasury": True})

    def test_all_settings_rows_and_real_cancel_and_ok(self):
        baseline = self.points["advanced-baseline"]["settings"]
        options = baseline["options"]
        self.assertEqual(baseline["title"], {"label": "GOVERNOR SETTINGS FOR GAIA'S LANDING",
                                             "bounds": [358, 146, 658, 156]})
        self.assertEqual(baseline["title_frame"], [176, 139, 847, 163])
        self.assertEqual(baseline["options_frame"], [179, 170, 842, 594])
        self.assertEqual({k: v["bounds"] for k, v in baseline["buttons"].items()},
                         {"ok": [183, 606, 508, 626], "cancel": [514, 606, 839, 626]})
        self.assertEqual([r["text"]["label"] for r in options], [
            "GOVERNOR IS ACTIVE.",
            "GOVERNOR MAY USE MULTIPLE PRIORITIES (E.G. EXPLORE AND DISCOVER), OR NO PRIORITIES.",
            'GOVERNOR SETS NEW UNITS TO "FULLY AUTOMATE".',
            "GOVERNOR MANAGES CITIZENS AND SPECIALISTS (INCLUDING DRONE RIOTS).",
            "GOVERNOR MANAGES PRODUCTION.", "GOVERNOR MAY PRODUCE SCOUT/EXPLORATION UNITS.",
            "GOVERNOR MAY PRODUCE LAND COMBAT UNITS.", "GOVERNOR MAY PRODUCE NAVAL COMBAT UNITS.",
            "GOVERNOR MAY PRODUCE AIR COMBAT UNITS.", "GOVERNOR MAY PRODUCE LAND DEFENSE UNITS.",
            "GOVERNOR MAY PRODUCE AIR DEFENSE UNITS.", "GOVERNOR MAY PRODUCE PROTOTYPES.",
            "GOVERNOR MAY PRODUCE TRANSPORTS.", "GOVERNOR MAY PRODUCE PROBE TEAMS.",
            "GOVERNOR MAY PRODUCE TERRAFORMERS.", "GOVERNOR MAY PRODUCE COLONY PODS.",
            "GOVERNOR MAY PRODUCE BASE FACILITIES.", "GOVERNOR MAY PRODUCE SECRET PROJECTS.",
            "GOVERNOR MAY HURRY PRODUCTION.",
        ])
        self.assertEqual([row["bounds"] for row in options], [[206, y, 839, y + 19] for y in range(174, 572, 22)])
        self.assertEqual([row["checkbox"] for row in options], [[185, y, 203, y + 18] for y in range(174, 572, 22)])
        self.assertEqual([i for i, r in enumerate(options) if not r["checked"]], [1, 2, 18])
        self.assertEqual(self.points["multiple-cancel-reread"]["settings"], baseline)
        changed = [dict(row, checked=True) if i == 1 else row for i, row in enumerate(options)]
        for point in ("multiple-cancel-draft", "multiple-ok-draft", "multiple-committed-reread"):
            self.assertEqual(self.points[point]["settings"], {**baseline, "options": changed})
        settings_off = [dict(row, checked=False) if i == 0 else row for i, row in enumerate(changed)]
        self.assertEqual(self.points["off-multiple-setting-reread"]["settings"], {**baseline, "options": settings_off})
        for point in ("multiple-cancel-draft", "multiple-ok-draft"):
            self.inside(point, options[1]["checkbox"])
        self.inside("cancelled-report", baseline["buttons"]["cancel"]["bounds"])
        self.inside("multiple-applied-report", baseline["buttons"]["ok"]["bounds"])

    def test_original_report_recalculates_only_after_confirmation(self):
        initial, selected, cancelled, applied = (self.points[s]["row"] for s in
                                                 ("starting-report", "selected-report", "cancelled-report",
                                                  "multiple-applied-report"))
        self.assertFalse(initial["selected"])
        self.assertTrue(selected["selected"])
        self.assertEqual(selected, cancelled)
        self.assertEqual((selected["project"]["label"], selected["project_cost"]), ("FORMERS", 20))
        self.assertEqual((applied["project"]["label"], applied["project_cost"]), ("COLONY POD", 30))
        self.assertEqual(applied["project"], {"label": "COLONY POD", "bounds": [492, 74, 554, 85]})
        command, = (item for item in self.points["selected-report"]["governor"]["governor_buttons"]
                    if item["label"]["text"] == "ADVANCED SETTINGS")
        self.inside("advanced-baseline", command["bounds"])
        self.assertEqual(self.points["off-report-open"]["row"]["status"],
                         {"label": "GOVERNOR OFF", "bounds": [260, 85, 332, 94]})
        self.assertEqual(self.points["off-settings-closed"]["row"]["project"], applied["project"])

    def test_actual_concurrent_city_priorities_and_final_automation_state(self):
        for identity, active, selected in (
            ("city-after-confirm", True, []), ("explore-added", True, ["EXPLORE"]),
            ("discover-added", True, ["EXPLORE", "DISCOVER"]),
            ("both-priorities-reread", True, ["EXPLORE", "DISCOVER"]),
            ("explore-removed", True, ["DISCOVER"]), ("last-priority-removed", False, []),
        ):
            p = self.points[identity]
            strip = p["governor"]
            self.assertEqual(strip["governor"]["enabled"], active)
            highlighted = sorted((r for r in strip.values() if r.get("selected")), key=lambda row: row["bounds"][0])
            self.assertEqual([row["label"]["label"] for row in highlighted], selected)
            self.assertEqual(p["project"], {"label": "COLONY POD", "bounds": [32, 643, 108, 652]})
            self.assertEqual(p["year"]["label"], "M.Y. 2101")
            self.assertEqual(p["population"]["population"], 1)
        self.assertEqual(self.points["discover-added"], self.points["both-priorities-reread"])
        controls = self.points["city-after-confirm"]["governor"]
        for p in ("explore-added", "explore-removed"):
            self.inside(p, controls["governor-explore"]["bounds"])
        for p in ("discover-added", "last-priority-removed"):
            self.inside(p, controls["governor-discover"]["bounds"])
        for p in ("map-before-priorities", "map-with-two-priorities", "off-map", "advanced-route-closed"):
            self.assertEqual(self.points[p], self.points["stock-map"])


if __name__ == "__main__":
    unittest.main()
