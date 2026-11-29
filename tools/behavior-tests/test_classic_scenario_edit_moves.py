"""Check original classic Edit Vehicle Data and fractional Scout movement."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicScenarioEditMovesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-edit-moves.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-edit-moves.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds, action=-1):
        x, y = self.steps[step]["actions"][action]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_exact_original_repeats_and_draft_prefix(self):
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual([(p["id"], p["view"]) for p in self.trace], [(s["id"], s["view"]) for s in self.steps.values()])
        self.assertEqual(len(self.trace), 16)
        accepted = validate_observations(
            read_json(UI / "observations/smac-gog-classic-scenario-edit-unit.json"),
            read_json(UI / "cases/classic-scenario-edit-unit.json"),
        )[self.case["input"]["vehicle_edit_prefix"]]
        self.assertEqual(self.output["prefix"], accepted["prefix"])
        self.assertEqual(self.case["input"]["vehicle_edit_prefix_checkpoints"], 7)
        self.assertEqual(self.trace[:7], accepted["trace"][:7])
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True, "treasury": True})

    def test_real_edit_vehicle_data_commit_readback_and_restore(self):
        initial = self.points["data-open"]["data"]
        draft = self.points["moves-draft"]["data"]
        committed = self.points["moves-committed-reread"]["data"]
        restoring = self.points["moves-restore-draft"]["data"]
        restored = self.points["moves-restored-reread"]["data"]
        self.assertEqual(initial["title"], {"label": "EDIT VEHICLE DATA", "bounds": [443, 266, 576, 276]})
        self.assertEqual(initial["title_frame"], [205, 259, 819, 283])
        self.assertEqual(initial["field_frame"], [208, 290, 814, 368])
        self.assertEqual([field["label"]["label"] for field in initial["fields"]],
                         ["DAMAGE INCURRED (TIMES TEN):", "MOVES EXPENDED (TIMES THREE):", "YEAR TO END LURKING"])
        self.assertEqual(initial["buttons"], {
            "ok": {"bounds": [211, 380, 508, 400], "glyph": {"label": "OK", "bounds": [350, 384, 369, 396]}},
            "cancel": {"bounds": [514, 380, 811, 400], "glyph": {"label": "CANCEL", "bounds": [634, 384, 691, 396]}},
        })
        for panel, value, printed in ((initial, 0, "0"), (draft, 2, "02"), (committed, 2, "2"),
                                      (restoring, 0, "0"), (restored, 0, "0")):
            self.assertEqual(panel["fields"][1]["value"], value)
            self.assertEqual(panel["fields"][1]["rendered_value"], printed)
            self.assertEqual(panel["fields"][0], initial["fields"][0])
            self.assertEqual(panel["fields"][2], initial["fields"][2])
        self.assertEqual(draft["fields"][1]["value_bounds"], [430, 321, 446, 333])
        self.assertEqual(committed["fields"][1]["value_bounds"], [431, 321, 438, 333])
        self.assertEqual(restoring["fields"][1]["value_bounds"], [430, 321, 438, 333])
        self.assertIsNone(draft["fields"][1]["selection"])
        self.assertIsNone(restoring["fields"][1]["selection"])
        self.assertEqual(committed["fields"][1]["selection"], [431, 317, 439, 337])
        self.assertEqual(initial, restored)
        self.inside("moves-draft", initial["fields"][1]["selection"], 0)
        self.inside("moves-applied", draft["buttons"]["ok"]["bounds"])
        self.inside("moves-restore-draft", committed["fields"][1]["selection"], 0)
        self.inside("moves-restored", restoring["buttons"]["ok"]["bounds"])
        self.inside("moves-reread-closed", restored["buttons"]["cancel"]["bounds"])

    def test_fractional_movement_and_same_scout_stack(self):
        spent = self.points["moves-applied"]
        restored = self.points["moves-restored"]
        final = self.points["editor-map-restored"]
        self.assertEqual(spent["unit"]["moves"], {"label": "MOVES: 0 1/3", "bounds": [15, 698, 81, 707]})
        self.assertEqual(restored["unit"]["moves"], {"label": "MOVES:1", "bounds": [15, 698, 61, 707]})
        self.assertEqual({k: v for k, v in spent["unit"].items() if k != "moves"},
                         {k: v for k, v in restored["unit"].items() if k != "moves"})
        self.assertEqual(restored["unit"], final["unit"])
        self.assertEqual(spent["stack"], restored["stack"])
        self.assertEqual(restored["stack"], final["stack"])
        self.assertEqual([row["name"] for row in final["stack"]["occupants"]], ["GAIA'S LANDING", "SCOUT PATROL"])
        self.assertEqual([row["name"] for row in final["stack"]["occupants"] if row["selected"]], ["SCOUT PATROL"])
        self.assertEqual({point["year"]["label"] for point in self.points.values()}, {"MISSION YEAR 2101"})
        self.assertEqual(spent["unit"]["order"]["label"], "NO ORDERS")
        self.assertTrue(spent["menu_open"])
        self.assertFalse(final["menu_open"])


if __name__ == "__main__":
    unittest.main()
