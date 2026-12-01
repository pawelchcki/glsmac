"""Verify the repeated Classic refusal of an unchanged original Alien Crossfire save."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


BEHAVIOR = Path(__file__).parent
UI = BEHAVIOR / "ui"
CASE = "alien-crossfire-first-city-save-to-classic"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
CROSSFIRE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class CrossfireToClassicLoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/crossfire-to-classic-load.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-crossfire-to-classic-load.json")
        cls.output = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["target_steps"]}

    def paint(self, identity):
        return self.points[identity]["locations"]

    def assert_click(self, identity, bounds):
        x, y = self.steps[identity]["actions"][0]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_pins_both_editions_and_the_earlier_original_first_city_save(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        source = self.output["source"]
        observed = BEHAVIOR / "state_trace/observations/smacx-gog-2.0-save-load.json"
        cases = read_json(BEHAVIOR / "state_trace/cases/save-load.json")
        expected = validate_observations(read_json(observed), cases)[source["case"]]
        self.assertEqual(source["executable_sha256"], CROSSFIRE)
        self.assertEqual(source["case"], self.case["input"]["source_case"])
        self.assertEqual(source["observation_sha256"], hashlib.sha256(observed.read_bytes()).hexdigest())
        self.assertEqual(source["checkpoints"], 6)
        self.assertEqual(source["saved_state"], expected["checkpoints"][5]["state"])

    def test_source_is_a_real_playable_alien_crossfire_first_city_save(self):
        state = self.output["source"]["saved_state"]
        self.assertEqual(state["persistence"], {"save_present": True, "screen": "map"})
        self.assertEqual(state["turn"], 1)
        self.assertEqual(state["map"], {"width": 40, "height": 80})
        self.assertEqual([len(state[key]) for key in ("players", "bases", "units")], [7, 7, 7])
        active = next(base for base in state["bases"] if base["owner"] == "player:1")
        self.assertEqual((active["x"], active["y"], active["population"]), (19, 67, 1))

    def test_classic_shows_a_real_load_error_with_the_original_save_selected(self):
        self.assertEqual(self.output["result"], {
            "filename": "TRACE.SAV", "accepted": False, "error_dialog": "LOAD ERROR",
            "byte_identical_transfer_and_rejection": True,
        })
        self.assertEqual(len(self.trace), 5)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        selector = self.paint("classic-load-selected")
        self.assertEqual([row["label"] for row in selector["rows"]], ["..", "AUTO", "TRACE.SAV"])
        self.assertEqual([row["label"] for row in selector["rows"] if row["selected"]], ["TRACE.SAV"])
        self.assertEqual(selector["filename_field"]["text"], "TRACE.SAV")
        self.assert_click("classic-load-error", selector["ok"]["bounds"])
        error = self.paint("classic-load-error")
        self.assertEqual(error["frame"], [171, 293, 853, 474])
        self.assertEqual(error["title"], {"label": "LOAD ERROR", "bounds": [466, 304, 556, 314]})
        self.assertEqual(error["message"], {"label": "ERROR READING FILE", "bounds": [432, 351, 587, 363]})
        self.assertEqual(error["path_line"], {"basename": "TRACE.SAV", "top": 391, "bottom": 406})
        self.assertEqual(error["ok"]["bounds"], [181, 440, 841, 460])

    def test_original_ok_returns_to_title_and_file_can_be_selected_again(self):
        for identity, focus in (("classic-title", "START GAME"), ("classic-error-dismissed", "LOAD GAME")):
            self.assertEqual([row["label"] for row in self.paint(identity)["buttons"] if row["selected"]], [focus])
        self.assert_click("classic-error-dismissed", self.paint("classic-load-error")["ok"]["bounds"])
        load = next(row for row in self.paint("classic-error-dismissed")["buttons"] if row["label"] == "LOAD GAME")
        self.assert_click("classic-load-reopened", load["plate_bounds"])
        self.assertEqual(self.paint("classic-load-selected"), self.paint("classic-load-reopened"))
        for point in self.trace:
            self.assertNotIn("world", point)


if __name__ == "__main__":
    unittest.main()
