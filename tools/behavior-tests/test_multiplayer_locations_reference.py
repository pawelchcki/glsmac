from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from ui.spatial import VIEWPORT_SPACE


DIRECTORY = Path(__file__).with_name("ui")


class MultiplayerLocationsReferenceTests(unittest.TestCase):
    def test_every_recorded_setup_control_has_an_in_bounds_location(self):
        suite = read_json(DIRECTORY / "cases/multiplayer-locations.json")
        record = read_json(DIRECTORY / "observations/smacx-gog-2.0-multiplayer-locations.json")
        results = validate_observations(record, suite)
        self.assertEqual(record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(record["reference"]["contract"], "ui.multiplayer_locations.v1")
        self.assertEqual(record["repeat"], 2)

        case, = suite["cases"]
        points = results[case["id"]]["checkpoints"]
        self.assertEqual(len(points), 10)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in points), 79)
        standard = read_json(DIRECTORY / "observations/smacx-gog-2.0-multiplayer-setup.json")
        self.assertEqual([point["state"] for point in points], standard["observations"][0]["output"]["trace"])

        for index, point in enumerate(points):
            with self.subTest(checkpoint=index):
                location = point["locations"]
                self.assertEqual(location["space"], VIEWPORT_SPACE)
                self.assertEqual(location["size"], [1024, 768])
                state = point["state"]
                elements = location["elements"]
                by_id = {row["id"]: row for row in elements}
                self.assertEqual(len(by_id), len(elements))
                self.assertEqual([row["label"] for row in elements if row["role"] == "option"], state["entries"])
                self.assertEqual([row["label"] for row in elements if row.get("selected")], state["selected"])
                self.assertEqual([row["label"] for row in elements if row["role"] == "button"], state.get("buttons", []))
                for row in elements:
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(all(type(value) is int for value in row["bounds"]))
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    if row["parent"] is not None:
                        x1, y1, x2, y2 = by_id[row["parent"]]["bounds"]
                        self.assertTrue(x1 <= left and y1 <= top and right <= x2 and bottom <= y2)
                    self.assertIn(row["measurement"], {"glyph-pixels", "painted-frame", "painted-control"})

        first, last = [points[i]["locations"]["elements"] for i in (1, 7)]
        self.assertEqual([row["bounds"] for row in first], [row["bounds"] for row in last])
        self.assertEqual(first[0]["bounds"], [261, 284, 763, 484])
