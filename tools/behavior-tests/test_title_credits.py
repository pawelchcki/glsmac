"""Check the original title credits motion, menu locations, and return focus."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/title-credits.json"
RECORD = UI / "observations/smacx-gog-2.0-title-credits.json"


class TitleCreditsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_two_exit_inputs_preserve_the_repeat_verified_original_route(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.title_credits.v1")
        self.assertEqual({case["input"]["dismiss"] for case in self.suite["cases"]}, {"escape", "mouse"})
        escape, mouse = self.outputs.values()
        self.assertEqual(escape, mouse)
        for case in self.suite["cases"]:
            output = self.outputs[case["id"]]
            self.assertEqual([point["id"] for point in output["trace"]], case["input"]["checkpoints"])

    def test_both_dismissals_return_to_the_same_selected_option(self):
        for output in self.outputs.values():
            opening, _, returned = output["trace"]
            self.assertEqual(opening["surface"]["entries"], returned["surface"]["entries"])
            self.assertEqual(len(opening["surface"]["entries"]), 7)
            self.assertEqual(opening["surface"]["selected"], ["START GAME"])
            self.assertEqual(returned["surface"]["selected"], ["VIEW CREDITS"])
            for point in (opening, returned):
                elements = point["locations"]["elements"]
                self.assertEqual([item["label"] for item in elements], point["surface"]["entries"])
                self.assertEqual([item["label"] for item in elements if item["selected"]], point["surface"]["selected"])

    def test_original_credits_move_up_and_locations_are_indexed(self):
        output = next(iter(self.outputs.values()))
        motion = output["trace"][1]["paint"]
        lower, upper = motion["heading_band_bounds"]
        self.assertEqual((motion["direction"], motion["heading_ink_span"]), ("up", [75, 381]))
        self.assertLess(upper[-1], lower[1])
        viewport = list(walk_geometry(output, ("rectangle",)))
        self.assertTrue(all(space == VIEWPORT_SPACE for _, _, _, _, space, _ in viewport))
        self.assertEqual(len(viewport), 16)
        selected = next(bounds for _, _, label, checkpoint, _, bounds in viewport
                        if label == "VIEW CREDITS" and checkpoint == "return-to-title")
        self.assertTrue(685 <= selected[0] < selected[2] < 985)
