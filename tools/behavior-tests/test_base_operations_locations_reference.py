from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from state_trace.schema import validate_reference_output


DIRECTORY = Path(__file__).with_name("state_trace")
OWNERS = {f"player:{slot}" for slot in range(1, 8)}


class BaseOperationsLocationsReferenceTests(unittest.TestCase):
    def setUp(self):
        suite = read_json(DIRECTORY / "cases/base-operations-locations.json")
        self.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-base-operations-locations.json")
        outputs = validate_observations(self.record, suite)
        case, = suite["cases"]
        checkpoints = validate_reference_output(outputs[case["id"]], case["input"])
        self.world = {}
        self.report = {}
        for point in checkpoints:
            state = dict(point["state"])
            self.report[point["id"]] = state.pop("base_operations")
            self.world[point["id"]] = state
        self.opened = self.report["report-open"]
        self.selected = self.report["production-row-selected"]

    def test_menu_opens_report_and_escape_restores_gameplay_map(self):
        self.assertEqual(self.record["reference"]["contract"], "base-operations-locations-v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual([report["visible"] for report in self.report.values()], [False, True, True, False])
        first = self.report["first-city-map"]
        self.assertEqual(first, self.report["report-closed"])
        self.assertEqual(first["panes"], {})
        self.assertEqual(first["controls"], [])
        self.assertIsNone(first["production_row"])
        for report in self.report.values():
            self.assertEqual(report["pixel_space"], "viewport-pixels-top-left")
            self.assertEqual(report["viewport_size"], [1024, 768])

    def test_painted_panes_and_control_locations_stay_fixed_on_selection(self):
        self.assertEqual(self.opened["panes"], {
            "heading-and-tabs": [190, 6, 834, 54],
            "heading-inset": [193, 9, 831, 29],
            "production-list": [190, 56, 834, 503],
            "footer-inset": [262, 507, 762, 533],
        })
        self.assertEqual(self.opened["title"],
                         {"text": "GAIAN BASE OPERATIONS", "bounds": [427, 13, 596, 24]})
        expected = [
            ("production", [193, 31, 403, 51], [252, 36, 343, 46]),
            ("citizens", [405, 31, 617, 51], [480, 36, 540, 46]),
            ("garrison", [619, 31, 831, 51], [688, 36, 760, 46]),
            ("datalinks", [265, 510, 511, 530], [348, 515, 423, 525]),
            ("close", [513, 510, 759, 530], [613, 515, 658, 525]),
        ]
        controls = self.opened["controls"]
        self.assertEqual([(control["id"], control["bounds"], control["label"]["bounds"])
                          for control in controls], expected)
        self.assertEqual([control["label"]["text"] for control in controls],
                         [identifier.upper() for identifier, _, _ in expected])
        self.assertEqual([control["id"] for control in controls if control.get("selected")], ["production"])
        for field in ("panes", "title", "controls"):
            self.assertEqual(self.opened[field], self.selected[field])

    def test_native_and_painted_row_selection_agree(self):
        native_before = self.opened["native"]
        native_after = self.selected["native"]
        self.assertEqual(native_before["selection_code"], -1)
        self.assertEqual(native_after["selection_code"], 1024)
        self.assertEqual(native_before["local_bounds"], {
            "client": [26, 3, 670, 500],
            "frame": [23, 0, 673, 553],
            "focus_row": [29, 56, 668, 96],
        })
        self.assertEqual(native_before["local_bounds"], native_after["local_bounds"])
        before, after = self.opened["production_row"], self.selected["production_row"]
        self.assertFalse(before["selected"])
        self.assertEqual(before["outline_bounds"], [193, 59, 831, 99])
        self.assertEqual(before["outline_rgb"], [59, 90, 51])
        self.assertEqual(after, dict(before, selected=True, outline_rgb=[0, 235, 0]))
        self.assertEqual(before["city"], {"text": "GAIA'S LANDING", "bounds": [240, 65, 330, 74]})
        self.assertEqual(before["project"], {"text": "FORMERS", "bounds": [493, 74, 539, 83]})
        self.assertEqual(before["status"], {"text": "(9/16) TURNS: 7", "bounds": [737, 74, 825, 85]})
        self.assertEqual(before["icons"], {"city": [196, 67, 230, 92], "project": [442, 70, 474, 94]})

    def test_report_row_resolves_to_the_stationary_native_city(self):
        first = self.world["first-city-map"]
        self.assertEqual(first["turn"], 1)
        self.assertEqual(first["map"], {"width": 40, "height": 80})
        self.assertEqual({player["id"] for player in first["players"]}, OWNERS)
        for state in self.world.values():
            self.assertEqual(first, state)
            for field in ("units", "bases"):
                self.assertEqual(len(state[field]), 7)
                self.assertEqual({row["owner"] for row in state[field]}, OWNERS)
        row = self.selected["production_row"]
        city, = [record for record in first["bases"] if record["owner"] == "player:1"]
        self.assertEqual(row["entity_id"], city["id"])
        self.assertEqual(row["tile_xy"], [city["x"], city["y"]])
        self.assertEqual(row["tile_xy"], [19, 67])
        self.assertEqual(city["project"], "formers")
