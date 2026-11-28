from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
GAIANS = "player:1"
OWNERS = {f"player:{slot}" for slot in range(1, 8)}


class RenderedWorldReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/rendered-world-anchors.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-rendered-world-anchors.json")
        outputs = validate_observations(self.record, suite)
        case, = suite["cases"]
        points = validate_reference_output(outputs[case["id"]], case["input"])
        self.before, self.after = (point["state"] for point in points)

    def test_anchors_resolve_to_live_native_entities_for_both_frames(self):
        self.assertEqual(self.record["reference"]["contract"], "rendered-world-anchors-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        for state in (self.before, self.after):
            self.assertEqual(state["turn"], 1)
            self.assertEqual(state["map"], {"width": 40, "height": 80})
            self.assertEqual({player["id"] for player in state["players"]}, OWNERS)
            observed = state["rendered_map"]
            self.assertEqual(observed["pixel_space"], "viewport-pixels-top-left")
            self.assertEqual(observed["viewport_size"], [1024, 768])
            self.assertEqual([marker["kind"] for marker in observed["elements"]],
                             ["base-name-glyphs", "scout-highlight-pixels"])
            for marker, field in zip(observed["elements"], ("bases", "units"), strict=True):
                entities = state[field]
                self.assertEqual(len(entities), 7)
                self.assertEqual({entity["owner"] for entity in entities}, OWNERS)
                entity, = [entity for entity in entities if entity["owner"] == GAIANS]
                self.assertEqual(marker["entity_id"], entity["id"])
                self.assertEqual(marker["tile_xy"], [entity["x"], entity["y"]])
                expected_offset = 44 * (20 * entity["y"] + entity["x"] // 2)
                self.assertEqual(marker["tile_offset_bytes"], expected_offset)
                self.assertEqual(entity["tile_offset_bytes"], expected_offset)
                left, top, right, bottom = marker["bounds"]
                self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 510)

    def test_east_step_moves_measured_scout_with_fixed_base_and_camera(self):
        before = self.before["rendered_map"]
        after = self.after["rendered_map"]
        base_before, scout_before = before["elements"]
        base_after, scout_after = after["elements"]
        self.assertEqual(base_before, base_after)
        self.assertEqual(base_before["text"], "GAIA'S LANDING")
        self.assertEqual(base_before["tile_xy"], [19, 67])
        self.assertEqual(base_before["bounds"], [488, 331, 569, 342])
        self.assertEqual(scout_before["entity_id"], scout_after["entity_id"])
        self.assertEqual(scout_before["tile_xy"], [19, 67])
        self.assertEqual(scout_after["tile_xy"], [21, 67])
        self.assertEqual(scout_before["bounds"], [519, 273, 532, 300])
        self.assertEqual(scout_after["bounds"], [615, 273, 628, 291])
        self.assertEqual(before["native_camera"], after["native_camera"])
        camera = before["native_camera"]
        self.assertEqual(camera["target_tile_xy"], [19, 67])
        self.assertEqual(camera["top_left_tile_xy"], [8, 54])
        self.assertEqual(camera["pixel_origin_xy"], [0, 0])
        self.assertEqual(camera["pixels_per_tile_xy"], [96, 48])
        self.assertEqual(scout_after["bounds"][0] - scout_before["bounds"][0],
                         camera["pixels_per_tile_xy"][0])

    def test_all_base_and_opponent_locations_stay_fixed(self):
        for field, excluded_owner in (("bases", None), ("units", GAIANS)):
            def locations(state):
                return {entity["id"]: (entity["x"], entity["y"], entity["tile_offset_bytes"])
                        for entity in state[field] if entity["owner"] != excluded_owner}
            self.assertEqual(locations(self.before), locations(self.after))
