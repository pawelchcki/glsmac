"""Check original Patrol interruption, capital seizure and elimination."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/scout-patrol-encounter.json"
RECORD = UI / "observations/smacx-gog-2.0-scout-patrol-encounter.json"


class ScoutPatrolEncounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.output, = validate_observations(cls.record, read_json(CASES)).values()
        cls.trace = {point["id"]: point for point in cls.output["trace"]}
        cls.geometry = list(walk_geometry(cls.output, ("rectangle", "point")))

    def test_repeated_original_includes_each_faction_and_the_requested_drag(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["reference"]["contract"], "ui.scout_patrol_encounter.v1")
        before = self.trace["patrol-mode"]
        drag = self.trace["drag-preview"]
        self.assertEqual(before["world"], drag["world"])
        self.assertEqual(drag["paint"]["destination_viewport_point"], [720, 408])
        self.assertEqual(drag["paint"]["last_green_viewport_point"], [715, 405])
        self.assertEqual(drag["paint"]["bounds"], [528, 312, 716, 406])
        for point in self.trace.values():
            self.assertEqual([row["id"] for row in point["world"]["players"]], list(range(1, 8)))

    def test_closing_the_hive_call_leaves_the_patrol_interrupted(self):
        received, selected, closed = (self.trace[phase] for phase in
                                      ("hive-call", "close-channel-selected", "interrupted-map"))
        self.assertEqual([point["diplomacy"]["session"] for point in (received, selected, closed)], [1, 1, 0])
        self.assertEqual([point["paint"]["selected_index"] for point in (received, selected)], [0, 1])
        self.assertEqual(received["world"], selected["world"])
        for point in (received, closed):
            gaia, hive = point["world"]["units"][:2]
            self.assertEqual((gaia["x"], gaia["y"], gaia["order_code"], gaia["movement_spent"]), (19, 69, 0, 3))
            self.assertEqual((hive["x"], hive["y"], hive["owner"]), (20, 68, 2))
        row, = (element for element in selected["paint"]["elements"] if element["id"] == "row-1")
        self.assertEqual((row["label"], row["bounds"]), ("CLOSE THE CHANNEL", [183, 436, 838, 456]))

    def test_opponent_enters_the_capital_before_original_elimination(self):
        losing = self.trace["hive-seizes-capital"]
        after = self.trace["gaian-elimination"]
        self.assertEqual([point["world"]["turn"] for point in (losing, after)], [1, 1])
        self.assertTrue(losing["world"]["players"][0]["alive"])
        enemy, = (unit for unit in losing["world"]["units"] if (unit["x"], unit["y"]) == (19, 67))
        self.assertEqual(enemy["owner"], 2)
        self.assertEqual(len(losing["world"]["bases"]), 6)
        self.assertIn("5 ENERGY CREDITS", losing["paint"]["message"][0]["label"])
        self.assertFalse(after["world"]["players"][0]["alive"])
        self.assertEqual((len(after["world"]["bases"]), len(after["world"]["units"])), (6, 6))
        self.assertTrue(all(row["owner"] > 1 for row in after["world"]["bases"] + after["world"]["units"]))
        self.assertEqual(after["paint"]["runtime_diagnostic"], "wine-unhandled-page-fault-after-original-elimination")
        self.assertTrue(any(row[0] == "rectangle" and row[3:] == ("hive-seizes-capital", VIEWPORT_SPACE, [182, 422, 840, 442])
                            for row in self.geometry))
        self.assertTrue(any(row[0] == "point" and row[1][-2:] == ("units", 1)
                            and row[3:] == ("hive-seizes-capital", MAP_TILE, [19, 67]) for row in self.geometry))
