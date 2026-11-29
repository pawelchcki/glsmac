"""Verify original Classic same-file overwrite decisions and persisted actor locations."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CASE = "classic-conquer-rover-save-overwrite"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicSaveOverwriteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-save-overwrite.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-save-overwrite.json")
        cls.output = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def paint(self, identity):
        return self.points[identity]["locations"]

    def world(self, identity):
        return self.points[identity]["world"]

    def assert_click(self, identity, bounds):
        x, y = self.steps[identity]["actions"][0]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_repeat_inputs_bind_both_accepted_prefixes_and_original_runtime(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 25)
        self.assertEqual([(row["id"], row["view"]) for row in self.trace],
                         [(row["id"], row["view"]) for row in self.steps.values()])
        for kind, prior, count in (
            ("launch", "classic-conquer-capture", 7),
            ("first_save", "classic-conquer-save-resume", 5),
        ):
            prefix = self.output[kind]
            path = UI / f"observations/smac-gog-{prior}.json"
            self.assertEqual(prefix["observation_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(prefix["checkpoints"], count)
            prior_suite = read_json(UI / f"cases/{prior}.json")
            traced = validate_observations(read_json(path), prior_suite)[prefix["case"]]["trace"]
            if kind == "launch":
                self.assertEqual(traced[count - 1]["id"], "stock-world")
            else:
                comparable = [{key: value for key, value in point.items() if key != "disk"}
                              for point in self.trace[:count]]
                self.assertEqual(comparable, traced[:count])

    def test_save_selection_persists_when_warning_is_cancelled(self):
        selector = self.paint("initial-save-selected")
        self.assertEqual(selector, self.paint("overwrite-cancelled"))
        self.assertEqual(selector, self.paint("replacement-save-selected"))
        self.assertEqual(selector["frame"], [354, 154, 670, 546])
        self.assertEqual([row["label"] for row in selector["entries"]], ["..", "AUTO", "TRACE.SAV"])
        self.assertEqual([row["selected"] for row in selector["entries"]], [False, False, True])
        self.assertEqual(selector["entries"][2]["bounds"], [359, 230, 664, 246])
        self.assertEqual(selector["filename"]["text"], "TRACE.SAV")
        self.assertTrue(selector["filename"]["selected"])
        self.assertEqual(selector["filename"]["selection_bounds"], [366, 479, 434, 493])
        self.assert_click("overwrite-warning", selector["ok"]["bounds"])
        self.assert_click("overwrite-warning-reopened", selector["ok"]["bounds"])
        self.assert_click("overwrite-declined", selector["cancel"]["bounds"])

    def test_real_warning_measures_controls_and_tab_leaves_their_paint_unchanged(self):
        warning = self.paint("overwrite-warning")
        self.assertEqual(warning, self.paint("warning-after-tab"))
        self.assertEqual(warning, self.paint("overwrite-warning-reopened"))
        self.assertEqual(self.steps["warning-after-tab"]["actions"], ["Tab"])
        self.assertEqual(warning["frame"], [261, 255, 763, 546])
        self.assertEqual(warning["title"]["label"], "WARNING")
        self.assertEqual(warning["prompt"], {"label": "TRACE.SAV ALREADY EXISTS. OVERWRITE?",
                                             "bounds": [375, 293, 647, 308]})
        self.assertEqual(warning["buttons"]["ok"]["bounds"], [271, 322, 508, 342])
        self.assertEqual(warning["buttons"]["cancel"]["bounds"], [514, 322, 751, 342])
        for label, button in warning["buttons"].items():
            self.assertEqual(button["glyph"]["label"], label.upper())
            self.assertFalse(button["selected"])
        self.assertEqual(warning["background_save"]["visible_entries"], self.paint("initial-save-selected")["entries"])
        self.assert_click("overwrite-cancelled", warning["buttons"]["cancel"]["bounds"])
        self.assert_click("overwrite-replaced", warning["buttons"]["ok"]["bounds"])

    def test_cancel_preserves_save_then_ok_writes_replacement_for_a_second_fresh_load(self):
        self.assertEqual(self.output["save"], {"filename": "TRACE.SAV", "fresh_process_loads": 2,
                                               "confirmed_quit_statuses": [1, 1]})
        started, replaced = False, False
        for row in self.trace:
            started |= row["id"] == "game-saved"
            replaced |= row["id"] == "overwrite-replaced"
            self.assertEqual(row.get("disk"), "replacement" if replaced else "initial" if started else None)
        self.assertEqual([identity for identity, step in self.steps.items() if step.get("write")],
                         ["game-saved", "overwrite-replaced"])
        first_load = self.paint("declined-load-selector")
        self.assertEqual(first_load, self.paint("replacement-load-selector"))
        self.assertEqual([row["label"] for row in first_load["rows"] if row["selected"]], ["TRACE.SAV"])
        self.assertEqual(first_load["filename_field"]["text"], "TRACE.SAV")
        for branch, result in (("decline", "declined-save-loaded"), ("replacement", "replaced-save-loaded")):
            title = f"fresh-title-after-{branch}"
            quit_yes = f"quit-{branch}-yes"
            self.assertTrue(self.steps[title]["restart"])
            self.assertNotIn("world", self.points[title])
            self.assertEqual([row["label"] for row in self.paint(title)["buttons"] if row["selected"]], ["START GAME"])
            self.assertEqual([row["selected"] for row in self.paint(quit_yes)["choices"]], [False, True])
            self.assert_click(title, self.paint(quit_yes)["ok"]["bounds"])
            self.assert_click(result, first_load["ok"]["bounds"])

    def test_two_fresh_loads_restore_distinct_rover_tiles_and_hud_selection(self):
        first_save = self.world("game-saved")
        replacement = self.world("overwrite-replaced")
        self.assertEqual(self.world("declined-save-loaded"), first_save)
        self.assertEqual(self.world("replaced-save-loaded"), replacement)
        self.assertEqual(self.world("overwrite-declined"), replacement)
        self.assertEqual(self.world("replacement-rover-move"), replacement)
        for identity, x, moves, selected, coordinates in (
            ("declined-save-loaded", 28, 3, "UNITY ROVER", [28, 22]),
            ("replaced-save-loaded", 26, 9, "SCOUT PATROL", [25, 23]),
        ):
            world, paint = self.world(identity), self.paint(identity)
            rover = world["units"][2]
            self.assertEqual((rover["x"], rover["y"], rover["moves_spent"], rover["prototype_name"]),
                             (x, 22, moves, "Unity Rover"))
            self.assertEqual(paint["unit"]["label"], selected)
            self.assertEqual(paint["tile"]["coordinates"], coordinates)
            self.assertEqual(paint["campaign"]["energy"]["amount"], 91)
            self.assertEqual(paint["campaign"]["year"]["label"], "MISSION YEAR 2169")
            self.assertEqual(paint["base_marker"]["caption"]["label"], "BUNKER 118")
        before, after = (self.paint(identity)["base_marker"]["caption"]["bounds"]
                         for identity in ("declined-save-loaded", "replaced-save-loaded"))
        self.assertEqual([second - first for first, second in zip(before, after, strict=True)], [144, -24, 144, -24])

    def test_every_playable_and_native_actor_remains_accounted_for(self):
        starting = self.output["starting_world"]
        self.assertEqual((len(starting["bases"]), len(starting["units"])), (6, 9))
        for point in self.trace:
            if "world" not in point:
                continue
            world = point["world"]
            self.assertEqual(world["map_dimensions"], [48, 48])
            for key in ("bases", "players", "native_unit_slots", "focus_tiles"):
                self.assertEqual(world[key], starting[key])
            self.assertEqual(world["units"][:2] + world["units"][3:], starting["units"][:2] + starting["units"][3:])
            self.assertEqual([row["slot"] for row in world["players"]], list(range(1, 8)))
            for kind, slots in (("bases", "base_slots"), ("units", "unit_slots")):
                covered = [slot for row in world["players"] for slot in row[slots]]
                if kind == "units":
                    covered.extend(world["native_unit_slots"])
                self.assertEqual(sorted(covered), list(range(len(world[kind]))))
                for actor in world[kind]:
                    x, y = actor["x"], actor["y"]
                    self.assertEqual((x + y) % 2, 0)
                    self.assertEqual(actor["tile_offset_bytes"], (24 * y + x // 2) * 44)


if __name__ == "__main__":
    unittest.main()
