"""Verify original Scout combat audio against paired silent controls and world traces."""

from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/scout-combat-audio.json"
RECORD = UI / "observations/smacx-gog-2.0-scout-combat-audio.json"
PRIOR = UI / "observations/smacx-gog-2.0-live-scout-combat.json"


class ScoutCombatAudioReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_exact_original_repeats_match_the_accepted_combat_states_and_geometry(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], "ui.scout_combat_audio.v1")
        self.assertEqual(reference["scout_battle_reference_sha256"], sha256(PRIOR.read_bytes()).hexdigest())
        previous = {point["id"]: point for point in read_json(PRIOR)["observations"][0]["output"]["trace"]}
        for case in self.suite["cases"]:
            output = self.outputs[case["id"]]
            self.assertEqual([point["id"] for point in output["trace"]], case["input"]["checkpoints"])
            for point in output["trace"]:
                if point["id"] in previous:
                    self.assertEqual({name: value for name, value in point.items() if name != "virtual_output"},
                                     previous[point["id"]])

    def test_sound_effects_are_observed_only_in_two_windows_with_sfx_enabled(self):
        samples = {
            "quiet-map": "silence",
            "cancelled-incoming-call": "signal",
            "call-closed": "silence",
            "promotion": "signal",
        }
        for case in self.suite["cases"]:
            points = {point["id"]: point for point in self.outputs[case["id"]]["trace"]}
            enabled = case["input"]["sfx_enabled"]
            for name, expected in samples.items():
                self.assertEqual(points[name]["virtual_output"], {
                    "source": "isolated-virtual-sink-monitor", "format": "s16le", "sample_rate": 44100,
                    "channels": 2, "original_playback_streams": 1,
                    "pcm": expected if enabled else "silence",
                })
            isolate = points["voice-off"]["panel"]["buttons"]
            self.assertTrue(isolate["SFX"]["selected"])
            self.assertFalse(isolate["MUSIC"]["selected"])
            self.assertFalse(isolate["VOICE"]["selected"])
            if not enabled:
                self.assertFalse(points["sfx-off"]["panel"]["buttons"]["SFX"]["selected"])

    def test_battle_checkpoints_include_actual_dialog_geometry_and_actor_locations(self):
        output = self.outputs["original-scout-battle-audio-on"]
        points = {point["id"]: point for point in output["trace"]}
        self.assertEqual(points["first-odds"]["dialog"]["selected"], 0)
        self.assertEqual(points["proceed-selected"]["dialog"]["selected"], 1)
        defender = points["proceed-selected"]["world"]["units"][1]
        self.assertEqual((defender["owner"], defender["x"], defender["y"]), (2, 20, 68))
        promotion = points["promotion"]["world"]
        self.assertEqual(len(promotion["players"]), 7)
        self.assertEqual(len(promotion["units"]), 7)
        self.assertEqual((promotion["units"][0]["owner"], promotion["units"][0]["damage"]), (1, 1))
        self.assertEqual((promotion["units"][1]["owner"], promotion["units"][1]["damage"]), (2, 10))
        self.assertEqual(len(points["first-battle-milestone"]["world"]["units"]), 6)
        locations = list(walk_geometry(output, ("rectangle", "point")))
        self.assertTrue(any(kind == "rectangle" and phase == "promotion" and space == VIEWPORT_SPACE and label == "OK"
                            for kind, path, label, phase, space, flags in locations))
        self.assertTrue(any(kind == "point" and phase == "proceed-selected" and space == MAP_TILE and flags == [20, 68]
                            for kind, path, label, phase, space, flags in locations))
