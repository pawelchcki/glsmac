from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import walk_rectangles
from ui import audio_visual_locations_contract as audio
from ui.spatial import VIEWPORT_SPACE


UI = Path(__file__).with_name("ui")
OBSERVATIONS = UI / "observations"
CASES = UI / "cases/crossfire-audio-visual-viewport.json"
NATIVE_SPACE = "original-native-unqualified"


class CrossfireAudioVisualViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-audio-visual-viewport.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {phase["id"]: phase for phase in cls.output["trace"]}
        upstream, = read_json(OBSERVATIONS / "smacx-gog-2.0-audio-visual-locations.json")["observations"]
        cls.large = {point["action"]: point["panel"] for point in upstream["output"]["trace"]}

    def test_repeat_pins_original_physical_display_private_audio_and_opening_world(self):
        reference = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(reference["contract"], "ui.crossfire_audio_visual_viewport.v1")
        self.assertEqual(reference["engine_version"], "wine-11.20")
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        prior, = read_json(OBSERVATIONS / "smacx-gog-2.0-datalinks-locations.json")["observations"]
        self.assertEqual(self.output["world"], prior["output"]["world"])
        self.assertEqual(self.output["world"]["turn"], 1)
        self.assertEqual([row["id"] for row in self.output["world"]["players"]], list(range(1, 8)))

    def test_earlier_original_labels_and_controls_match_the_equivalent_small_route(self):
        for step in self.case["input"]["steps"]:
            if "reference" not in step:
                continue
            large = self.large[step["reference"]]
            panel = self.trace[step["id"]]["panel"]
            with self.subTest(checkpoint=step["id"]):
                if large is None:
                    self.assertIsNone(panel)
                    continue
                self.assertEqual(set(panel["buttons"]), set(large["buttons"]))
                self.assertEqual([row["label"] for row in panel["checkbox_list"]["rows"]], list(audio.CHECKS))
                self.assertEqual([row["checked"] for row in panel["checkbox_list"]["rows"]],
                                 [row["checked"] for row in large["checkbox_list"]["rows"]])
                for name, button in large["buttons"].items():
                    actual = panel["buttons"][name]
                    self.assertEqual(actual["label"], button.get("label", name))
                    self.assertEqual(actual["highlighted"], button["highlighted"])
                    self.assertEqual(actual["selected"], button["selected"])
                for name, slider in panel["sliders"].items():
                    self.assertEqual(slider["range"], [0, 127])
                    self.assertEqual(slider["value"], large["sliders"][name]["value"])

    def test_cancel_discards_checkbox_draft_and_ok_applies_then_restores_native_bit(self):
        open_states = {phase: point["panel"]["checkbox_list"]["rows"][-1]["checked"]
                       for phase, point in self.trace.items() if point["panel"] is not None}
        self.assertEqual(open_states, {
            "open": False, "pending-cancel": True, "reopen-canceled": False,
            "pending-apply": True, "reopen-applied": True, "pending-restore": False,
            "reopen-restored": False,
        })
        self.assertEqual([phase for phase, point in self.trace.items() if point["native_whole_unit_blinks"]],
                         ["apply", "reopen-applied", "pending-restore"])
        self.assertEqual([phase for phase, point in self.trace.items() if point["panel"] is None],
                         ["initial", "cancel", "apply", "restore", "close"])
        for phase in ("initial", "cancel", "apply", "restore", "close"):
            self.assertEqual(list(self.trace[phase]["map_controls"]), ["menu", "turn_complete"])
        base_rows = self.trace["open"]["panel"]["checkbox_list"]["rows"]
        for phase in open_states:
            rows = self.trace[phase]["panel"]["checkbox_list"]["rows"]
            self.assertEqual(rows[:-1], base_rows[:-1])
            self.assertEqual(rows[-1]["label_glyphs"], base_rows[-1]["label_glyphs"])

    def test_native_window_and_kept_geometry_describe_two_real_layout_groups(self):
        def moved(box, dx, dy):
            return [box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy]

        big = self.large["open"]
        small = self.trace["open"]["panel"]
        origin = small["native_window_bounds"]
        self.assertEqual(origin, [50, 0, 828, 390])
        self.assertEqual(origin, moved(big["native_window_bounds"], -112, -150))
        self.assertEqual(small["checkbox_list"]["native_bounds"], [306, 10, 763, 211])
        self.assertEqual(small["painted_edges"]["top_frame"], [66, 0, 778, 6])
        for name, item in small["buttons"].items():
            dy = -150 if name in (*audio.TABS, "GAMMA CORRECTION") else -200
            self.assertEqual(item["painted_bounds"], moved(big["buttons"][name]["painted_bounds"], -112, dy))
        for name, item in small["sliders"].items():
            self.assertEqual(item["native_bounds"], moved(big["sliders"][name]["native_bounds"], -112, -200))
            self.assertEqual(item["painted_thumb_bounds"],
                             moved(big["sliders"][name]["painted_thumb_bounds"], -112, -200))
        last = small["checkbox_list"]["rows"][-1]
        self.assertEqual(last["label_glyphs"], [328, 184, 429, 195])
        self.assertEqual(big["checkbox_list"]["rows"][-1]["label_glyphs"], [441, 335, 562, 347])

    def test_index_distinguishes_device_clipped_native_frame_from_visible_elements(self):
        rectangles = list(walk_rectangles(self.output))
        native = [row for row in rectangles if row[3] == NATIVE_SPACE]
        visible = [row for row in rectangles if row[3] == VIEWPORT_SPACE]
        self.assertEqual(len(rectangles), len(native) + len(visible))
        self.assertEqual(len(native), 224)
        self.assertEqual(len(visible), 444)
        self.assertTrue(all(0 <= left < right <= 800 and 0 <= top < bottom <= 600
                            for _, _, _, _, (left, top, right, bottom) in visible))
        open_panel = self.trace["open"]["panel"]
        self.assertEqual(open_panel["painted_edges"]["volume_frame"], [306, 237, 763, 329])
        music = open_panel["sliders"]["MUSIC"]
        self.assertEqual(music["arrows"]["left"]["native_bounds"], [432, 304, 452, 324])
        self.assertEqual(music["arrows"]["right"]["native_bounds"], [740, 304, 760, 324])
        self.assertEqual(music["arrows"]["left"]["painted_bounds"], [436, 306, 450, 322])
        self.assertEqual(music["arrows"]["right"]["painted_bounds"], [742, 306, 756, 322])
        self.assertEqual(music["track_bounds"], [452, 304, 740, 324])
