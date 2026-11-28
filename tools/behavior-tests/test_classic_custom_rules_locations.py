"""Verify original classic rules geometry, cancellation and default restoration."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")


def load(name):
    suite = read_json(UI / "cases" / f"{name}.json")
    record = read_json(UI / "observations" / f"smac-gog-{name}.json")
    output, = validate_observations(record, suite).values()
    return record, output


class ClassicCustomRulesLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.output = load("classic-custom-rules-locations")
        _, cls.earlier = load("classic-random-map-setup-locations")
        cls.entries = {point["id"]: point["locations"] for point in cls.output["trace"]}

    def test_original_classic_record_has_full_verified_route(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_custom_rules_locations.v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual([point["locations"] for point in self.output["route"]],
                         [self.earlier["trace"][index]["locations"] for index in (0, 1, 2, 5)])
        self.assertEqual(list(self.entries), [
            "rules-standard-focused", "rules-current-focused", "rules-custom-focused", "custom-rules-open",
            "survey-unchecked", "rules-canceled", "custom-rules-reopened", "survey-unchecked-again",
            "standard-rules-restored",
        ])

    def test_rules_menu_keeps_three_measured_options_and_returns_to_custom_focus(self):
        first, second, third, returned = [self.entries[name] for name in (
            "rules-standard-focused", "rules-current-focused", "rules-custom-focused", "rules-canceled",
        )]
        self.assertEqual(returned, third)
        for frame, selected in zip((first, second, third), (0, 1, 2), strict=True):
            self.assertEqual([button["label"] for button in frame["buttons"]], [
                "PLAY WITH STANDARD RULES", "PLAY WITH CURRENT RULES", "CUSTOMIZE RULES",
            ])
            self.assertEqual([index for index, button in enumerate(frame["buttons"]) if button["selected"]],
                             [selected])
            self.assertEqual([button["plate_bounds"] for button in frame["buttons"]],
                             [[684, y, 971, y + 34] for y in (569, 644, 719)])
            self.assertEqual([button["glyph_bounds"] for button in frame["buttons"]],
                             [[701, 582, 970, 594], [707, 657, 964, 669], [750, 732, 919, 744]])

    def test_all_rows_and_footer_have_measured_viewport_geometry(self):
        panel = self.entries["custom-rules-open"]
        self.assertEqual((panel["space"], panel["size"]), ("viewport-pixels-top-left", [1024, 768]))
        self.assertEqual(panel["title"], "CUSTOMIZE GAME RULES")
        self.assertEqual(panel["title_glyph_bounds"], [590, 290, 766, 300])
        self.assertEqual(panel["list_frame"], [344, 283, 1015, 716])
        self.assertEqual(panel["survey_label"], "NO UNITY SURVEY")
        self.assertEqual([row["index"] for row in panel["rows"]], list(range(18)))
        for row in panel["rows"]:
            top = 318 + row["index"] * 22
            self.assertEqual(row["row_bounds"], [374, top, 1007, top + 19])
            self.assertEqual(row["checkbox_bounds"], [353, top, 371, top + 18])
            x0, y0, x1, y1 = row["glyph_bounds"]
            self.assertTrue(374 <= x0 < x1 <= 1007 and top <= y0 < y1 <= top + 19)
        self.assertEqual([button["label"] for button in panel["buttons"]], ["STANDARD RULES", "OK", "CANCEL"])
        self.assertEqual([button["plate_bounds"] for button in panel["buttons"]],
                         [[x, 728, x + 215, 748] for x in (350, 571, 792)])

    def test_survey_click_changes_only_its_row_and_both_restore_paths_agree(self):
        panel = self.entries["custom-rules-open"]
        unchecked = self.entries["survey-unchecked"]
        self.assertEqual([row["index"] for row in panel["rows"] if row["checked"]], [0, 1, 2, 3, 4, 9, 11])
        self.assertEqual(unchecked, self.entries["survey-unchecked-again"])
        self.assertEqual(panel, self.entries["custom-rules-reopened"])
        self.assertEqual(panel, self.entries["standard-rules-restored"])
        expected = [{**row, "checked": row["checked"] and row["index"] != 11} for row in panel["rows"]]
        self.assertEqual(unchecked, {**panel, "rows": expected})

        actions = {point["id"]: point["action"] for point in self.output["trace"]}
        for identity, bounds in (
            ("survey-unchecked", panel["rows"][11]["checkbox_bounds"]),
            ("rules-canceled", panel["buttons"][2]["plate_bounds"]),
            ("standard-rules-restored", panel["buttons"][0]["plate_bounds"]),
        ):
            x, y = actions[identity]
            left, top, right, bottom = bounds
            self.assertTrue(left <= x < right and top <= y < bottom)
