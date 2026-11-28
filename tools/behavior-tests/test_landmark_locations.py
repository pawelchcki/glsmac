"""Verify the original map landmark name, erase, and Save/Load evidence."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")


class LandmarkLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/landmark-locations.json")
        cls.record = read_json(UI / "observations/smacx-gog-2.0-landmark-locations.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}

    def test_repeat_provenance_and_map_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], self.case["algorithm"])
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(len(self.trace), 22)
        self.assertEqual([point["id"] for point in self.trace], [step["id"] for step in self.case["input"]["steps"]])
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(self.output["size"], [1024, 768])

    def test_same_pointer_pick_in_two_map_modes(self):
        unit = self.points["unit-mode-camera-pick"]["native"]
        view = self.points["view-mode-tile-pick"]["native"]
        initial = self.points["map-ready"]["native"]
        self.assertEqual(initial["camera"]["target_tile_xy"], [19, 67])
        self.assertEqual(unit["camera"]["target_tile_xy"], [21, 67])
        self.assertEqual(view["camera"]["target_tile_xy"], [21, 67])
        self.assertEqual((unit["mode"], view["mode"]), (1, 0))
        self.assertEqual(unit["cursor"], [19, 67])
        self.assertEqual(view["cursor"], [21, 67])
        self.assertEqual(view["landmarks"], [])
        self.assertEqual(view["camera"]["pixels_per_tile_xy"], [96, 48])

    def test_map_commands_and_name_controls_use_measured_locations(self):
        commands = self.points["landmark-commands"]["paint"]["landmark_commands"]
        self.assertEqual([(command["label"], command["bounds"]) for command in commands],
                         [("NAME LANDMARK", [140, 341, 453, 361]), ("ERASE LANDMARK", [140, 361, 453, 381])])
        original = self.points["name-open"]["paint"]
        typed = self.points["name-draft"]["paint"]
        self.assertEqual(original["caption"], {"label": "ENTER NAME FOR LANDMARK", "bounds": [407, 266, 613, 276]})
        self.assertEqual(original["name_frame"], [178, 290, 844, 322])
        self.assertIsNone(original["draft"])
        self.assertEqual(typed["draft"], {"label": "TRACE RIDGE", "bounds": [233, 298, 330, 310]})
        self.assertEqual([(control["label"], control["bounds"]) for control in typed["controls"]],
                         [("OK", [181, 334, 508, 354]), ("CANCEL", [514, 334, 841, 354])])
        self.assertEqual(self.points["name-draft"]["native"]["landmarks"], [])

    def test_refused_erasure_preserves_and_confirmation_removes(self):
        no, yes = (self.points[point]["paint"] for point in ("erase-open", "erase-yes-selected"))
        for ui, selected in ((no, [True, False]), (yes, [False, True])):
            self.assertEqual(ui["prompt"], {"label": "TRACE RIDGE", "bounds": [183, 293, 437, 305]})
            self.assertEqual([(choice["label"], choice["bounds"]) for choice in ui["choices"]],
                             [("NO", [182, 320, 839, 340]), ("YES", [182, 342, 839, 362])])
            self.assertEqual([choice["selected"] for choice in ui["choices"]], selected)
            self.assertEqual(ui["ok"]["bounds"], [182, 372, 839, 392])
        marker = self.points["named-map"]["native"]["landmarks"]
        self.assertEqual(marker, [{"slot": 0, "tile": [21, 67], "label": "TRACE RIDGE"}])
        self.assertEqual(self.points["erase-declined"]["native"]["landmarks"], marker)
        self.assertEqual(self.points["erase-confirmed"]["native"]["landmarks"], [])
        self.assertIsNone(self.points["erased-map"]["paint"]["label"])

    def test_actual_file_selection_restores_native_first_then_paint(self):
        named = self.points["named-map"]
        opening, summary, loaded = (self.points[key] for key in ("load-open", "load-summary", "reloaded"))
        self.assertEqual(opening["native"]["landmarks"], [])
        frame = next(element for element in opening["paint"]["elements"] if element["id"] == "entry-file-label")
        self.assertEqual(frame["label"], "TRACE.SAV")
        self.assertEqual(summary["paint"]["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(summary["paint"]["controls"][0]["bounds"], [206, 459, 508, 479])
        self.assertEqual(summary["native"]["landmarks"], named["native"]["landmarks"])
        self.assertEqual(loaded["native"]["landmarks"], named["native"]["landmarks"])
        self.assertEqual(loaded["paint"]["label"], named["paint"]["label"])
        self.assertEqual(loaded["paint"]["label"], {"label": "TRACE RIDGE", "bounds": [488, 331, 570, 340]})
        first_file = next(index for index, point in enumerate(self.trace) if point["save_present"])
        self.assertEqual(self.trace[first_file]["id"], "saved")
        self.assertTrue(all(point["save_present"] for point in self.trace[first_file:]))

    def test_native_tile_and_all_player_world_guards(self):
        tile = self.output["target_tile"]
        self.assertEqual((tile["x"], tile["y"], tile["address_offset_bytes"]), (21, 67, 59400))
        self.assertEqual(tile["territory_owner_slot"], 1)
        self.assertEqual(tile["items"] & 3, 0)
        self.assertEqual(self.output["native_tiles_checked"], 1600)
        for point in self.trace:
            self.assertEqual(point["tile_changes"], [])
        world = self.output["world"]
        owners = set(range(1, 8))
        self.assertEqual(world["turn"], 1)
        self.assertEqual(world["map"], {"width": 40, "height": 80})
        self.assertEqual({player["id"] for player in world["players"]}, owners)
        self.assertEqual({actor["owner"] for actor in world["bases"]}, owners)
        self.assertEqual({actor["owner"] for actor in world["units"]}, owners)
        self.assertEqual(set(self.output["relationships"]), {f"player:{owner}" for owner in owners})
