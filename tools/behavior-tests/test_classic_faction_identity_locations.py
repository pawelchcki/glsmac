"""Check repeat-backed locations in the original classic faction and name screens."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from ui.classic_menu_locations_original import CLASSIC_SHA256


UI = Path(__file__).with_name("ui")


def evidence(name):
    inputs = read_json(UI / "cases" / f"{name}.json")
    record = read_json(UI / "observations" / f"smac-gog-{name}.json")
    output, = validate_observations(record, inputs).values()
    return record, output


class ClassicFactionIdentityLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.output = evidence("classic-faction-identity-locations")
        cls.points = {point["id"]: point["locations"] for point in cls.output["trace"]}

    def test_two_original_runs_match_the_independent_standard_setup_route(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_faction_identity_locations.v1")
        _, prior = evidence("classic-custom-rules-locations")
        self.assertEqual(self.output["route"][:4], prior["route"])
        self.assertEqual(self.output["route"][-1]["locations"], prior["trace"][0]["locations"])
        self.assertEqual(tuple(self.points), (
            "faction-gaian", "faction-hive", "faction-gaian-restored", "identity-name-open", "identity-canceled",
        ))

    def test_all_faction_rows_keep_bounds_when_selection_moves(self):
        gaian = self.points["faction-gaian"]
        hive = self.points["faction-hive"]
        self.assertEqual(gaian["faction_frame"], [472, 545, 1019, 763])
        self.assertEqual(hive["faction_frame"], gaian["faction_frame"])
        self.assertEqual([row["label"] for row in gaian["rows"]], [
            "GAIA'S STEPDAUGHTERS", "HUMAN HIVE", "UNIVERSITY OF PLANET", "MORGAN INDUSTRIES",
            "SPARTAN FEDERATION", "THE LORD'S BELIEVERS", "PEACEKEEPING FORCES",
        ])
        self.assertEqual([row["row_bounds"] for row in gaian["rows"]],
                         [[482, y, 1007, y + 16] for y in range(583, 698, 19)])
        for before, after in zip(gaian["rows"], hive["rows"], strict=True):
            self.assertEqual(after, {**before, "selected": after["selected"]})
            self.assertTrue(482 <= after["label_glyph_bounds"][0] < after["epithet_glyph_bounds"][0] < 1007)
        self.assertEqual([row["label"] for row in gaian["rows"] if row["selected"]], ["GAIA'S STEPDAUGHTERS"])
        self.assertEqual([row["label"] for row in hive["rows"] if row["selected"]], ["HUMAN HIVE"])
        self.assertEqual([(b["label"], b["plate_bounds"]) for b in gaian["buttons"]], [
            ("OTHER", [482, 728, 653, 748]), ("OK", [659, 728, 830, 748]), ("CANCEL", [836, 728, 1007, 748]),
        ])

    def test_profile_frame_changes_and_gaian_roster_is_restored(self):
        gaian = self.points["faction-gaian"]
        hive = self.points["faction-hive"]
        self.assertEqual(gaian["profile"]["frame"], [50, 50, 703, 243])
        self.assertEqual(hive["profile"]["frame"], [50, 50, 703, 246])
        self.assertEqual(gaian["profile"]["portrait_frame"], [55, 62, 186, 219])
        self.assertEqual(hive["profile"]["portrait_frame"], gaian["profile"]["portrait_frame"])
        self.assertNotEqual(gaian["profile"]["text_glyph_bounds"], hive["profile"]["text_glyph_bounds"])
        self.assertEqual(gaian, self.points["faction-gaian-restored"])
        self.assertEqual(gaian, self.points["identity-canceled"])

    def test_identity_contains_selected_name_and_all_three_buttons(self):
        identity = self.points["identity-name-open"]
        self.assertEqual((identity["size"], identity["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(identity["identity_frame"], [337, 649, 1019, 763])
        self.assertEqual(identity["field_outline"], [344, 684, 1010, 716])
        self.assertEqual(identity["prompt_glyph_bounds"], [351, 692, 458, 703])
        self.assertEqual(identity["selected_name"], "DEIRDRE")
        self.assertEqual(identity["name_selection_bounds"], [463, 688, 511, 708])
        self.assertEqual(identity["name_glyph_bounds"], [465, 692, 509, 704])
        self.assertEqual(identity["profile"], self.points["faction-gaian"]["profile"])
        self.assertEqual([(b["label"], b["plate_bounds"]) for b in identity["buttons"]], [
            ("CHANGE GENDER", [347, 728, 563, 748]), ("OK", [569, 728, 785, 748]), ("CANCEL", [791, 728, 1007, 748]),
        ])
