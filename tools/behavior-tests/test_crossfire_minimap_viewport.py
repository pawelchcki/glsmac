"""Verify the original compact lower map paint, camera and unchanged native actors."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import NATIVE, VIEWPORT_SPACE, walk_geometry


ROOT = Path(__file__).parent
UI = ROOT / "ui"
OBSERVATIONS = UI / "observations"
CASES = UI / "cases/crossfire-minimap-viewport.json"
LARGE = ROOT / "state_trace/observations/smacx-gog-2.0-minimap-pick-locations.json"
SURFACE = [556, 432, 795, 551]
WORLD_CONTROL = [680, 558, 734, 590]
DETAIL_CONTROL = [736, 558, 790, 590]
HOME = [19, 67]


class CrossfireMinimapViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-minimap-viewport.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {point["id"]: point for point in cls.output["trace"]}

    def test_two_real_compact_runs_keep_the_same_original_world_and_scout(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["contract"], "ui.crossfire_minimap_viewport.v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.output["native_selection"], {"mode": 1, "unit_runtime_id": 0})
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])
        self.assertEqual(len(self.trace), 11)
        compact, = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-city-viewport.json")["observations"]
        larger, = read_json(LARGE)["observations"]
        world = self.output["world"]
        self.assertEqual(world, compact["output"]["world"])
        self.assertEqual(world, larger["output"]["world"])
        self.assertEqual([faction["id"] for faction in world["players"]], list(range(1, 8)))
        for kind in ("bases", "units"):
            self.assertEqual(sorted(actor["owner"] for actor in world[kind]), list(range(1, 8)))
        self.assertEqual(self.output["energy_reserves"], dict(zip("1234567", (11, 10, 10, 110, 10, 10, 10))))

    def test_actual_switches_and_tooltips_report_native_and_painted_locations(self):
        for step in self.case["input"]["steps"]:
            phase = step["id"]
            with self.subTest(phase=phase):
                point = self.trace[phase]
                logical = point["widgets"]
                showing = [name for name in ("world-map", "detail-map") if logical[name]["visible"]]
                self.assertEqual(showing, [step["surface"]])
                self.assertEqual(point["surface"]["native_bounds"], SURFACE)
                world, detail = point["controls"]["world-map-control"], point["controls"]["detail-map-control"]
                self.assertEqual((world["bounds"], world["native_bounds"]), (WORLD_CONTROL, WORLD_CONTROL))
                self.assertEqual((detail["bounds"], detail["native_bounds"]), (DETAIL_CONTROL, DETAIL_CONTROL))
                self.assertEqual((world["selected"], detail["selected"]),
                                 (step["surface"] == "world-map", step["surface"] == "detail-map"))
                self.assertEqual(point["hud"]["mission_year"]["label"], "MISSION YEAR 2101")
                self.assertEqual(point["hud"]["turn_complete_button"]["bounds"], [559, 405, 792, 428])
        self.assertEqual(self.trace["world-tooltip"]["tooltip"], {
            "label": "WORLD MAP", "bounds": [674, 544, 739, 558], "control": "world-map-control",
        })
        self.assertEqual(self.trace["detail-tooltip"]["tooltip"], {
            "label": "DETAIL MAP", "bounds": [730, 544, 795, 558], "control": "detail-map-control",
        })
        self.assertEqual(self.trace["world-tooltip-cleared"]["action"], {"pointer": [400, 30]})
        self.assertEqual(self.trace["detail-map"]["action"], {"click": [763, 574], "target": "detail-map-control"})
        self.assertEqual(self.trace["world-restored"]["action"], {"click": [707, 574], "target": "world-map-control"})
        for phase, point in self.trace.items():
            self.assertEqual(point["tooltip"] is not None, phase in ("detail-tooltip", "world-tooltip"))
            self.assertEqual(point["tooltip_sampled"], phase not in ("detail-map", "detail-north", "world-restored"))

    def test_world_click_retargets_camera_and_detail_click_at_same_point_does_not(self):
        home = self.trace["map"]["camera"]
        self.assertEqual(home["target_tile_xy"], HOME)
        self.assertEqual(home["top_left_tile_xy"], [10, 58])
        clicked = {"world-north": ([19, 33], [10, 24]), "world-east": ([25, 65], [16, 56])}
        for phase, point in self.trace.items():
            camera = point["camera"]
            if phase in clicked:
                self.assertEqual((camera["target_tile_xy"], camera["top_left_tile_xy"]), clicked[phase])
            else:
                self.assertEqual(camera, home)
            self.assertEqual(camera["pixels_per_tile_xy"], [96, 48])
            self.assertEqual(camera["pixels_per_half_tile_xy"], [48, 24])
            self.assertEqual((camera["zoom_factor"], camera["pixel_origin_xy"]), (0, [0, 0]))
        self.assertEqual(self.trace["world-north"]["action"], {"click": [671, 482], "target": "WORLD MAP"})
        self.assertEqual(self.trace["detail-north"]["action"], {"click": [671, 482], "target": "DETAIL MAP"})
        self.assertEqual(self.trace["world-east"]["action"], {"click": [711, 528], "target": "WORLD MAP"})
        for phase in ("north-centered", "east-centered"):
            self.assertEqual(self.trace[phase]["action"], {"key": "c"})
        larger, = read_json(LARGE)["observations"]
        self.assertEqual(larger["output"]["trace"][1]["camera"]["target_tile_xy"], [19, 35])
        self.assertEqual([671 - SURFACE[0], 482 - SURFACE[1]], [895 - 780, 650 - 599 - 1])
        self.assertEqual([711 - SURFACE[0], 528 - SURFACE[1]], [935 - 780, 696 - 599 - 1])

    def test_main_actor_pixels_follow_camera_and_world_map_terrain_stays_put(self):
        expected_hud_tile = {"label": "(19, 67)", "bounds": [194, 516, 232, 525]}
        for phase, point in self.trace.items():
            with self.subTest(phase=phase):
                for name in ("base_label", "scout_highlight"):
                    self.assertEqual(point[name]["tile_xy"], HOME)
                    self.assertEqual(point[name]["tile_offset_bytes"], 59356)
                self.assertEqual(point["hud"]["hud_anchor"], expected_hud_tile)
                if point["surface"]["label"] == "DETAIL MAP":
                    self.assertEqual(point["surface"]["painted_bounds"], SURFACE)
                    self.assertIsNone(point["surface"]["terrain_bounds"])
                else:
                    self.assertEqual(point["surface"]["terrain_bounds"], [640, 530, 687, 541])
        for phase, frame, base, unit in (
            ("map", None, [392, 235, 473, 246], [423, 177, 436, 204]),
            ("north-centered", [615, 518, 723, 545], [392, 235, 473, 246], [423, 177, 436, 204]),
            ("world-north", [615, 467, 723, 494], None, None),
            ("world-east", [651, 515, 759, 542], [104, 283, 185, 294], [135, 225, 148, 252]),
        ):
            point = self.trace[phase]
            self.assertEqual(point["surface"]["painted_bounds"], frame)
            self.assertEqual(point["base_label"]["bounds"], base)
            self.assertEqual(point["scout_highlight"]["bounds"], unit)
        self.assertIsNone(self.trace["world-north"]["production_label"])
        self.assertEqual(self.trace["world-east"]["production_label"]["bounds"], [105, 297, 185, 308])
        self.assertFalse(self.trace["map"]["surface"]["marked"])
        self.assertEqual(self.trace["world-tooltip-cleared"]["surface"], self.trace["map"]["surface"])
        for phase in ("north-centered", "east-centered", "world-restored"):
            self.assertEqual(self.trace[phase]["surface"], self.trace["north-centered"]["surface"])
            self.assertTrue(self.trace[phase]["surface"]["marked"])
            for key in ("base_label", "scout_highlight", "production_label"):
                self.assertEqual(self.trace[phase][key], self.trace["map"][key])
        for phase in ("world-tooltip", "detail-tooltip"):
            self.assertFalse(self.trace[phase]["scout_highlight"]["sampled"])
            self.assertIsNone(self.trace[phase]["scout_highlight"]["visible"])

    def test_native_rectangles_remain_distinct_from_physical_viewport_rectangles(self):
        rectangles = list(walk_geometry(self.output, ("rectangle",)))
        native = [row for row in rectangles if row[4] == NATIVE]
        viewport = [row for row in rectangles if row[4] == VIEWPORT_SPACE]
        self.assertEqual((len(viewport), len(native), len(rectangles)), (140, 77, 217))
        for _, _, _, phase, _, (x1, y1, x2, y2) in viewport:
            self.assertIn(phase, self.trace)
            self.assertTrue(0 <= x1 < x2 <= 800 and 0 <= y1 < y2 <= 600)
