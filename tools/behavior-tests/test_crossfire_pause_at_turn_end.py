"""Validate the original Pause at End effect on ordinary turn progression."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).parent / "ui"
CASES = UI / "cases/crossfire-pause-at-turn-end.json"
RECORD = UI / "observations/smacx-gog-2.0-crossfire-pause-at-turn-end.json"


class CrossfirePauseAtTurnEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.cancel, cls.apply = (cls.outputs[case["id"]] for case in cls.suite["cases"])
        cls.cancel_trace, cls.apply_trace = ({step["id"]: step for step in output["trace"]}
                                             for output in (cls.cancel, cls.apply))

    def test_pinned_original_repeats_keep_the_same_seven_player_opening(self):
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], "ui.crossfire_pause_at_turn_end.v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(self.cancel["opening"], self.apply["opening"])
        self.assertEqual(self.cancel["opening_energy_reserves"], self.apply["opening_energy_reserves"])
        for output in self.outputs.values():
            self.assertEqual((output["space"], output["size"]), (VIEWPORT_SPACE, [800, 600]))
            self.assertEqual(output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
            for step in [output["opening"], *(row for row in output["trace"] if "world" in row)]:
                world = step["world"]
                self.assertEqual([player["id"] for player in world["players"]], list(range(1, 8)))
                for kind in ("units", "bases"):
                    self.assertEqual(sorted(entity["owner"] for entity in world[kind]), list(range(1, 8)))

    def test_the_same_draft_only_changes_the_setting_when_applied(self):
        self.assertEqual(list(self.cancel_trace), ["map", "preferences", "pause-checked",
                                                   "preferences-closed", "after-hold"])
        self.assertEqual(list(self.apply_trace), [*self.cancel_trace, "after-turn-complete"])
        self.assertEqual(self.cancel_trace["pause-checked"], self.apply_trace["pause-checked"])
        for trace, committed in ((self.cancel_trace, False), (self.apply_trace, True)):
            initial = trace["preferences"]
            draft = trace["pause-checked"]
            after = trace["preferences-closed"]
            self.assertEqual(initial["panel"]["active_tab"], "PREFERENCES")
            option = prefs_checkbox(initial)
            self.assertFalse(option["checked"])
            self.assertTrue(prefs_checkbox(draft)["checked"])
            self.assertFalse(draft["committed"]["pause_at_end"])
            self.assertEqual(after["committed"]["pause_at_end"], committed)
            self.assertIsNone(after["panel"])

    def test_hold_pauses_only_when_committed_and_turn_complete_resumes_it(self):
        automatic = self.cancel_trace["after-hold"]
        paused = self.apply_trace["after-hold"]
        manual = self.apply_trace["after-turn-complete"]
        self.assertEqual(paused["world"]["turn"], 1)
        self.assertEqual(paused["year"]["label"], "MISSION YEAR 2101")
        self.assertEqual(paused["selection"]["active_unit_runtime_id"], -1)
        self.assertEqual(paused["controls"]["turn_complete"]["label"], "TURN COMPLETE")
        self.assertEqual(automatic["year"]["label"], "MISSION YEAR 2102")
        self.assertEqual(manual["year"]["label"], "MISSION YEAR 2102")
        self.assertEqual(automatic["world"], manual["world"])
        self.assertEqual(automatic["energy_reserves"], manual["energy_reserves"])
        start = self.apply["opening"]["world"]
        self.assertEqual(paused["world"]["players"], start["players"])
        self.assertEqual(paused["world"]["bases"], start["bases"])
        self.assertEqual(paused["energy_reserves"], self.apply["opening_energy_reserves"])
        human, = [unit for unit in paused["world"]["units"] if unit["owner"] == 1]
        self.assertEqual((human["x"], human["y"], human["order_code"], human["movement_spent"]), (19, 67, 2, 0))
        self.assertEqual([unit for unit in paused["world"]["units"] if unit["owner"] != 1],
                         [unit for unit in start["units"] if unit["owner"] != 1])

    def test_painted_controls_are_measured_inside_the_original_display(self):
        for output, count in ((self.cancel, 85), (self.apply, 88)):
            rectangles = [item for item in walk_geometry(output, ("rectangle",)) if item[4] == VIEWPORT_SPACE]
            self.assertEqual(len(rectangles), count)
            for _, _, _, _, _, (left, top, right, bottom) in rectangles:
                self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600)


def prefs_checkbox(point):
    row, = [item for item in point["panel"]["rows"] if item["label"] == "PAUSE AT END OF TURN."]
    return row
