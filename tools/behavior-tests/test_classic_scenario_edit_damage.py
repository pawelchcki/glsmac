"""Check original classic damage edit, flag indicators, and HUD cap."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicScenarioEditDamageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-edit-damage.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-edit-damage.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds, action=-1):
        x, y = self.steps[step]["actions"][action]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_original_repeats_and_zero_data_prefix(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(p["id"], p["view"]) for p in self.trace],
                         [(s["id"], s["view"]) for s in self.steps.values()])
        self.assertEqual(len(self.trace), 29)
        accepted = validate_observations(
            read_json(UI / "observations/smac-gog-classic-scenario-edit-unit.json"),
            read_json(UI / "cases/classic-scenario-edit-unit.json"),
        )[self.case["input"]["vehicle_edit_prefix"]]
        self.assertEqual(self.case["input"]["vehicle_edit_prefix_checkpoints"], 6)
        self.assertEqual(self.trace[1:7], accepted["trace"][:6])
        self.assertEqual(self.output["prefix"], accepted["prefix"])
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True, "treasury": True})
        self.assertEqual({p["year"]["label"] for p in self.points.values()}, {"MISSION YEAR 2101"})

    def test_data_fields_drafts_and_original_ok_reread(self):
        baseline = self.points["data-open"]["data"]
        fields = baseline["fields"]
        self.assertEqual(baseline["field_frame"], [208, 290, 814, 368])
        self.assertEqual([f["label"]["label"] for f in fields],
                         ["DAMAGE INCURRED (TIMES TEN):", "MOVES EXPENDED (TIMES THREE):", "YEAR TO END LURKING"])
        self.assertEqual(fields[0]["label"]["bounds"], [215, 298, 412, 313])
        self.assertEqual(fields[0]["selection"], [431, 294, 439, 314])
        self.assertEqual([f["value"] for f in fields], [0, 0, 0])
        self.assertEqual({key: b["bounds"] for key, b in baseline["buttons"].items()},
                         {"ok": [211, 380, 508, 400], "cancel": [514, 380, 811, 400]})
        for point, printed, bounds, selection in (
            ("damage-five-draft", "05", [431, 298, 446, 310], None),
            ("damage-five-reread", "5", [431, 298, 438, 310], [431, 294, 439, 314]),
            ("first-restore-draft", "0", [431, 298, 438, 310], None),
            ("damage-ten-draft", "10", [432, 298, 446, 310], None),
            ("damage-ten-reread", "10", [432, 298, 446, 310], [431, 294, 447, 314]),
            ("damage-eleven-draft", "11", [432, 298, 444, 310], None),
            ("damage-eleven-reread", "11", [432, 298, 444, 310], [431, 294, 447, 314]),
            ("last-restore-draft", "0", [431, 298, 438, 310], None),
        ):
            with self.subTest(point=point):
                updated = self.points[point]["data"]["fields"]
                self.assertEqual(updated[1:], fields[1:])
                self.assertEqual(updated[0]["value"], int(printed))
                self.assertEqual(updated[0]["rendered_value"], printed)
                self.assertEqual(updated[0]["value_bounds"], bounds)
                self.assertEqual(updated[0]["selection"], selection)
        for point in ("first-zero-reread", "last-zero-reread"):
            self.assertEqual(baseline, self.points[point]["data"])
        self.inside("damage-five-draft", fields[0]["selection"], 0)
        for point in ("damage-fifty-applied", "first-restore-ok", "damage-hundred-applied",
                      "damage-hud-cap", "last-restore-ok"):
            self.inside(point, baseline["buttons"]["ok"]["bounds"])
        self.inside("data-closed", baseline["buttons"]["cancel"]["bounds"])

    def test_damaged_hud_colors_same_stack_display_cap_and_restoration(self):
        baseline, fifty, hundred, above = (self.points[identity] for identity in
                                          ("baseline-map", "damage-fifty-applied", "damage-hundred-applied",
                                           "damage-hud-cap"))
        self.assertEqual(baseline["unit"]["damage"], None)
        self.assertEqual(fifty["unit"]["damage"], {
            "label": {"label": "DAMAGED:", "bounds": [15, 712, 71, 723]},
            "amount": {"label": "50%", "bounds": [75, 712, 99, 721]},
            "rgb": [255, 255, 0],
        })
        self.assertEqual(hundred["unit"]["damage"], {
            "label": {"label": "DAMAGED:", "bounds": [15, 712, 71, 723]},
            "amount": {"label": "100%", "bounds": [75, 712, 106, 721]},
            "rgb": [255, 0, 0],
        })
        self.assertEqual(hundred, above)
        self.assertEqual(baseline["flag_bars"], {
            "unit": {"bounds": [20, 583, 22, 604], "rgb": [0, 255, 0]},
            "stack": {"bounds": [217, 714, 219, 735], "rgb": [0, 255, 0]},
        })
        self.assertEqual(fifty["flag_bars"], {
            "unit": {"bounds": [20, 583, 22, 593], "rgb": [255, 255, 0]},
            "stack": {"bounds": [217, 714, 219, 724], "rgb": [255, 255, 0]},
        })
        self.assertEqual(hundred["flag_bars"], {"unit": None, "stack": None})
        self.assertEqual(baseline["unit"]["order"]["bounds"], [15, 712, 70, 721])
        for point in (fifty, hundred, above):
            self.assertEqual(point["unit"]["order"], {"label": "NO ORDERS", "bounds": [15, 726, 70, 735]})
            self.assertEqual(point["unit"]["moves"]["label"], "MOVES:1")
            self.assertEqual(point["stack"], baseline["stack"])
        self.assertEqual([row["name"] for row in baseline["stack"]["occupants"]], ["GAIA'S LANDING", "SCOUT PATROL"])
        for identity in ("first-restore-ok", "last-restore-ok", "data-closed", "editor-map-restored"):
            restored = self.points[identity]
            self.assertEqual((restored["flag_bars"], restored["unit"], restored["stack"]),
                             (baseline["flag_bars"], baseline["unit"], baseline["stack"]))
        self.assertFalse(self.points["editor-map-restored"]["menu_open"])


if __name__ == "__main__":
    unittest.main()
