"""Verify original Classic Scout Lurker editing, turn readback and reversal."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicScenarioLurkingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-scenario-lurking.json")
        cls.case, cls.expiring_case = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-scenario-lurking.json")
        outputs = validate_observations(cls.record, suite)
        cls.output = outputs[cls.case["id"]]
        cls.expiring_output = outputs[cls.expiring_case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point["paint"] for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def inside(self, step, bounds, action=-1):
        x, y = self.steps[step]["actions"][action]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (step, (x, y), bounds))

    def test_repeat_uses_stock_classic_editor_prefix(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        prior = validate_observations(read_json(UI / "observations/smac-gog-classic-scenario-edit-unit.json"),
                                      read_json(UI / "cases/classic-scenario-edit-unit.json"))
        accepted = prior[self.case["input"]["editor_prefix"]]
        for case, output, checks in ((self.case, self.output, 33), (self.expiring_case, self.expiring_output, 26)):
            with self.subTest(case=case["id"]):
                self.assertEqual(output["prefix"], accepted["prefix"])
                trace = output["trace"]
                self.assertEqual(len(trace), checks)
                self.assertEqual(trace[:4], accepted["trace"][:4])
                self.assertEqual([(point["id"], point["view"]) for point in trace],
                                 [(step["id"], step["view"]) for step in case["input"]["steps"]])
        self.assertEqual(self.points["unit-original"], accepted["trace"][4]["paint"])
        self.assertEqual(self.points["data-original"], accepted["trace"][5]["paint"])

    def test_cancel_commit_and_reversal_of_lurker_checkbox(self):
        initial = self.points["unit-original"]["edit"]
        lurker = initial["options"][4]
        self.assertEqual(lurker, {
            "label": 'UNIT IS A "LURKER": DON\'T MOVE UNTIL PLAYER ADJACENT.',
            "checked": False,
            "glyph": {"label": 'UNIT IS A "LURKER": DON\'T MOVE UNTIL PLAYER ADJACENT.',
                      "bounds": [180, 386, 526, 398]},
            "checkbox": [155, 382, 173, 400],
            "bounds": [176, 382, 869, 401],
        })
        self.assertEqual(initial, self.points["flag-cancel-reread"]["edit"])
        for identity in ("flag-cancel-draft", "flag-confirm-draft", "flag-confirm-reread", "flag-before-turn",
                         "flag-after-turn", "flag-before-restore", "flag-restore-draft", "flag-restored-reread"):
            with self.subTest(identity=identity):
                panel = self.points[identity]["edit"]
                checked = identity not in ("flag-restore-draft", "flag-restored-reread")
                expected = [*initial["options"]]
                expected[4] = {**lurker, "checked": checked}
                self.assertEqual(panel["options"], expected)
                self.assertEqual(panel["buttons"], initial["buttons"])
                self.assertEqual(panel["list_frame"], initial["list_frame"])
        for identity in ("flag-cancel-draft", "flag-confirm-draft", "flag-restore-draft"):
            self.inside(identity, lurker["checkbox"])
        self.inside("flag-cancel", initial["buttons"]["cancel"]["bounds"])
        self.inside("flag-confirm", initial["buttons"]["ok"]["bounds"])
        self.inside("flag-restore-confirm", initial["buttons"]["ok"]["bounds"])

    def test_expiry_draft_actual_readback_countdown_and_zero_restore(self):
        original = self.points["data-original"]["data"]
        fields = original["fields"]
        self.assertEqual([f["label"]["label"] for f in fields],
                         ["DAMAGE INCURRED (TIMES TEN):", "MOVES EXPENDED (TIMES THREE):", "YEAR TO END LURKING"])
        self.assertEqual(fields[2]["label"]["bounds"], [214, 344, 350, 359])
        self.assertEqual([f["value"] for f in fields], [0, 0, 0])
        self.assertEqual(self.points["expiry-restored-reread"]["data"], original)
        for identity, value, glyph, selection in (
            ("expiry-draft", "2102", [431, 344, 462, 356], None),
            ("expiry-before-turn", "54", [431, 344, 446, 356], [431, 340, 447, 360]),
            ("expiry-after-turn", "53", [431, 344, 446, 356], [431, 340, 447, 360]),
            ("expiry-restore-draft", "0", [431, 344, 438, 356], None),
        ):
            with self.subTest(identity=identity):
                updated = self.points[identity]["data"]
                changed = {**fields[2], "rendered_value": value, "value": int(value),
                           "value_bounds": glyph, "selection": selection}
                self.assertEqual(updated, {**original, "fields": [*fields[:2], changed]})
        self.inside("expiry-draft", fields[2]["selection"], 0)
        self.inside("expiry-restore-draft", self.points["expiry-after-turn"]["data"]["fields"][2]["selection"], 0)
        for identity in ("expiry-confirmed", "expiry-restore-confirm"):
            self.inside(identity, original["buttons"]["ok"]["bounds"])

    def test_normal_turn_and_stationary_original_scout(self):
        disabled = self.points["editor-disabled-for-turn"]
        self.assertEqual(disabled["notice"]["label"], "SCENARIO EDITOR DEACTIVATED.")
        before = self.points["scout-before-turn"]
        after = self.points["scout-after-normal-turn"]
        self.assertEqual((before["year"]["label"], after["year"]["label"]), ("MISSION YEAR 2101", "MISSION YEAR 2102"))
        self.assertEqual(after, {**before, "year": after["year"]})
        self.assertEqual(self.points["scout-after-restoration"], after)
        self.assertEqual(after["unit"]["home"]["label"], "INDEPENDENT")
        self.assertEqual(after["unit"]["moves"]["label"], "MOVES:1")
        self.assertEqual(after["unit"]["order"]["label"], "NO ORDERS")
        self.assertEqual([(row["name"], row["selected"]) for row in after["stack"]["occupants"]],
                         [("GAIA'S LANDING", False), ("SCOUT PATROL", True)])
        self.assertEqual(self.output["preserved"],
                         {"selected_tile": True, "map_base_anchor": True, "pre_turn_treasury": True})
        self.assertEqual(self.points["flag-after-turn"]["edit"]["title"], {"label": "EDITING UNIT"})
        self.assertEqual(self.points["flag-after-turn"]["edit"]["title_frame"], [146, 259, 877, 283])
        warning = self.points["normal-turn-warning"]["warning"]
        focused = self.points["normal-turn-accept-focused"]["warning"]
        self.assertEqual(warning["frame_bounds"], [266, 259, 757, 386])
        self.assertEqual(warning["ok"]["bounds"], [272, 392, 749, 412])
        self.assertTrue(warning["choices"]["cancel"]["selected"])
        self.assertTrue(focused["choices"]["yes"]["selected"])
        self.inside("normal-turn-warning", before["turn_complete"]["bounds"])
        self.inside("normal-turn-accept-focused", warning["choices"]["yes"]["bounds"])
        self.inside("scout-after-normal-turn", focused["ok"]["bounds"])

    def test_lurker_automatically_clears_when_field_reaches_zero(self):
        points = {point["id"]: point["paint"] for point in self.expiring_output["trace"]}
        self.assertEqual(self.expiring_output["preserved"], self.output["preserved"])
        initial = points["data-original"]["data"]
        one = {**initial["fields"][2], "value": 1, "rendered_value": "1", "value_bounds": [432, 344, 436, 356]}
        draft = {**initial, "fields": [*initial["fields"][:2], {**one, "selection": None}]}
        self.assertEqual(points["expiry-draft"]["data"], draft)
        self.assertEqual(points["expiry-before-turn"]["data"], {**initial, "fields": [*initial["fields"][:2], one]})
        self.assertEqual(points["expiry-after-turn"]["data"], initial)
        self.assertEqual(points["flag-before-turn"]["edit"], self.points["flag-before-turn"]["edit"])
        self.assertEqual(points["flag-expired-after-turn"]["edit"]["options"], points["unit-original"]["edit"]["options"])
        for name in ("scout-before-turn", "normal-turn-warning", "normal-turn-accept-focused", "scout-after-normal-turn"):
            self.assertEqual(points[name], self.points[name])
        self.assertEqual(points["scout-after-expiry"], points["scout-after-normal-turn"])


if __name__ == "__main__":
    unittest.main()
