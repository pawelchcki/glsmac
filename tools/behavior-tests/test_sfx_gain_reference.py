"""Check original movement audio gain and persisted SFX slider locations."""

from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/sfx-gain.json"
RECORD = UI / "observations/smacx-gog-2.0-sfx-gain.json"
PRIOR = UI / "observations/smacx-gog-2.0-individual-audio.json"


class SfxGainReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_same_native_movement_matches_the_accepted_original_across_all_settings(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], "ui.sfx_gain.v1")
        self.assertEqual(reference["movement_reference_sha256"], sha256(PRIOR.read_bytes()).hexdigest())
        known_world = read_json(PRIOR)["observations"][0]["output"]["world"]
        for output in self.outputs.values():
            self.assertEqual(output["world"], known_world)

    def test_original_movement_audibility_follows_gain_with_sfx_switch_on(self):
        results = {"default": (95, 100, "short-signal"), "lower-ok": (23, 20, "short-signal"),
                   "lower-cancel": (23, 20, "short-signal"), "minimum": (0, 0, "silence")}
        for key, (value, band, pcm) in results.items():
            with self.subTest(scenario=key):
                output = self.outputs[f"original-scout-sfx-gain-{key}"]
                phases = {point["id"]: point for point in output["trace"]}
                self.assertEqual(output["relative_peak_percent_band_start"], band)
                audio = phases["scout-move"]["virtual_output"]
                self.assertEqual(audio, {"source": "isolated-virtual-sink-monitor", "channels": 2, "format": "s16le",
                                         "sample_rate": 44100, "playback_streams": 1, "pcm": pcm})
                reopened = phases["volume-reopened"]["panel"]
                self.assertTrue(reopened["buttons"]["SFX"]["selected"])
                self.assertEqual(reopened["sliders"]["SFX"]["value"], value)

    def test_native_slider_and_painted_thumb_persist_after_ok_and_cancel(self):
        for case in self.suite["cases"]:
            with self.subTest(scenario=case["id"]):
                output = self.outputs[case["id"]]
                inputs = case["input"]
                points = {point["id"]: point for point in output["trace"]}
                self.assertEqual(list(points), inputs["checkpoints"])
                self.assertIsNone(points["volume-panel-closed"]["panel"])
                self.assertIsNone(points["scout-move"]["panel"])
                start = points["gain-open"]["panel"]["sliders"]
                edited = points["volume-before-close"]["panel"]["sliders"]
                final = points["volume-reopened"]["panel"]["sliders"]
                self.assertEqual(start["SFX"]["value"], 95)
                self.assertEqual(edited, final)
                for name in {"MAIN", "MUSIC", "VOICE"}:
                    self.assertEqual(start[name], final[name])
                slider = final["SFX"]
                self.assertEqual(slider["range"], [0, 127])
                self.assertEqual(slider["native_bounds"], [544, 482, 872, 502])
                expected = {95: [765, 483, 783, 501], 23: [614, 483, 632, 501], 0: [566, 483, 584, 501]}
                self.assertEqual(slider["painted_thumb_bounds"], expected[inputs["sfx_value"]])

    def test_painted_thumb_location_is_indexed_at_reopen(self):
        output = self.outputs["original-scout-sfx-gain-lower-cancel"]
        rows = [entry for entry in walk_geometry(output, ("rectangle",))
                if entry[1][-2:] == ("SFX", "painted_thumb_bounds") and entry[3] == "volume-reopened"]
        row, = rows
        self.assertEqual((row[4], row[5]), (VIEWPORT_SPACE, [614, 483, 632, 501]))
