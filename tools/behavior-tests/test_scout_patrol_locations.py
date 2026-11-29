"""Check the original Patrol command preview and unit movement over time."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/scout-patrol-locations.json"
RECORD = UI / "observations/smacx-gog-2.0-scout-patrol-locations.json"


class ScoutPatrolLocationsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cases = read_json(CASES)
        cls.case, = cases["cases"]
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {point["id"]: point for point in cls.output["trace"]}

    def test_original_repeated_and_measured_the_action_menu(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual((reference["kind"], reference["executable_sha256"], reference["contract"]),
                         ("original-executable", EXECUTABLE_SHA256, self.case["algorithm"]))
        menu = self.trace["action-menu"]["menu"]
        self.assertEqual(menu["headers"][menu["child"]["parent_index"]]["label"], "ACTION")
        patrol, = (row for row in menu["child"]["rows"] if row.get("label") == "PATROL")
        self.assertEqual(patrol["bounds"], [140, 121, 418, 141])

    def test_drag_preview_keeps_original_world_and_has_two_viewport_endpoints(self):
        mode, preview = (self.trace[phase] for phase in ("patrol-mode", "drag-preview"))
        self.assertEqual(preview["world"], mode["world"])
        self.assertEqual(preview["selected"], [1, 0])
        arrow = preview["paint"]["route_preview"]
        self.assertEqual(arrow["start_viewport_point"], [528, 312])
        self.assertEqual(arrow["destination_viewport_point"], [432, 264])
        indexed = list(walk_geometry(self.output, ("rectangle", "point")))
        for key, kind in (("bounds", "rectangle"), ("start_viewport_point", "point"),
                          ("destination_viewport_point", "point")):
            self.assertTrue(any(row[0] == kind and row[1][-1] == key and row[3:] == (
                "drag-preview", VIEWPORT_SPACE, arrow[key]) for row in indexed))

    def test_patrol_moves_through_both_endpoints_with_all_factions_observed(self):
        route = (("outbound-first-step", 2101, [18, 66], 24), ("far-endpoint", 2102, [17, 65], 0),
                 ("return-first-step", 2103, [18, 66], 24), ("home-endpoint", 2104, [19, 67], 0))
        geometry = list(walk_geometry(self.output, ("point",)))
        for phase, year, tile, order in route:
            with self.subTest(phase=phase):
                point = self.trace[phase]
                actor = point["world"]["units"][0]
                self.assertEqual((actor["owner"], actor["prototype_name"], actor["order_code"]), (1, "Scout Patrol", order))
                self.assertEqual([actor["x"], actor["y"]], tile)
                self.assertEqual(point["paint"]["mission_year"]["label"], f"MISSION YEAR {year}")
                self.assertEqual(len(point["world"]["players"]), 7)
                self.assertEqual(len(point["diplomacy"]["relationships"]), 7)
                self.assertTrue(any(row[1][-2:] == ("units", 0) and row[3:] == (phase, MAP_TILE, tile)
                                    for row in geometry))
