"""Check the original classic Scout Objective flag and its reversible score effect."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicScenarioUnitObjectiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-unit-objective.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-unit-objective.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds, action=-1):
        x, y = self.steps[step]["actions"][action]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_two_original_runs_with_stock_editor_activation(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.output["size"], [1024, 768])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(len(self.trace), 30)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        accepted = validate_observations(
            read_json(UI / "observations/smac-gog-classic-scenario-edit-unit.json"),
            read_json(UI / "cases/classic-scenario-edit-unit.json"),
        )[self.case["input"]["editor_prefix"]]
        self.assertEqual(self.output["prefix"], accepted["prefix"])
        self.assertEqual(self.trace[:4], accepted["trace"][:4])
        self.assertEqual({p["year"]["label"] for p in self.points.values()}, {"MISSION YEAR 2101"})

    def test_original_victory_target_draft_ok_reread_and_restoration(self):
        baseline = self.points["parameters-baseline"]["parameters"]
        fields = baseline["fields"]
        self.assertEqual(baseline["title_frame"], [190, 259, 834, 283])
        self.assertEqual(baseline["field_frame"], [193, 290, 829, 460])
        self.assertEqual([f["label"]["label"] for f in fields], [
            "OBJECTIVES REQUIRED FOR VICTORY:", "OBJECTIVES FOR SUDDEN DEATH VICTORY:",
            "POINTS FOR EACH OBJECTIVE ACHIEVED:", "BONUS POINTS FOR ACHIEVING VICTORY:",
            "STARTING YEAR OF TIME FRAME:", "FINAL YEAR OF SCENARIO:", "CURRENT SUNSPOT TURNS-TO-GO:",
        ])
        self.assertEqual([f["value"] for f in fields], [9999, 9999, 0, 0, 2100, 2600, -1])
        self.assertEqual({key: value["bounds"] for key, value in baseline["buttons"].items()},
                         {"ok": [196, 472, 508, 492], "cancel": [514, 472, 826, 492]})
        for point, value, glyph, selection in (
            ("victory-target-two-draft", 2, [457, 298, 464, 310], None),
            ("victory-target-two-reread", 2, [457, 298, 464, 310], [457, 294, 465, 314]),
            ("victory-target-restored-draft", 9999, [457, 298, 488, 310], None),
        ):
            with self.subTest(point=point):
                updated = self.points[point]["parameters"]["fields"]
                self.assertEqual(updated[1:], fields[1:])
                self.assertEqual(updated[0],
                                 {**fields[0], "value": value, "value_bounds": glyph, "selection": selection})
        self.assertEqual(self.points["parameters-restored-reread"]["parameters"], baseline)
        self.inside("victory-target-two-draft", fields[0]["selection"], 0)
        for step in ("victory-target-applied", "victory-target-restored-ok"):
            self.inside(step, baseline["buttons"]["ok"]["bounds"])
        self.inside("parameters-closed", baseline["buttons"]["cancel"]["bounds"])

    def test_switch_and_reversal_are_committed_and_observed_in_report(self):
        baseline = self.points["scout-objective-baseline"]["edit"]
        first = baseline["options"][0]
        self.assertEqual(first, {
            "label": "UNIT COUNTS AS OBJECTIVE.", "checked": False,
            "glyph": {"label": "UNIT COUNTS AS OBJECTIVE.", "bounds": [180, 298, 348, 310]},
            "checkbox": [155, 294, 173, 312], "bounds": [176, 294, 869, 313],
        })
        checked = {**baseline, "options": [{**first, "checked": True}, *baseline["options"][1:]]}
        for identity in ("objective-checked-draft", "objective-checked-reread"):
            self.assertEqual(self.points[identity]["edit"], checked)
        self.assertEqual(self.points["objective-cleared-draft"]["edit"], baseline)
        for mode in ("checked", "cleared"):
            self.inside(f"objective-{mode}-draft", first["checkbox"])
            self.inside(f"objective-{mode}-ok", baseline["buttons"]["ok"]["bounds"])

        zero = self.points["objectives-before-scout"]["objectives"]
        one = self.points["objectives-with-scout"]["objectives"]
        self.assertEqual(self.points["objectives-without-scout"]["objectives"], zero)
        self.assertEqual((zero["required"], zero["sudden_death"], zero["achieved"]), (2, 9999, 0))
        self.assertEqual(zero["title_frame"], [175, 259, 849, 283])
        self.assertEqual(zero["body_frame"], [175, 287, 849, 476])
        self.assertEqual(zero["ok"]["bounds"], [181, 482, 841, 502])
        self.assertEqual(zero["lines"], [
            {"label": "SCENARIO OBJECTIVES", "bounds": [444, 313, 582, 328]},
            {"label": "OBJECTIVES NEEDED FOR VICTORY: 2", "bounds": [403, 353, 625, 368]},
            {"label": "OBJECTIVES NEEDED FOR SUDDEN DEATH VICTORY: 9999", "bounds": [344, 393, 689, 408]},
            {"label": "OBJECTIVES ACHIEVED SO FAR: 0", "bounds": [412, 433, 614, 448]},
        ])
        self.assertEqual(one, {**zero, "achieved": 1, "lines": [
            *zero["lines"][:3], {"label": "OBJECTIVES ACHIEVED SO FAR: 1", "bounds": [412, 433, 612, 448]},
        ]})
        for state in ("initial", "marked", "cleared"):
            self.inside(f"{state}-review-closed", zero["ok"]["bounds"])

    def test_same_selected_scout_and_map_after_reversal(self):
        self.assertEqual(self.output["preserved"], {"selected_tile": True, "map_base_anchor": True, "treasury": True})
        baseline = self.points["target-set-map"]
        self.assertEqual(baseline["unit"]["frame"], [8, 571, 136, 759])
        self.assertEqual(baseline["unit"]["home"]["label"], "INDEPENDENT")
        self.assertEqual(baseline["unit"]["moves"]["label"], "MOVES:1")
        self.assertEqual(baseline["unit"]["order"]["label"], "NO ORDERS")
        self.assertEqual([(row["name"], row["selected"]) for row in baseline["stack"]["occupants"]],
                         [("GAIA'S LANDING", False), ("SCOUT PATROL", True)])
        for identity in ("marked-objective-map", "cleared-objective-map", "restored-starting-target-map",
                         "default-target-objectives-key", "editor-map-restored"):
            self.assertEqual(self.points[identity], baseline)
        self.assertEqual(self.steps["default-target-objectives-key"]["actions"], ["equal"])
        self.assertFalse(baseline["menu_open"])


if __name__ == "__main__":
    unittest.main()
