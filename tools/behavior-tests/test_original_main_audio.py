"""Verify original Main audio control locations and repeat-backed PCM results."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256


UI = Path(__file__).with_name("ui")


def evidence(name):
    suite = read_json(UI / "cases" / f"{name}.json")
    record = read_json(UI / "observations" / f"smacx-gog-2.0-{name}.json")
    output, = validate_observations(record, suite).values()
    return record, output


class OriginalMainAudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.output = evidence("original-main-audio")
        cls.trace = cls.output["trace"]

    def test_independent_original_repeats_keep_the_seeded_world(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["kind"], "original-executable")
        self.assertEqual(self.record["reference"]["contract"], "ui.original_main_audio.v1")
        self.assertEqual(self.record["reference"]["executable_sha256"], EXECUTABLE_SHA256)
        _, other = evidence("first-city-hurry")
        self.assertEqual(self.output["world"], other["initial_world"])
        self.assertEqual((self.output["space"], self.output["size"]), ("viewport-pixels-top-left", [1024, 768]))

    def test_virtual_sink_silences_immediately_and_restores_before_apply(self):
        self.assertEqual([point["id"] for point in self.trace], [
            "map-original", "open-preferences", "main-off", "apply-off", "reopen-off", "main-on", "apply-on",
        ])
        self.assertEqual([point["virtual_output"]["pcm"] for point in self.trace], [
            "signal", "signal", "silence", "silence", "silence", "signal", "signal",
        ])
        for point in self.trace:
            sample = point["virtual_output"]
            self.assertEqual(sample, {"source": "isolated-virtual-sink-monitor", "sample_rate": 44100,
                                      "channels": 2, "format": "s16le", "pcm": sample["pcm"],
                                      "playback_streams": int(sample["pcm"] == "signal")})

    def test_native_selection_and_painted_labels_for_every_volume_toggle(self):
        panel = [point["panel_controls"] for point in self.trace]
        for index in (0, 3, 6):
            self.assertIsNone(panel[index])
        native = {
            "MAIN": [421, 440, 541, 460], "VOICE": [421, 462, 541, 482],
            "SFX": [421, 484, 541, 504], "MUSIC": [421, 506, 541, 526],
        }
        self.assertEqual(set(panel[1]), {*native, "OK"})
        for index in (1, 2, 4, 5):
            on = index in (1, 5)
            for name, rectangle in native.items():
                button = panel[index][name]
                self.assertEqual(button["native_bounds"], rectangle)
                self.assertEqual(button["label"], f"{name} {'ON' if on else 'OFF'}")
                self.assertEqual(button["selected"], on)
                x0, y0, x1, y1 = button["painted_bounds"]
                self.assertTrue(rectangle[0] <= x0 < x1 <= rectangle[2])
                self.assertTrue(rectangle[1] <= y0 < y1 <= rectangle[3])
            self.assertEqual(panel[index]["OK"]["native_bounds"], [195, 487, 409, 507])
