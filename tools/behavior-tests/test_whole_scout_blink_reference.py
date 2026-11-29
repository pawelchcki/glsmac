"""Check original selected Scout animation and Preferences placement."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/whole-scout-blink.json"
RECORD = UI / "observations/smacx-gog-2.0-whole-scout-blink.json"


class WholeScoutBlinkReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, cls.suite).values()
        cls.points = {point["id"]: point for point in cls.output["trace"]}

    def test_exact_original_repeats_keep_the_same_scout_and_camera(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], "ui.whole_scout_blink.v1")
        self.assertEqual(list(self.points), self.suite["cases"][0]["input"]["checkpoints"])
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [1024, 768]))
        world = self.output["world"]
        self.assertEqual((len(world["players"]), len(world["bases"]), len(world["units"])), (7, 7, 7))
        self.assertEqual((world["units"][0]["x"], world["units"][0]["y"], world["units"][0]["prototype_name"]),
                         (19, 67, "Scout Patrol"))
        expected = self.points["stock-map"]["camera"]
        self.assertEqual(expected["target_tile_xy"], [19, 67])
        for name in ("enabled-map", "restored-map"):
            self.assertEqual(self.points[name]["camera"], expected)

    def test_painted_checkbox_state_and_ok_follow_the_original_applied_route(self):
        settings = {"open-preferences": False, "enable-whole-unit": True,
                    "reopen-enabled": True, "disable-whole-unit": False}
        for name, checked in settings.items():
            with self.subTest(phase=name):
                panel = self.points[name]["panel"]
                row, = [item for item in panel["checkbox_list"]["rows"] if item["label"] == "WHOLE UNIT BLINKS."]
                self.assertIs(row["checked"], checked)
                self.assertEqual(panel["buttons"]["OK"]["native_bounds"], [195, 487, 409, 507])
        for name in ("apply-on", "apply-off"):
            self.assertIsNone(self.points[name]["panel"])

    def test_enabled_alternate_frame_changes_the_whole_region_and_hides_highlight(self):
        stock, active, restored = (self.points[name] for name in ("stock-map", "enabled-map", "restored-map"))
        self.assertFalse(stock["whole_unit_blinks"])
        self.assertTrue(active["whole_unit_blinks"])
        self.assertEqual(restored, {**stock, "id": "restored-map"})
        self.assertEqual(stock["common_frame"], active["common_frame"])
        common = stock["common_frame"]
        self.assertEqual((common["highlight_pixels"], common["highlight_bounds"]), (46, [519, 273, 532, 300]))
        ordinary, whole = stock["alternate_frame"], active["alternate_frame"]
        self.assertEqual((ordinary["highlight_pixels"], ordinary["highlight_bounds"]), (46, [519, 273, 532, 300]))
        self.assertEqual((whole["highlight_pixels"], whole["highlight_bounds"]), (0, None))
        self.assertEqual(stock["changed_pixels"], {"bounds": [497, 268, 516, 294], "pixel_count": 379})
        self.assertEqual(active["changed_pixels"], {"bounds": [487, 268, 538, 314], "pixel_count": 950})

    def test_animation_bounds_keep_their_original_checkpoint_and_space(self):
        rows = [item for item in walk_geometry(self.output, ("rectangle",))
                if item[1][-2:] == ("changed_pixels", "bounds")]
        self.assertEqual([(item[3], item[4], item[5]) for item in rows], [
            ("stock-map", VIEWPORT_SPACE, [497, 268, 516, 294]),
            ("enabled-map", VIEWPORT_SPACE, [487, 268, 538, 314]),
            ("restored-map", VIEWPORT_SPACE, [497, 268, 516, 294]),
        ])
