"""Check the repeat-backed classic landing and first-city interface locations."""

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


class ClassicLandingLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.output = evidence("classic-landing-locations")
        cls.events = {event["id"]: event for event in cls.output["trace"]}

    def test_original_executable_and_independently_matching_setup_prefix(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_landing_locations.v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC_SHA256)
        _, prior = evidence("classic-faction-identity-locations")
        self.assertEqual(self.output["route"], [*prior["route"], prior["trace"][0], prior["trace"][3]])
        self.assertEqual(list(self.events), ["planetfall", "first-base-name", "guided-tour-offer", "map-after-close"])
        self.assertEqual([event["action"] for event in self.events.values()], ["Enter", "Enter", "Enter", [365, 735]])

    def test_planetfall_and_first_base_controls_have_measured_bounds(self):
        planetfall = self.events["planetfall"]["locations"]
        self.assertEqual(planetfall["frame"], [397, 561, 1019, 763])
        self.assertEqual(planetfall["heading"], {"label": "PLANETFALL!", "bounds": [660, 572, 749, 582]})
        self.assertEqual(planetfall["message_glyph_bounds"], [408, 599, 1007, 711])
        self.assertEqual(planetfall["buttons"], [
            {"label": "OK", "glyph_bounds": [697, 732, 716, 744], "plate_bounds": [407, 728, 1007, 748]},
        ])
        base = self.events["first-base-name"]["locations"]
        self.assertEqual(base["frame"], [261, 255, 763, 546])
        self.assertEqual(base["heading"]["label"], "ENTER A NAME FOR YOUR FIRST BASE.")
        self.assertEqual(base["prompt"], {"label": "NAME:", "bounds": [275, 298, 316, 310]})
        self.assertEqual(base["initial_name"], {"label": "GAIA'S LANDING", "bounds": [324, 298, 423, 313]})
        self.assertEqual(base["name_selection_bounds"], [323, 294, 423, 314])
        self.assertEqual(base["buttons"][0]["plate_bounds"], [271, 334, 751, 354])

    def test_guided_tour_controls_and_pointer_target(self):
        tour = self.events["guided-tour-offer"]["locations"]
        self.assertEqual(tour["message_glyph_bounds"], [24, 576, 478, 710])
        self.assertEqual(tour["buttons"], [
            {"label": "TOUR", "plate_bounds": [24, 725, 246, 745], "glyph_bounds": [118, 732, 154, 741]},
            {"label": "CLOSE", "plate_bounds": [252, 725, 474, 745], "glyph_bounds": [345, 732, 383, 741]},
        ])
        left, top, right, bottom = tour["buttons"][1]["plate_bounds"]
        x, y = self.events["map-after-close"]["action"]
        self.assertTrue(left <= x < right and top <= y < bottom)

    def test_map_after_close_has_fixed_scout_and_campaign_hud(self):
        current = self.events["map-after-close"]["locations"]
        self.assertEqual((current["space"], current["size"]), ("viewport-pixels-top-left", [1024, 768]))
        self.assertEqual(current["panes"], {
            "unit": [8, 571, 136, 759], "tile": [140, 571, 241, 700], "occupants": [139, 703, 764, 759],
            "central": [266, 581, 759, 679], "left-info": [269, 584, 495, 676],
            "right-info": [498, 584, 724, 676], "campaign": [785, 725, 901, 757],
        })
        self.assertEqual({name: body["plate_bounds"] for name, body in current["buttons"].items()}, {
            "MENU": [11, 531, 117, 545], "COMMLINK": [908, 533, 1014, 547], "TURN COMPLETE": [783, 572, 1016, 595],
        })
        self.assertEqual([label["label"] for label in current["labels"]], [
            "MISSION YEAR 2101", "SCOUT PATROL", "(1-1-1)", "VERY GREEN (+)", "INDEPENDENT", "MOVES:1", "NO ORDERS",
        ])
        self.assertEqual(current["labels"][0]["bounds"], [789, 729, 889, 738])
        self.assertEqual(current["labels"][1]["bounds"], [37, 642, 106, 651])
