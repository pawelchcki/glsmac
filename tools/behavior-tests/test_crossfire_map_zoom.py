"""Check original compact Map commands, zoom geometry and viewport picking."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


ROOT = Path(__file__).parent
UI = ROOT / "ui"
CASES = UI / "cases/crossfire-map-zoom.json"
OBSERVATIONS = UI / "observations"
LARGE = ROOT / "state_trace/observations"


class CrossfireMapZoomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-map-zoom.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {point["id"]: point for point in cls.output["trace"]}

    def test_two_real_small_displays_keep_the_seeded_original_world(self):
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], "ui.crossfire_map_zoom.v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        self.assertEqual(len(self.trace), 12)
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])
        minimap, = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-minimap-viewport.json")["observations"]
        world = self.output["world"]
        self.assertEqual(world, minimap["output"]["world"])
        self.assertEqual(self.output["energy_reserves"], minimap["output"]["energy_reserves"])
        self.assertEqual([faction["id"] for faction in world["players"]], list(range(1, 8)))
        for kind in ("bases", "units"):
            self.assertEqual(sorted(actor["owner"] for actor in world[kind]), list(range(1, 8)))

    def test_map_cascade_measures_every_zoom_row_and_leaves_parent_open(self):
        data = self.trace["map-menu"]["menu"]
        self.assertEqual(data, self.trace["map-menu-at-zoom"]["menu"])
        self.assertEqual(data["bounds"], [0, 181, 137, 351])
        self.assertEqual(data["cascade"]["bounds"], [139, 247, 390, 587])
        self.assertEqual([header["id"] for header in data["headers"] if header["selected"]], ["map"])
        rows = data["cascade"]["rows"]
        self.assertEqual([row["index"] for row in rows], list(range(24)))
        self.assertEqual([row["index"] for row in rows if row.get("separator")], [1, 8, 14, 20])
        self.assertEqual([row["shortcut"] for row in rows[2:8]], [
            "Z", "X", "SHIFT+Z", "SHIFT+X", "CTRL+Z", "CTRL+X",
        ])
        self.assertEqual([row["bounds"] for row in rows[2:8]], [
            [139, top, 390, top + 14] for top in range(275, 359, 14)
        ])
        self.assertEqual((rows[21]["shortcut"], rows[23]["shortcut"]), ("BACKSPACE", "C"))
        for phase, index, action in (("zoom-in", 2, [172, 283]), ("zoom-zero", 3, [176, 297])):
            point = self.trace[phase]
            self.assertEqual(point["action"], {"input_viewport_point": action, "target": rows[index]["id"]})
            left, top, right, bottom = rows[index]["glyph_bounds"]
            self.assertTrue(left <= action[0] < right and top <= action[1] < bottom)
            self.assertIsNone(point["menu"]["cascade"])
            self.assertEqual(len(point["menu"]["headers"]), 9)
            self.assertFalse(any(row["selected"] for row in point["menu"]["headers"]))
        self.assertEqual(self.trace["menu-closed"]["action"], {"input_viewport_point": [63, 370], "target": "menu"})
        self.assertIsNone(self.trace["menu-closed"]["menu"])

    def test_zoom_changes_native_pitch_and_painted_anchors_and_restores_them(self):
        larger, = read_json(LARGE / "smacx-gog-2.0-map-zoom-locations.json")["observations"]
        levels = {}
        for point in larger["output"]["checkpoints"]:
            observed = point["state"]["rendered_map"]["native_camera"]
            levels[observed["zoom_factor"]] = observed["pixels_per_tile_xy"]
        base_scene = self.trace["map"]["scene"]
        for phase, zoom, upper_left, city, unit in (
            ("map", 0, [10, 58], [392, 235, 473, 246], [423, 177, 436, 204]),
            ("zoom-in", 2, [11, 59], [408, 246, 489, 257], [435, 178, 450, 209]),
            ("zoom-zero", 0, [10, 58], [392, 235, 473, 246], [423, 177, 436, 204]),
            ("zoom-out", -2, [9, 57], [400, 237, 481, 248], [429, 183, 442, 207]),
            ("zoom-restored", 0, [10, 58], [392, 235, 473, 246], [423, 177, 436, 204]),
        ):
            point = self.trace[phase]
            with self.subTest(phase=phase):
                camera = point["camera"]
                self.assertEqual(camera["zoom_factor"], zoom)
                self.assertEqual(camera["pixels_per_tile_xy"], levels[zoom])
                self.assertEqual(camera["target_tile_xy"], [19, 67])
                self.assertEqual(camera["top_left_tile_xy"], upper_left)
                self.assertEqual(camera["pixel_origin_xy"], [0, 0])
                scene = point["scene"]
                self.assertEqual(scene["base_label"]["bounds"], city)
                self.assertEqual(scene["scout_highlight"]["bounds"], unit)
                for entity in ("base_label", "scout_highlight"):
                    self.assertEqual(scene[entity]["id"], base_scene[entity]["id"])
                    self.assertEqual(scene[entity]["tile_xy"], [19, 67])
                    self.assertEqual(scene[entity]["tile_offset_bytes"], 59356)
        self.assertEqual(self.trace["zoom-out"]["action"], {"key": "x"})
        self.assertEqual(self.trace["zoom-restored"]["action"], {"key": "z"})

    def test_empty_east_pick_backspace_and_center_leave_actors_in_place(self):
        larger, = read_json(LARGE / "smacx-gog-2.0-map-pick-locations.json")["observations"]
        pick = self.trace["east-picked"]
        self.assertEqual(pick["action"], {"input_viewport_point": [528, 216], "target": "main-map"})
        self.assertEqual(pick["camera"]["target_tile_xy"],
                         larger["output"]["trace"][1]["map"]["native_camera"]["target_tile_xy"])
        self.assertEqual(pick["camera"]["target_tile_xy"], [21, 67])
        self.assertEqual(pick["camera"]["top_left_tile_xy"], [12, 58])
        self.assertFalse(any(
            (actor["x"], actor["y"]) == (21, 67)
            for key in ("units", "bases") for actor in self.output["world"][key]
        ))
        self.assertEqual(pick["scene"]["base_label"]["bounds"], [296, 235, 377, 246])
        self.assertEqual(pick["scene"]["scout_highlight"]["bounds"], [327, 177, 340, 204])
        self.assertEqual(pick["native_selection"], {"mode": 1, "unit_runtime_id": 0, "modal_state": 0})
        previous, centered = self.trace["previous-cursor"], self.trace["centered"]
        self.assertEqual(previous["action"], {"key": "BackSpace"})
        self.assertEqual(previous["camera"], pick["camera"])
        self.assertEqual(centered["action"], {"key": "c"})
        self.assertEqual(centered["camera"], self.trace["map"]["camera"])
        for point, box in ((previous, [292, 194, 383, 239]), (centered, [388, 194, 479, 239])):
            self.assertEqual(point["native_selection"], {"mode": 0, "unit_runtime_id": 0, "modal_state": 0})
            self.assertEqual(point["scene"]["view_cursor"]["bounds"], box)
            self.assertFalse(point["scene"]["scout_highlight"]["visible"])
            self.assertEqual(point["scene"]["hud"]["hud_anchor"]["label"], "(19, 67)")

    def test_measured_viewport_rectangles_and_actual_pointer_targets_fit(self):
        geometry = list(walk_geometry(self.output, ("rectangle", "point")))
        viewport = [item for item in geometry if item[4] == VIEWPORT_SPACE]
        rectangles = [item for item in viewport if item[0] == "rectangle"]
        pointers = [point["action"]["input_viewport_point"] for point in self.trace.values()
                    if point["action"] and "input_viewport_point" in point["action"]]
        self.assertEqual((len(rectangles), len(pointers)), (325, 7))
        for _, _, _, phase, _, (left, top, right, bottom) in rectangles:
            self.assertIn(phase, self.trace)
            self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600)
        for x, y in pointers:
            self.assertTrue(0 <= x < 800 and 0 <= y < 600)
