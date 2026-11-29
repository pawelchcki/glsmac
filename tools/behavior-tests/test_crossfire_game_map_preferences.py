from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from original_locations import NATIVE, walk_rectangles
from ui import audio_visual_locations_contract as preferences
from ui.spatial import VIEWPORT_SPACE


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/crossfire-game-map-preferences.json"
OBSERVATIONS = UI / "observations"
GAME = "PREFERENCES"
MAP = "MAP PREFERENCES"
PAUSE = "PAUSE AT END OF TURN."
NAMES = "SHOW BASE NAMES."
GAME_CONTROLS = [
    "TUTORIAL MESSAGES.", "DESIGN UNITS AUTOMATICALLY.", "AUTO-PRUNE OBSOLETE UNITS (RECOMMENDED).",
    "MOUSE AT EDGE SCROLLS VIEW.", "AUTOSAVE EACH TURN.", PAUSE,
    "MOVE ENEMY/NEUTRAL PIECES QUICKLY.", "MOVE ALLIED PIECES QUICKLY.",
]


class CrossfireGameMapPreferencesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.record = read_json(OBSERVATIONS / "smacx-gog-2.0-crossfire-game-map-preferences.json")
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.trace = {step["id"]: step for step in cls.output["trace"]}

    def test_two_pinned_original_runs_and_full_starting_world(self):
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["engine_version"], "wine-11.20")
        self.assertEqual(ref["contract"], "ui.crossfire_game_map_preferences.v1")
        self.assertEqual(self.output["desktop"], {"current": [800, 600], "maximum": [800, 600]})
        self.assertEqual((self.output["space"], self.output["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.output["audio_route"], "private-null-sink")
        base, = read_json(OBSERVATIONS / "smacx-gog-2.0-datalinks-locations.json")["observations"]
        self.assertEqual(self.output["world"], base["output"]["world"])
        self.assertEqual([w["id"] for w in self.output["world"]["players"]], list(range(1, 8)))
        self.assertEqual(list(self.trace), [step["id"] for step in self.case["input"]["steps"]])

    def test_draft_checkbox_survives_tab_switch_and_cancel_discards_both(self):
        for phase, option, expected in (
            ("game-open", PAUSE, False), ("game-draft", PAUSE, True),
            ("map-open", NAMES, True), ("map-draft", NAMES, False), ("game-draft-revisited", PAUSE, True),
            ("game-reopen-canceled", PAUSE, False), ("map-canceled", NAMES, True),
        ):
            with self.subTest(checkpoint=phase):
                self.assertIs(self.checkbox(phase, option)["checked"], expected)
                self.assertEqual(self.trace[phase]["committed"], {"pause_at_end": False, "show_base_names": True})
        self.assertIsNone(self.trace["cancel"]["panel"])
        self.assertEqual(self.trace["cancel"]["map"], self.trace["initial"]["map"])

    def test_ok_commits_both_tabs_then_restores_both_bits(self):
        enabled = ["apply", "game-reopen-applied", "game-restore-draft", "map-applied", "map-restore-draft"]
        for phase, step in self.trace.items():
            with self.subTest(checkpoint=phase):
                self.assertEqual(step["committed"], {"pause_at_end": phase in enabled,
                                                     "show_base_names": phase not in enabled})
        for phase, option, expected in (
            ("game-reopen-applied", PAUSE, True), ("game-restore-draft", PAUSE, False),
            ("map-applied", NAMES, False), ("map-restore-draft", NAMES, True),
            ("game-reopen-restored", PAUSE, False), ("map-restored", NAMES, True),
        ):
            self.assertIs(self.checkbox(phase, option)["checked"], expected)
        labels = {
            "base_label": {"label": "GAIA'S LANDING", "bounds": [392, 235, 473, 246]},
            "production_label": {"label": "(GOV: FORMERS)", "bounds": [393, 249, 473, 260]},
        }
        for identity, label in labels.items():
            self.assertIsNone(self.trace["apply"]["map"][identity])
            for phase in ("initial", "cancel", "restore", "close"):
                self.assertEqual(self.trace[phase]["map"][identity], label)
        self.assertEqual(self.trace["apply"]["map"]["controls"], self.trace["initial"]["map"]["controls"])

    def test_every_visible_game_and_map_control_is_measured_and_native_tab_agrees(self):
        old, = read_json(OBSERVATIONS / "smac-gog-classic-map-preferences.json")["observations"]
        map_options = next(phase["locations"]["rows"] for phase in old["output"]["trace"]
                           if phase["action"]["id"] == "map-options")
        expected_rows = {GAME: GAME_CONTROLS, MAP: [row["label"] for row in map_options]}
        initial_rows = {GAME: self.trace["game-open"]["panel"]["rows"], MAP: self.trace["map-open"]["panel"]["rows"]}
        for phase in self.trace.values():
            panel = phase["panel"]
            if panel is None:
                continue
            with self.subTest(checkpoint=phase["id"]):
                name = panel["active_tab"]
                self.assertEqual([row["label"] for row in panel["rows"]], expected_rows[name])
                edited = PAUSE if name == GAME else NAMES
                for row, initial in zip(panel["rows"], initial_rows[name], strict=True):
                    if row["label"] != edited:
                        self.assertEqual(row, initial)
                    else:
                        self.assertEqual(row["label_glyphs"], initial["label_glyphs"])
                self.assertEqual(panel["native_window_bounds"], [50, 0, 828, 390])
                self.assertEqual(panel["native_checkbox_bounds"], [306, 10, 763, 386])
                self.assertEqual(panel["checkbox_list_id"], "basic-checkbox-list" if name == GAME else "map-checkbox-list")
                self.assertEqual(set(panel["buttons"]), set(preferences.TABS + preferences.ACTIONS))
                self.assertEqual([label for label, button in panel["buttons"].items() if button["selected"]], [name])
                self.assertEqual([label for label, button in panel["buttons"].items() if button["highlighted"]], [name])
                for button in panel["buttons"].values():
                    self.assertEqual(button["painted_bounds"], button["native_bounds"])

    def test_index_preserves_physical_viewport_and_native_rectangles_separately(self):
        rectangles = list(walk_rectangles(self.output))
        self.assertEqual(len(rectangles), 802)
        native = [row for row in rectangles if row[3] == NATIVE]
        visible = [row for row in rectangles if row[3] == VIEWPORT_SPACE]
        self.assertEqual(len(native), 192)
        self.assertEqual(len(visible), 610)
        self.assertTrue(all(0 <= x1 < x2 <= 800 and 0 <= y1 < y2 <= 600 for _, _, _, _, (x1, y1, x2, y2) in visible))
        self.assertEqual(self.trace["game-open"]["panel"]["buttons"][GAME]["painted_bounds"], [83, 10, 297, 30])
        self.assertEqual(self.trace["map-open"]["panel"]["buttons"][MAP]["painted_bounds"], [83, 120, 297, 140])

    def checkbox(self, phase, label):
        matches = [row for row in self.trace[phase]["panel"]["rows"] if row["label"] == label]
        self.assertEqual(len(matches), 1)
        return matches[0]
