"""Check original classic Scout Home confirmation and visible base support."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
COLONY = "GAIA'S LANDING"
SCOUT = "SCOUT PATROL"


class ClassicScenarioEditHomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-edit-home.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-edit-home.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds):
        x, y = self.steps[step]["actions"][-1]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_pinned_original_exact_repeats_and_city_prefix(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        self.assertEqual(len(self.trace), 28)
        city = validate_observations(
            read_json(UI / "observations/smac-gog-classic-city-production-locations.json"),
            read_json(UI / "cases/classic-city-production-locations.json"),
        )[self.case["input"]["city_prefix"]]
        self.assertEqual(self.output["prefix"], city["prefix"])
        for point, accepted in zip(self.trace[:2], city["trace"], strict=False):
            self.assertEqual(point["paint"],
                             {k: v for k, v in accepted["locations"].items() if k not in ("space", "size")})
        self.assertEqual(self.output["preserved"],
                         {"selected_tile": True, "map_base_anchor": True, "treasury": True, "city_minerals": True})

    def test_home_chooser_commit_and_restore_on_the_same_scout(self):
        start = self.points["home-open"]["home"]
        picked = self.points["home-base-focused"]["home"]
        self.assertEqual(start["title"], {"label": "SELECT HOME BASE", "bounds": [440, 266, 580, 276]})
        self.assertEqual((start["title_frame"], start["list_frame"]), ([205, 259, 819, 283], [208, 290, 814, 331]))
        self.assertEqual([row["label"] for row in start["rows"]], ["NONE", COLONY])
        self.assertEqual([row["bounds"] for row in start["rows"]], [[211, 293, 811, 309], [211, 312, 811, 328]])
        self.assertEqual([row["selected"] for row in start["rows"]], [True, False])
        self.assertEqual([row["selected"] for row in picked["rows"]], [False, True])
        self.assertEqual({k: v["bounds"] for k, v in start["buttons"].items()},
                         {"ok": [211, 343, 508, 363], "cancel": [514, 343, 811, 363]})
        self.inside("home-open", self.points["edit-baseline"]["edit"]["buttons"]["home"]["bounds"])
        self.inside("home-base-focused", start["rows"][1]["bounds"])
        self.inside("home-assigned", picked["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["home-committed-reread"]["home"], picked)
        self.inside("home-none-focused", picked["rows"][0]["bounds"])
        self.inside("home-restored", start["buttons"]["ok"]["bounds"])
        self.assertEqual(self.points["home-restored-reread"]["home"], start)
        self.inside("home-reread-closed", start["buttons"]["cancel"]["bounds"])

        original = self.points["independent-map"]
        assigned = self.points["home-assigned"]
        restored = self.points["home-restored"]
        self.assertEqual(original["unit"]["home"]["label"], "INDEPENDENT")
        self.assertEqual(assigned["unit"]["home"], {"label": COLONY, "bounds": [15, 684, 96, 695]})
        self.assertEqual({k: v for k, v in assigned["unit"].items() if k != "home"},
                         {k: v for k, v in original["unit"].items() if k != "home"})
        self.assertEqual(original["unit"], restored["unit"])
        self.assertEqual(original["unit"], self.points["editor-map-restored"]["unit"])
        for view in (original, assigned, restored):
            self.assertEqual(view["stack"], original["stack"])
            self.assertEqual(view["year"]["label"], "MISSION YEAR 2101")
            self.assertEqual([row["name"] for row in view["stack"]["occupants"]], [COLONY, SCOUT])
            self.assertEqual([row["selected"] for row in view["stack"]["occupants"]], [False, True])

    def test_city_support_roster_adds_and_removes_exactly_one_icon(self):
        before, assigned, restored = (self.points[key] for key in (
            "support-independent", "support-assigned", "support-restored",
        ))
        for report in (before, assigned, restored):
            self.assertEqual(report["base"], {"label": COLONY, "bounds": [401, 590, 623, 614]})
            self.assertEqual([row["glyph"]["label"] for row in report["tabs"].values() if row["selected"]], ["SUPPORT"])
            self.assertEqual(report["tabs"]["support"]["bounds"], [448, 299, 576, 319])
            self.assertEqual(report["roster"]["frame"], [783, 571, 1016, 759])
            self.assertEqual(report["roster"]["title"], {"label": "FORCES SUPPORTED", "bounds": [826, 579, 971, 589]})
        self.assertEqual(before["roster"]["supported_icons"], [])
        self.assertEqual(assigned["roster"]["supported_icons"], [[890, 658, 905, 685]])
        self.assertEqual(before["roster"], restored["roster"])
        self.assertEqual(before["roster"]["stationed"], assigned["roster"]["stationed"])
        self.assertEqual(assigned["roster"]["stationed"]["stats"]["label"], "1-1-1")
        self.inside("support-independent", before["tabs"]["support"]["bounds"])
        self.inside("supported-scout-open", assigned["roster"]["supported_icons"][0])

    def test_support_card_opens_named_scout_context_and_escape_preserves_it(self):
        report = self.points["supported-scout-open"]
        menu = report["unit_menu"]
        self.assertEqual(menu["frame"], [716, 550, 899, 672])
        self.assertEqual([r["glyph"]["label"] if "glyph" in r else None for r in menu["rows"]],
                         ["ACTIVATE UNIT", "EDIT UNIT", None, "SLEEP / BOARD TRANSPORT", "HOLD", "DISBAND"])
        self.assertTrue(menu["rows"][2]["separator"])
        self.assertEqual([r["bounds"] for r in menu["rows"]],
                         [[716, y, 899, y + 20] for y in range(550, 651, 20)])
        unit = report["selected_unit"]
        self.assertEqual(unit["name"], {"label": SCOUT, "bounds": [25, 643, 115, 652]})
        self.assertEqual(unit["home"], {"label": COLONY, "bounds": [17, 687, 98, 698]})
        self.assertEqual((unit["moves"]["label"], unit["order"]["label"]), ("MOVES:1", "NO ORDERS"))
        self.assertEqual(self.steps["supported-scout-close"]["actions"], ["Escape"])
        self.assertEqual(self.points["supported-scout-close"], self.points["support-assigned"])


if __name__ == "__main__":
    unittest.main()
