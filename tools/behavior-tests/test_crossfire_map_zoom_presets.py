"""Validate the original menu and keyboard Map zoom preset capture."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).parent / "ui"
OBSERVATIONS = UI / "observations"
CASE_FILE = UI / "cases/crossfire-map-zoom-presets.json"
RECORD_FILE = OBSERVATIONS / "smacx-gog-2.0-crossfire-map-zoom-presets.json"
COMMANDS = ("standard-in", "standard-out", "full-in", "full-out")


class CrossfireMapZoomPresetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASE_FILE)
        cls.case, = suite["cases"]
        cls.record = read_json(RECORD_FILE)
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {point["id"]: point for point in cls.output["trace"]}

    def test_pinned_original_repeat_retains_every_owner_and_actor(self):
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], self.case["algorithm"])
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])
        original, = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-map-zoom.json")["observations"]
        world = self.output["world"]
        self.assertEqual(world, original["output"]["world"])
        self.assertEqual(self.output["energy_reserves"], original["output"]["energy_reserves"])
        self.assertEqual([player["id"] for player in world["players"]], list(range(1, 8)))
        for kind in ("units", "bases"):
            self.assertEqual(sorted(actor["owner"] for actor in world[kind]), list(range(1, 8)))
        for point in self.trace.values():
            selection = point["native_selection"]
            self.assertEqual(selection["active_mode"], 1)
            self.assertEqual(selection["active_unit_runtime_id"], 0)

    def test_menu_clicks_and_shortcuts_arrive_at_the_same_view(self):
        for command, key in zip(COMMANDS, ("shift+z", "shift+x", "ctrl+z", "ctrl+x"), strict=True):
            with self.subTest(command=command):
                before = self.trace[f"map-menu-before-{command}"]
                click = self.trace[f"click-{command}"]
                shortcut_id = f"key-{command}" if command != "full-out" else "key-full-out-repeated"
                shortcut = self.trace[shortcut_id]
                direction, extent = command.split("-")
                row_id = f"{direction}-zoom-{extent}"
                row, = [item for item in before["menu"]["cascade"]["rows"] if item.get("id") == row_id]
                self.assertEqual(click["action"]["target"], row_id)
                self.assertEqual(row["shortcut"], key.upper())
                x, y = click["action"]["input_viewport_point"]
                left, top, right, bottom = row["glyph_bounds"]
                self.assertTrue(left <= x < right and top <= y < bottom)
                self.assertEqual(shortcut["action"], {"key": key})
                self.assertEqual(shortcut["camera"], click["camera"])
                for anchor in ("base_label", "production_label", "scout_highlight"):
                    self.assertEqual(shortcut["scene"][anchor], click["scene"][anchor])
                self.assertEqual(before["native_selection"]["modal_state"], 1)
                self.assertEqual(click["native_selection"]["modal_state"], 0)
                self.assertIsNone(click["menu"]["cascade"])
                self.assertIsNone(shortcut["menu"])

    def test_native_presets_change_the_pitch_and_painted_anchors(self):
        for command, factor, pitch, top_left, origin, base, scout in (
            ("standard-in", 0, [96, 48], [10, 58], [0, 0], [392, 235, 473, 246], [423, 177, 436, 204]),
            ("standard-out", -6, [64, 32], [6, 54], [0, 0], [381, 221, 451, 230], [408, 181, 417, 195]),
            ("full-in", 16, [200, 100], [14, 62], [0, 0], [460, 288, 541, 299], [478, 167, 505, 223]),
            ("full-out", -14, [8, 4], [38, 4], [320, 113], None, None),
        ):
            with self.subTest(command=command):
                point = self.trace[f"click-{command}"]
                camera = point["camera"]
                self.assertEqual(camera["zoom_factor"], factor)
                self.assertEqual(camera["pixels_per_tile_xy"], pitch)
                self.assertEqual(camera["top_left_tile_xy"], top_left)
                self.assertEqual(camera["pixel_origin_xy"], origin)
                self.assertEqual(point["scene"]["base_label"]["bounds"], base)
                self.assertEqual(point["scene"]["scout_highlight"]["bounds"], scout)
        self.assertEqual(self.trace["key-full-out"]["camera"], self.trace["click-full-out"]["camera"])

    def test_viewport_rectangles_and_camera_target_are_consistent(self):
        for point in self.trace.values():
            self.assertEqual(point["camera"]["target_tile_xy"], [19, 67])
            if scene := point["scene"]:
                for anchor in ("base_label", "scout_highlight"):
                    self.assertEqual(scene[anchor]["visible"], scene[anchor]["bounds"] is not None)
                    self.assertEqual(scene[anchor]["tile_xy"], [19, 67])
                self.assertEqual(scene["production_label"] is not None, scene["base_label"]["visible"])
        rectangles = [item for item in walk_geometry(self.output, ("rectangle",)) if item[4] == VIEWPORT_SPACE]
        self.assertEqual(len(rectangles), 536)
        for _, _, _, phase, _, (left, top, right, bottom) in rectangles:
            self.assertIn(phase, self.trace)
            self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600)
