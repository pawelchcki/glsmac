"""Check original Patrol preview geometry and the effect of an actual waypoint."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/scout-patrol-waypoint.json"
RECORD = UI / "observations/smacx-gog-2.0-scout-patrol-waypoint.json"


class ScoutPatrolWaypointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.suite = read_json(CASES)
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.direct, cls.waypoint = ({point["id"]: point for point in output["trace"]}
                                    for output in cls.outputs.values())

    def test_both_repeated_originals_preserve_world_state_through_drag(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.scout_patrol_waypoint.v1")
        opening = self.direct["patrol-mode"]["world"]
        for trace in (self.direct, self.waypoint):
            for phase, point in trace.items():
                self.assertEqual(len(point["world"]["players"]), 7)
                if phase in ("patrol-mode", "waypoint-preview", "waypoint-marked", "drag-preview"):
                    self.assertEqual(point["selected"], [1, 0])
                    self.assertEqual(point["world"], opening)
        self.assertEqual(self.waypoint["waypoint-preview"]["paint"]["route_preview"],
                         self.waypoint["waypoint-marked"]["paint"]["route_preview"])

    def test_viewport_preview_reports_the_waypoint_and_both_segments(self):
        direct = self.direct["drag-preview"]["paint"]
        bent = self.waypoint["drag-preview"]["paint"]
        self.assertEqual(direct["route_preview"]["bounds"], [337, 312, 529, 313])
        self.assertNotIn("additional_preview_segments", direct)
        legs = bent["additional_preview_segments"]
        self.assertEqual([(leg["start_viewport_point"], leg["destination_viewport_point"]) for leg in legs],
                         [([528, 312], [432, 264]), ([432, 264], [336, 312])])
        geometry = list(walk_geometry(self.outputs["original-scout-patrol-waypoint"], ("rectangle", "point")))
        self.assertTrue(any(row[0] == "point" and row[3:] == ("drag-preview", VIEWPORT_SPACE, [432, 264])
                            for row in geometry))
        self.assertTrue(any(row[0] == "rectangle" and row[3:] == ("drag-preview", VIEWPORT_SPACE, legs[1]["bounds"])
                            for row in geometry))

    def test_original_waypoint_delays_arrival_and_resumes_after_order_zero(self):
        for trace, case in zip((self.direct, self.waypoint), self.suite["cases"], strict=True):
            routes = case["input"]["readbacks"]
            for phase, turn, x, y, order in routes:
                with self.subTest(case=case["id"], phase=phase):
                    point = trace[phase]
                    scout = point["world"]["units"][0]
                    self.assertEqual(point["world"]["turn"], turn)
                    self.assertEqual((scout["x"], scout["y"], scout["order_code"]), (x, y, order))
                    self.assertEqual(len(point["diplomacy"]["relationships"]), 7)
            tile = routes[-1][2:4]
            self.assertTrue(any(row[1][-2:] == ("units", 0) and row[3:] == (routes[-1][0], MAP_TILE, tile)
                                for row in walk_geometry(self.outputs[case["id"]], ("point",))))
        self.assertEqual(self.direct["far-endpoint"]["world"]["turn"], 2)
        self.assertEqual(self.waypoint["far-endpoint"]["world"]["turn"], 4)
