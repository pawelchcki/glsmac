"""Verify original first-city and citizen-dialog locations and focus."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")


class FirstCityLocationsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/first-city-locations.json")
        cls.record = read_json(UI / "observations/smacx-gog-2.0-first-city-locations.json")
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = cls.output["trace"]

    def test_city_open_citizen_selection_cancel_and_return(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual([point["id"] for point in self.trace],
                         ["first-city-map", "city-open", "job-open", "worker-focused", "job-cancelled", "city-closed"])
        self.assertEqual([point["screen"] for point in self.trace], ["map", "city", "citizen", "citizen", "city", "map"])
        for point in (self.trace[0], self.trace[5]):
            self.assertIsNone(point["chooser"])
            self.assertEqual(point["elements"], {})
        before, after = self.trace[1], self.trace[4]
        self.assertEqual(before["base_title"], "GAIA'S LANDING")
        self.assertEqual(after["base_title"], before["base_title"])
        self.assertEqual(after["elements"], before["elements"])

    def test_original_city_panes_and_visible_content_have_bounds(self):
        self.assertEqual(self.output["space"], "viewport-pixels-top-left")
        self.assertEqual(self.output["size"], [1024, 768])
        controls = self.trace[1]["elements"]
        self.assertEqual(len(controls), 51)
        for name, bounds in {
            "city-name": [401, 590, 623, 614], "citizen-portrait": [269, 628, 307, 676],
            "nutrients-pane": [176, 98, 312, 252], "nutrient-grid": [185, 126, 303, 216],
            "base-tiles": [322, 103, 704, 294], "resource-pane": [315, 325, 848, 414],
            "allocation-pane": [315, 417, 848, 506], "queue": [143, 574, 238, 594],
            "queue-row-1": [149, 601, 219, 612], "queue-row-8": [149, 699, 219, 710],
            "production-grid": [17, 659, 127, 721], "forces-supported-pane": [783, 571, 1016, 759],
        }.items():
            with self.subTest(name=name):
                self.assertEqual(controls[name]["bounds"], bounds)
        self.assertEqual([controls[f"{name}-tab"]["selected"] for name in ("resource", "support", "psych")],
                         [True, False, False])
        for point in self.trace:
            for element in point["elements"].values():
                left, top, right, bottom = element["bounds"]
                self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)

    def test_worker_and_doctor_share_stable_painted_row_geometry(self):
        initial, focused = self.trace[2:4]
        self.assertEqual(initial["chooser"], {
            "jobs": ["WORKER", "DOCTOR"], "doctor_effect": "+2 PSYCH", "selected": "DOCTOR",
        })
        self.assertEqual(focused["chooser"], {**initial["chooser"], "selected": "WORKER"})
        self.assertEqual(initial["elements"], focused["elements"])
        self.assertEqual(len(initial["elements"]), 15)
        for identity, bounds in {
            "worker": [212, 387, 809, 407], "doctor": [212, 409, 809, 429],
            "doctor-effect": [745, 413, 808, 427], "job-ok": [213, 439, 508, 459],
            "job-cancel": [514, 439, 809, 459],
        }.items():
            self.assertEqual(initial["elements"][identity]["bounds"], bounds)
        for index, element in ((2, "citizen-portrait"), (4, "job-cancel")):
            left, top, right, bottom = self.trace[index - 1]["elements"][element]["bounds"]
            x, y = self.case["input"]["steps"][index]["input"]
            self.assertTrue(left <= x < right and top <= y < bottom)

    def test_native_city_and_all_seven_factions_are_preserved(self):
        world = self.output["world"]
        self.assertEqual(world["turn"], 1)
        owners = set(range(1, 8))
        self.assertEqual({row["id"] for row in world["players"]}, owners)
        for group in ("bases", "units"):
            self.assertEqual(len(world[group]), 7)
            self.assertEqual({actor["owner"] for actor in world[group]}, owners)
        home, = [row for row in world["bases"] if row["owner"] == 1]
        self.assertEqual([home["x"], home["y"]], [19, 67])
        self.assertEqual((home["population"], home["specialists"], home["project_id"]), (1, 1, 1))


if __name__ == "__main__":
    unittest.main()
