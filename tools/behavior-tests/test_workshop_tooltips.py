"""Validate original Workshop tooltips and bounded Cancel hover sound without assets."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).resolve().parent / "ui"
PACK = "design-workshop-tooltips"
ACTIONS = {
    "apply": ("APPLY: APPLY CHANGES BUT DO NOT EXIT SCREEN.", [169, 475, 422, 489]),
    "retire": ("RETIRE: RETIRE THIS UNIT: DISBAND ALL UNITS OF THIS TYPE.", [583, 475, 871, 489]),
    "done": ("ACCEPT THIS UNIT DESIGN", [231, 501, 359, 515]),
    "rename": ("RENAME THIS UNIT TYPE", [341, 501, 465, 515]),
    "obsolete": ("MARK THIS UNIT DESIGN AS OBSOLETE: IT WILL NO LONGER SHOW UP ON LISTS.", [418, 487, 605, 515]),
    "upgrade": ("UPGRADE ALL UNITS OF THIS TYPE TO ANOTHER UNIT DESIGN YOU HAVE CREATED.", [514, 487, 725, 515]),
    "cancel": ("CANCEL UNIT DESIGN", [673, 501, 781, 515]),
}
PRESET_ADVICE = "PRESETS: CLICK THESE BUTTONS FOR ADVICE ON HOW TO DESIGN A PARTICULAR TYPE OF UNIT."


class WorkshopTooltipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = read_json(UI / "cases" / f"{PACK}.json")
        cls.record = read_json(UI / "observations" / f"smacx-gog-2.0-{PACK}.json")
        cls.case, = cases["cases"]
        cls.output, = validate_observations(cls.record, cases).values()
        cls.trace = {row["id"]: row for row in cls.output["trace"]}
        cls.controls = {row["id"]: row for row in cls.output["initial_locations"]["elements"]}

    def elements(self, action):
        return {row["id"]: row for row in self.trace[action]["locations"]["elements"]}

    def test_repeats_and_unchanged_guarded_stock_fixture(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        self.assertEqual([row["id"] for row in self.output["world"]["players"]], list(range(1, 8)))
        self.assertEqual(self.output["world"]["turn"], 1)
        self.assertEqual(self.output["draft"]["slot"], 64)
        self.assertEqual(self.output["draft"]["weapon_id"], 0)
        self.assertFalse(any(row["slot"] == 64 for row in self.output["prototype_table"]))
        self.assertEqual(self.output["queue"], {"current": 1, "waiting": []})

    def test_seven_unique_tooltips_measure_line_frames_and_hover_focus(self):
        for identity, (label, bounds) in ACTIONS.items():
            with self.subTest(target=identity):
                row = self.trace[f"hover-{identity}"]
                self.assertIsNone(row["absence"])
                elements = self.elements(f"hover-{identity}")
                tip = elements["tooltip"]
                self.assertEqual((tip["label"], tip["bounds"], tip["target"]), (label, bounds, identity))
                self.assertTrue(elements["hover-highlight"]["selected"])
                lines = 2 if identity in ("obsolete", "upgrade") else 1
                self.assertEqual(len([v for v in elements if v.startswith("tooltip-line-")]), lines)
        self.assertIn("apply", self.elements("hover-done")["tooltip"]["overlaps"])
        self.assertIn("retire", self.elements("hover-cancel")["tooltip"]["overlaps"])

    def test_fourteen_preset_tips_share_advice_and_right_column_touches_viewport_edge(self):
        for row in range(7):
            for col in range(2):
                identity = f"preset-{row}-{col}"
                with self.subTest(target=identity):
                    elements = self.elements(f"hover-{identity}")
                    tip = elements["tooltip"]
                    left, right = (720, 964) if col == 0 else (780, 1024)
                    top = 570 + row * 23
                    self.assertEqual((tip["label"], tip["bounds"]),
                                     (PRESET_ADVICE, [left, top, right, top + 28]))
                    self.assertIn("tooltip-line-2", elements)

    def test_passive_hover_absence_uses_declared_multi_frame_sampling(self):
        fixture = self.case["input"]
        self.assertEqual(fixture["settling_samples"], {"count": 8, "initial_wait_ms": 200, "between_samples_ms": 250})
        passive = ("chassis", "weapon-slot", "armor", "reactor", "ability-1", "ability-2",
                   *(f"roster-{i}" for i in range(10)), "roster-scroll-left", "roster-scroll-right", "draft-name")
        for identity in passive:
            with self.subTest(target=identity):
                phase = f"hover-{identity}"
                self.assertNotIn("tooltip", self.elements(phase))
                self.assertEqual(self.trace[phase]["absence"], {"samples": 8, "stable_marker": "Design Workshop caption"})

    def test_pointer_move_replaces_or_dismisses_tooltip_and_close_clears_it(self):
        self.assertEqual(self.elements("hover-cancel-offset")["tooltip"]["label"], "CANCEL UNIT DESIGN")
        self.assertEqual(self.trace["hover-cancel-offset"]["pointer"], [745, 528])
        self.assertEqual(self.elements("hover-cancel-offset")["tooltip"]["bounds"], ACTIONS["cancel"][1])
        self.assertEqual(self.elements("move-from-cancel-to-done")["tooltip"]["label"], "ACCEPT THIS UNIT DESIGN")
        for phase in ("neutral", "leave-done", "leave-cancel-audio", "reopen-neutral"):
            self.assertEqual(self.trace[phase]["pointer"], [10, 10])
            self.assertEqual(self.trace[phase]["absence"]["samples"], 8)
        self.assertEqual(self.elements("hover-cancel-before-close")["tooltip"]["bounds"], ACTIONS["cancel"][1])
        self.assertEqual(self.output["closed"]["screen"], "map")
        self.assertIsNone(self.output["closed"]["tooltip"])

    def test_isolated_audio_has_signal_only_during_measured_cancel_hover_entry(self):
        controls = {row["id"]: row["selected"] for row in self.output["audio_controls"]["elements"]}
        self.assertEqual(controls, {"main": True, "sfx": True, "voice": False, "music": False})
        audio = self.output["audio"]
        self.assertEqual([row["id"] for row in audio], ["neutral", "enter-cancel", "leave-cancel"])
        self.assertEqual([row["classified_pcm"] for row in audio], ["silence", "signal", "silence"])
        self.assertEqual([row["playback_streams"] for row in audio], [1, 1, 1])
        self.assertEqual(audio[1]["pointer_after"], self.trace["hover-cancel-audio"]["pointer"])
        self.assertEqual(audio[2]["pointer_after"], self.trace["leave-cancel-audio"]["pointer"])
        self.assertEqual(self.case["input"]["audio"]["window_ms"], 2650)
        reference = self.record["reference"]
        self.assertEqual((reference["audio_sample_rate"], reference["audio_channels"], reference["audio_format"]),
                         (44100, 2, "s16le"))

    def test_hit_targets_and_measured_elements_use_viewport_coordinates(self):
        for name, point in self.trace.items():
            with self.subTest(checkpoint=name):
                if point["target"]:
                    left, top, right, bottom = self.controls[point["target"]]["bounds"]
                    x, y = point["pointer"]
                    self.assertTrue(left <= x < right and top <= y < bottom)
                locations = point["locations"]
                self.assertEqual((locations["space"], locations["size"]), ("viewport-pixels-top-left", [1024, 768]))
                elements = self.elements(name)
                self.assertEqual(len(elements), len(locations["elements"]))
                for row in elements.values():
                    left, top, right, bottom = row["bounds"]
                    self.assertTrue(0 <= left < right <= 1024 and 0 <= top < bottom <= 768)
                    if row["parent"]:
                        self.assertIn(row["parent"], elements)


if __name__ == "__main__":
    unittest.main()
