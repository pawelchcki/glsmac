"""Validate paired original movement audio, Preferences geometry, and actor state."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import MAP_TILE, VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/individual-audio.json"
RECORD = UI / "observations/smacx-gog-2.0-individual-audio.json"


class IndividualAudioReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        outputs = validate_observations(cls.record, cls.suite)
        cls.enabled, cls.muted = (outputs[case["id"]] for case in cls.suite["cases"])
        cls.paths = [{point["id"]: point for point in output["trace"]} for output in (cls.enabled, cls.muted)]

    def test_both_routes_have_two_independent_original_repeats(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.individual_audio.v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        for case, output in zip(self.suite["cases"], (self.enabled, self.muted), strict=True):
            self.assertEqual([step["id"] for step in output["trace"]], case["input"]["checkpoints"])
            self.assertEqual((output["space"], output["size"]), (VIEWPORT_SPACE, [1024, 768]))

    def test_same_move_produces_a_short_signal_only_with_sfx_enabled(self):
        for points, movement in zip(self.paths, ("short-signal", "silence"), strict=True):
            self.assertEqual({name: step["virtual_output"]["pcm"] for name, step in points.items()
                              if step["virtual_output"] is not None}, {
                "stationary": "silence", "scout-move": movement, "all-individual-off": "silence",
                "music-only-before-ok": "sustained-signal", "music-only-after-ok": "sustained-signal",
            })
            for step in points.values():
                result = step["virtual_output"]
                if result is not None:
                    self.assertEqual(result, {"source": "isolated-virtual-sink-monitor", "sample_rate": 44100,
                                              "channels": 2, "format": "s16le", "playback_streams": 1,
                                              "pcm": result["pcm"]})

    def test_music_starts_before_ok_and_main_reconciles_on_reopening(self):
        for index, points in enumerate(self.paths):
            toggles = {
                "open-preferences": {"MAIN", "SFX", "VOICE", "MUSIC"},
                "music-off": {"MAIN", "SFX", "VOICE"},
                "voice-off": {"MAIN", "SFX"},
                "sfx-off": {"MAIN"},
                "all-individual-off": {"MAIN"} if index == 0 else set(),
                "reopen-preferences": {"MAIN", "SFX"} if index == 0 else set(),
                "music-only-before-ok": {"MAIN", "MUSIC"},
            }
            for name, expected in toggles.items():
                buttons = points[name]["panel"]["buttons"]
                for control in ("MAIN", "SFX", "VOICE", "MUSIC"):
                    selected = control in expected
                    self.assertEqual(buttons[control]["selected"], selected)
                    self.assertEqual(buttons[control]["label"], f"{control} {'ON' if selected else 'OFF'}")
                self.assertEqual(buttons["OK"]["native_bounds"], [195, 487, 409, 507])
            self.assertIsNone(points["music-only-after-ok"]["panel"])

    def test_both_routes_record_the_same_all_player_and_native_tile_transition(self):
        self.assertEqual(self.enabled["world"], self.muted["world"])
        self.assertEqual(self.enabled["native_map"], self.muted["native_map"])
        world = self.enabled["world"]
        before = world["before-move"]
        self.assertEqual((len(before["players"]), len(before["bases"]), len(before["units"])), (7, 7, 7))
        scout = before["units"][0]
        self.assertEqual((scout["owner"], scout["prototype_id"], scout["x"], scout["y"], scout["movement_spent"]),
                         (1, 2, 19, 67, 0))
        updated = deepcopy(before)
        updated["units"][0].update(x=20, y=68, movement_spent=3)
        self.assertEqual(world["after-move"], updated)
        for output in (self.enabled, self.muted):
            names = [point["world_state"] for point in output["trace"]]
            move = next(i for i, point in enumerate(output["trace"]) if point["id"] == "scout-move")
            self.assertEqual(names, ["before-move"] * move + ["after-move"] * (len(names) - move))
        observed = self.enabled["native_map"]
        self.assertEqual(observed["native_tile_count"], 1600)
        self.assertNotEqual(observed["before_sha256"], observed["after_sha256"])
        for column in (observed["changed_tiles_before"], observed["changed_tiles_after"]):
            self.assertTrue({(19, 67), (20, 68)} <= {tuple(row[1:3]) for row in column})

    def test_painted_controls_and_changed_native_tiles_are_searchable(self):
        entries = list(walk_geometry(self.enabled, ("rectangle", "point")))
        music = [entry for entry in entries if entry[1][-1] == "painted_bounds" and entry[2] == "MUSIC ON"
                 and entry[3] == "music-only-before-ok"]
        self.assertEqual(len(music), 1)
        self.assertEqual(music[0][4], VIEWPORT_SPACE)
        points = [entry for entry in entries if entry[0] == "point" and entry[1][-2] == "changed_tiles_after"]
        self.assertTrue(all(entry[4] == MAP_TILE for entry in points))
        self.assertIn([20, 68], [entry[5] for entry in points])
