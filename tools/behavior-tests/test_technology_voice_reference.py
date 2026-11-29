"""Check original Voice activation alongside technology progress and dialog geometry."""

from hashlib import sha256
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/technology-voice.json"
RECORD = UI / "observations/smacx-gog-2.0-technology-voice.json"
PRIOR = UI / "observations/smacx-gog-2.0-design-workshop-research-auto-design.json"


class TechnologyVoiceReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(CASES)
        cls.record = read_json(RECORD)
        outputs = validate_observations(cls.record, cls.suite)
        cls.enabled, cls.muted = (outputs[case["id"]] for case in cls.suite["cases"])
        cls.points = [{point["id"]: point for point in output["trace"]} for output in (cls.enabled, cls.muted)]

    def test_paired_originals_match_the_prior_research_observation(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["kind"], "original-executable")
        self.assertEqual(reference["contract"], "ui.technology_voice.v1")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(reference["research_reference_sha256"], sha256(PRIOR.read_bytes()).hexdigest())
        prior = {point["action"]: point for point in read_json(PRIOR)["observations"][0]["output"]["trace"]}
        for case, output in zip(self.suite["cases"], (self.enabled, self.muted), strict=True):
            self.assertEqual([point["id"] for point in output["trace"]], case["input"]["checkpoints"])
            for point in output["trace"]:
                if "locations" not in point:
                    continue
                name = "end-turn-to-4" if point["id"] == "ready-for-breakthrough" else point["id"]
                self.assertEqual(point["original_world"], prior[name]["world"])
                self.assertEqual(point["locations"], prior[name]["locations"])

    def test_only_voice_varies_during_the_original_audio_comparison(self):
        voice_on, voice_off = self.points
        for points in self.points:
            controls = points["sfx-off"]["panel"]["buttons"]
            self.assertEqual({key for key in ("MAIN", "MUSIC", "VOICE", "SFX") if controls[key]["selected"]},
                             {"MAIN", "VOICE"})
            self.assertIsNone(points["apply-audio"]["panel"])
        self.assertEqual(voice_on["sfx-off"]["panel"]["buttons"]["VOICE"]["label"], "VOICE ON")
        self.assertEqual(voice_off["voice-off"]["panel"]["buttons"]["VOICE"]["label"], "VOICE OFF")
        self.assertEqual(voice_on["sfx-off"]["panel"]["buttons"]["VOICE"]["native_bounds"],
                         voice_off["voice-off"]["panel"]["buttons"]["VOICE"]["native_bounds"])

    def test_breakthrough_and_next_dialog_output_follow_voice_setting(self):
        measured = {
            "ready-for-breakthrough": "silence",
            "physics-breakthrough": "signal",
            "next-goals": "signal",
            "choose-mobility": "silence",
            "monument-gallery": "silence",
        }
        for enabled, points in zip((True, False), self.points, strict=True):
            self.assertEqual({name for name, point in points.items() if point["virtual_output"]}, set(measured))
            for phase, output in measured.items():
                with self.subTest(enabled=enabled, phase=phase):
                    self.assertEqual(points[phase]["virtual_output"], {
                        "source": "isolated-virtual-sink-monitor", "channels": 2, "format": "s16le",
                        "sample_rate": 44100, "original_playback_streams": 1, "pcm": output if enabled else "silence",
                    })

    def test_original_technology_arrives_and_its_element_is_indexed(self):
        points = self.points[0]
        ready = points["ready-for-breakthrough"]["original_world"]
        after = points["physics-breakthrough"]["original_world"]
        gaia = after["players"][0]
        self.assertEqual((ready["turn"], after["turn"]), (4, 5))
        self.assertEqual(ready["players"][0]["owned_tech_ids"], [6])
        self.assertEqual(gaia["owned_tech_ids"], [3, 6])
        self.assertEqual(points["choose-mobility"]["original_world"]["players"][0]["research_target"], 5)
        positions = [item for item in walk_geometry(self.enabled, ("rectangle",))
                     if item[2] == "APPLIED PHYSICS" and item[3] == "physics-breakthrough"]
        self.assertGreaterEqual(len(positions), 2)
        self.assertTrue(all(item[4] == VIEWPORT_SPACE for item in positions))
