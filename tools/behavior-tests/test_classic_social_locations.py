"""Verify original classic Social Engineering controls and allocation persistence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicSocialLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-social-locations.json")
        cls.record = read_json(UI / "observations/smac-gog-classic-social-locations.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}
        cls.opening = cls.points["opening"]["locations"]

    def allocation(self, identity):
        return self.points[identity]["locations"]["allocations"]

    def rates(self, identity):
        allocation = self.allocation(identity)
        return [allocation[key]["percent"] for key in ("economy", "psych", "labs")]

    def assert_click_in(self, identity, bounds, index=0):
        x, y = self.steps[identity]["clicks"][index]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, identity)

    def test_frozen_classic_prefix_and_matching_repeats(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["executable_sha256"], CLASSIC)
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["contract"], self.case["algorithm"])
        prefix = validate_observations(
            read_json(UI / "observations/smac-gog-classic-landing-locations.json"),
            read_json(UI / "cases/classic-landing-locations.json"),
        )
        self.assertEqual(self.output["prefix"], prefix[self.case["input"]["prefix"]])
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.case["input"]["steps"]])
        self.assertEqual(len(self.trace), 28)
        for point in self.trace:
            self.assertEqual(point["locations"]["size"], [1024, 768])
            self.assertEqual(point["locations"]["space"], "viewport-pixels-top-left")

    def test_first_social_guide_and_all_visible_policy_and_rating_controls(self):
        intro = self.points["intro"]["locations"]
        self.assertEqual(intro["pointer"], [324, 239, 436, 570])
        self.assertEqual(len(intro["message_lines"]), 5)
        self.assertEqual([(item["label"], item["plate_bounds"]) for item in intro["controls"]],
                         [("TOUR", [24, 725, 321, 745]), ("CONTINUE", [327, 725, 624, 745])])
        self.assert_click_in("opening", intro["controls"][1]["plate_bounds"])

        groups = self.opening["policies"]
        self.assertEqual([group["heading"]["label"] for group in groups],
                         ["POLITICS", "ECONOMICS", "VALUES", "FUTURE SOCIETY"])
        for group, model, y in zip(groups, ("FRONTIER", "SIMPLE", "SURVIVAL", "NONE"),
                                   (230, 303, 376, 449), strict=True):
            cells = group["cells"]
            self.assertEqual(len(cells), 4)
            self.assertEqual([item["selected_option"] for item in cells[1:]], [None] * 3)
            selected = cells[0]["selected_option"]
            self.assertEqual(selected["label"], model)
            self.assertEqual(selected["plate_bounds"], [140, y, 286, y + 20])
            self.assertTrue(all(cell["option_bounds"] and cell["modifier_frame"] for cell in cells))
        ratings = self.opening["society"]["ratings"]
        self.assertEqual([(row["label"]["label"], row["value"]["label"]) for row in ratings],
                         [("ECONOMY", "0"), ("EFFIC", "+2"), ("SUPPORT", "0"), ("MORALE", "-1"), ("POLICE", "-1"),
                          ("GROWTH", "0"), ("PLANET", "+1"), ("PROBE", "0"), ("INDUSTRY", "0"), ("RESEARCH", "0")])
        self.assertTrue(all(row["icon"] for row in ratings))
        self.assertEqual(self.opening["faction_effects"]["label"]["label"], "GAIANS")
        self.assertEqual(len(self.opening["faction_effects"]["icons"]), 5)
        self.assertEqual(len(self.opening["lower_panel"]["effect_lines"]), 12)
        self.assertEqual([(item["label"], item["plate_bounds"]) for item in self.opening["footer"]],
                         [("OK", [265, 515, 427, 535]), ("RESET", [430, 515, 592, 535]),
                          ("CANCEL", [595, 515, 757, 535])])

    def test_allocation_geometry_and_changes_through_reset_cancel_and_ok(self):
        controls = self.allocation("opening")
        for name in ("economy", "psych", "labs"):
            self.assertTrue(all(controls[name][key] for key in ("decrease", "increase", "lock", "bar_track")))
        self.assertIsNone(controls["psych"]["bar_fill"])
        self.assert_click_in("lock-labs", controls["labs"]["lock"])
        self.assert_click_in("raise-psych", self.allocation("lock-labs")["psych"]["increase"])
        self.assert_click_in("reset", self.opening["footer"][1]["plate_bounds"])
        self.assert_click_in("cancel", self.opening["footer"][2]["plate_bounds"])
        self.assert_click_in("ok", self.opening["footer"][0]["plate_bounds"])
        self.assert_click_in("lower-labs", self.allocation("unlock-labs")["labs"]["decrease"])
        self.assertEqual([self.rates(name) for name in (
            "opening", "raise-psych", "reset", "raise-after-reset", "reopen-after-cancel", "reopen-after-ok", "lower-labs",
        )], [[50, 0, 50], [40, 10, 50], [50, 0, 50], [30, 20, 50], [50, 0, 50], [40, 10, 50], [50, 10, 40]])
        self.assertTrue(all(self.allocation(identity)["labs"]["locked"] for identity in (
            "lock-labs", "reset", "raise-after-reset", "reopen-after-cancel", "reopen-after-ok",
        )))
        self.assertFalse(self.allocation("unlock-labs")["labs"]["locked"])
        self.assertGreater(self.allocation("raise-after-reset")["psych"]["bar_fill"][2],
                           self.allocation("raise-psych")["psych"]["bar_fill"][2])
        penalty = self.points["raise-after-reset"]["locations"]["lower_panel"]["penalty"]
        self.assertEqual(penalty, {"label": "-4% LABS, -8% ECON", "bounds": [513, 628, 623, 639]})

    def test_actual_save_restores_a_prior_committed_allocation(self):
        for identity, values in (("preview-saved-rates", [50, 10, 40]), ("reopen-changed", [50, 0, 50]),
                                 ("allocation-restored", [50, 10, 40])):
            self.assertEqual(self.rates(identity), values)
        for identity, element in (("save-name", "filename-ink"), ("load-open", "entry-file-label")):
            row = next(row for row in self.points[identity]["locations"]["elements"] if row["id"] == element)
            self.assertEqual(row["label"], "TRACE.SAV")
        summary = self.points["load-summary"]["locations"]
        self.assertEqual(summary["leader"]["label"], "LADY DEIRDRE OF THE GAIANS")
        self.assertEqual(summary["year"]["label"], "MISSION YEAR 2101")
        self.assert_click_in("loaded", summary["controls"][0]["bounds"])
        first = next(index for index, point in enumerate(self.trace) if point["save_present"])
        self.assertEqual(self.trace[first]["id"], "saved")
        self.assertTrue(all(point["save_present"] for point in self.trace[first:]))
        self.assertEqual(self.points["loaded"]["locations"]["labels"][0]["label"], "MISSION YEAR 2101")
