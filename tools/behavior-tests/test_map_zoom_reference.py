from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}


class MapZoomReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/map-zoom-locations.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-map-zoom-locations.json")
        outputs = validate_observations(self.record, suite)
        case, = suite["cases"]
        points = validate_reference_output(outputs[case["id"]], case["input"])
        self.worlds = []
        self.rendered = []
        for point in points:
            state = dict(point["state"])
            self.rendered.append(state.pop("rendered_map"))
            self.worlds.append(state)

    def test_camera_pitch_changes_around_the_same_target_tile(self):
        self.assertEqual(self.record["reference"]["contract"], "rendered-map-zoom-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        cameras = [frame["native_camera"] for frame in self.rendered]
        self.assertEqual([camera["zoom_factor"] for camera in cameras], [0, 2, 0, -2])
        self.assertEqual([camera["top_left_tile_xy"] for camera in cameras],
                         [[8, 54], [8, 56], [8, 54], [7, 53]])
        self.assertEqual([camera["pixels_per_tile_xy"] for camera in cameras],
                         [[96, 48], [112, 56], [96, 48], [88, 44]])
        for camera in cameras:
            self.assertEqual(camera["target_tile_xy"], [19, 67])
            self.assertEqual(camera["pixel_origin_xy"], [0, 0])
            self.assertEqual(camera["pixels_per_tile_xy"],
                             [2 * value for value in camera["pixels_per_half_tile_xy"]])

    def test_painted_geometry_returns_at_the_initial_zoom(self):
        self.assertEqual(self.rendered[0], self.rendered[2])
        bounds = [[marker["bounds"] for marker in frame["elements"]] for frame in self.rendered]
        self.assertEqual(bounds, [
            [[488, 331, 569, 342], [519, 273, 532, 300]],
            [[576, 330, 657, 341], [603, 262, 618, 293]],
            [[488, 331, 569, 342], [519, 273, 532, 300]],
            [[488, 325, 569, 336], [517, 271, 530, 295]],
        ])
        prior = read_json(DIRECTORY / "observations/smacx-gog-2.0-rendered-world-anchors.json")
        first = prior["observations"][0]["output"]["checkpoints"][0]["state"]
        self.assertEqual(first["rendered_map"], self.rendered[0])

    def test_observed_all_player_world_state_stays_fixed_during_zoom(self):
        first = self.worlds[0]
        self.assertEqual(first["map"], {"width": 40, "height": 80})
        self.assertEqual(first["turn"], 1)
        self.assertEqual({player["id"] for player in first["players"]}, OWNERS)
        for world, frame in zip(self.worlds, self.rendered, strict=True):
            self.assertEqual(first, world)
            self.assertEqual(frame["pixel_space"], "viewport-pixels-top-left")
            self.assertEqual(frame["viewport_size"], [1024, 768])
            self.assertEqual([marker["kind"] for marker in frame["elements"]],
                             ["base-name-glyphs", "scout-highlight-pixels"])
            for kind, marker in zip(("bases", "units"), frame["elements"], strict=True):
                self.assertEqual({entity["owner"] for entity in world[kind]}, OWNERS)
                self.assertEqual(len(world[kind]), 7)
                entity, = [entry for entry in world[kind] if entry["owner"] == "player:1"]
                self.assertEqual(marker["entity_id"], entity["id"])
                self.assertEqual(marker["tile_xy"], [entity["x"], entity["y"]])
                self.assertEqual(marker["tile_offset_bytes"], entity["tile_offset_bytes"])
                self.assertEqual(marker["tile_offset_bytes"], 59356)
