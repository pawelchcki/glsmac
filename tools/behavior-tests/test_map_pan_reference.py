from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}


class MapPanReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/map-pan-locations.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-map-pan-locations.json")
        outputs = validate_observations(self.record, suite)
        case, = suite["cases"]
        points = validate_reference_output(outputs[case["id"]], case["input"])
        self.worlds = []
        self.rendered = []
        for point in points:
            state = dict(point["state"])
            self.rendered.append(state.pop("rendered_map"))
            self.worlds.append(state)

    def test_fixed_zoom_camera_scrolls_east_and_recenters(self):
        self.assertEqual(self.record["reference"]["contract"], "rendered-map-pan-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        before, panned, restored = [frame["native_camera"] for frame in self.rendered]
        self.assertEqual(before, restored)
        self.assertEqual(before["target_tile_xy"], [19, 67])
        self.assertEqual(panned["target_tile_xy"], [23, 67])
        self.assertEqual(before["top_left_tile_xy"], [8, 54])
        self.assertEqual(panned["top_left_tile_xy"], [12, 54])
        for camera in (before, panned):
            self.assertEqual(camera["zoom_factor"], 0)
            self.assertEqual(camera["pixels_per_tile_xy"], [96, 48])
            self.assertEqual(camera["pixel_origin_xy"], [0, 0])

    def test_painted_anchors_translate_two_tile_pitches_then_restore(self):
        before, panned, restored = self.rendered
        self.assertEqual(before, restored)
        self.assertEqual(before["pixel_space"], "viewport-pixels-top-left")
        self.assertEqual(panned["viewport_size"], [1024, 768])
        self.assertEqual([marker["kind"] for marker in before["elements"]],
                         ["base-name-glyphs", "scout-highlight-pixels"])
        self.assertEqual([marker["bounds"] for marker in before["elements"]],
                         [[488, 331, 569, 342], [519, 273, 532, 300]])
        self.assertEqual([marker["bounds"] for marker in panned["elements"]],
                         [[296, 331, 377, 342], [327, 273, 340, 300]])
        horizontal_shift = 2 * panned["native_camera"]["pixels_per_tile_xy"][0]
        for initial, moved in zip(before["elements"], panned["elements"], strict=True):
            x0, y0, x1, y1 = initial["bounds"]
            self.assertEqual(moved, dict(initial, bounds=[x0 - horizontal_shift, y0,
                                                        x1 - horizontal_shift, y1]))
        prior = read_json(DIRECTORY / "observations/smacx-gog-2.0-rendered-world-anchors.json")
        first = prior["observations"][0]["output"]["checkpoints"][0]["state"]
        self.assertEqual(first["rendered_map"], before)

    def test_edge_pan_and_recenter_leave_all_observed_player_state_fixed(self):
        first, east, restored = self.worlds
        self.assertEqual(first, east)
        self.assertEqual(first, restored)
        self.assertEqual(first["turn"], 1)
        self.assertEqual(first["map"], {"width": 40, "height": 80})
        self.assertEqual({player["id"] for player in first["players"]}, OWNERS)
        for state, frame in zip(self.worlds, self.rendered, strict=True):
            for kind, marker in zip(("bases", "units"), frame["elements"], strict=True):
                self.assertEqual(len(state[kind]), 7)
                self.assertEqual({entity["owner"] for entity in state[kind]}, OWNERS)
                entity, = [entry for entry in state[kind] if entry["owner"] == "player:1"]
                self.assertEqual(marker["entity_id"], entity["id"])
                self.assertEqual(marker["tile_xy"], [entity["x"], entity["y"]])
                self.assertEqual(marker["tile_offset_bytes"], entity["tile_offset_bytes"])
                self.assertEqual(marker["tile_xy"], [19, 67])
                self.assertEqual(marker["tile_offset_bytes"], 59356)
