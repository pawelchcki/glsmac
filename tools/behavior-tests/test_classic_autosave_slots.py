"""Verify original Classic newest-first autosave rotation and independently loaded states."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CASE = "classic-explore-consecutive-autosave-slots"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
FILES = [f"Alpha Centauri Autosave {slot}.SAV" for slot in (1, 2)]


class ClassicAutosaveSlotsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-autosave-slots.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-autosave-slots.json")
        cls.output = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def paint(self, identity):
        return self.points[identity]["locations"]

    def world(self, identity):
        return self.points[identity]["world"]

    def assert_click(self, identity, bounds):
        step = self.steps[identity]["actions"][0]
        x, y = step["double"] if isinstance(step, dict) else step
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_exact_pair_binds_original_and_frozen_prior_autosave_prefix(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 26)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        launcher = self.output["launch"]
        path = UI / "observations/smac-gog-classic-stock-scenario.json"
        self.assertEqual(launcher["observation_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(launcher["checkpoints"], 17)
        first_save = self.output["first_save"]
        path = UI / "observations/smac-gog-classic-autosave.json"
        old_cases = read_json(UI / "cases/classic-autosave.json")
        old = validate_observations(read_json(path), old_cases)[first_save["case"]]
        self.assertEqual(first_save["observation_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(first_save["checkpoints"], 7)
        recorded_prefix = [{key: value for key, value in point.items() if key != "slot_years"} for point in self.trace[:7]]
        self.assertEqual(recorded_prefix, old["trace"][:7])

    def test_confirmed_enabled_turns_rotate_first_bytes_into_slot_two(self):
        self.assertEqual(self.output["autosaves"], {"filenames": FILES, "fresh_loads": 2, "older_bytes_retained": True,
                                                    "confirmed_quit_statuses": [1, 1]})
        self.assertTrue(self.paint("settings-reopened")["rows"][4]["checked"])
        self.assert_click("settings-closed-after-first-write", self.paint("settings-reopened")["controls"]["CANCEL"]["painted_bounds"])
        expected = [None, None]
        for point in self.trace:
            step = self.steps[point["id"]]
            if "writes_year" in step:
                expected = [step["writes_year"], expected[0]]
            self.assertEqual(point["slot_years"], expected)
            self.assertEqual(point["saved_paths"], [f"auto/{name}" for name, year in zip(FILES, expected, strict=True) if year])
        self.assertEqual(expected, [2114, 2113])
        seed = self.case["input"]["turn_seed"]
        for before, warning_id, confirmation_id, outcome in (
            ("settings-closed", "enabled-turn-warning", "enabled-turn-confirmation", "auto-written"),
            ("settings-closed-after-first-write", "second-turn-warning", "second-turn-confirmation",
             "second-autosave-written"),
        ):
            self.assert_click(warning_id, self.paint(before)["turn_complete"])
            warning, confirmed = self.paint(warning_id), self.paint(confirmation_id)
            self.assertEqual([row["selected"] for row in warning["choices"]], [True, False])
            self.assertEqual([row["selected"] for row in confirmed["choices"]], [False, True])
            self.assert_click(confirmation_id, warning["choices"][1]["bounds"])
            self.assert_click(outcome, confirmed["ok"]["bounds"])
            self.assertEqual(self.points[outcome]["seed_readback"], {"crt": seed, "game": seed})

    def test_fresh_directory_defaults_to_newest_and_older_row_updates_filename(self):
        newest, older = (self.paint(key) for key in ("newest-slot-default", "older-slot-selected"))
        self.assertEqual(newest, self.paint("older-load-folder-default"))
        self.assertEqual(newest["frame"], [361, 160, 681, 541])
        for index, view in enumerate((newest, older), 1):
            self.assertEqual([row["label"] for row in view["rows"]], ["..", *FILES])
            self.assertEqual([row["label"] for row in view["rows"] if row["selected"]], [FILES[index - 1]])
            self.assertEqual(view["filename_field"]["text"], FILES[index - 1])
            self.assertEqual(view["filename_field"]["selection"], [375, 488, 548, 501])
            self.assertTrue(view["filename_field"]["selected"])
        self.assertEqual(newest["rows"][1]["bounds"], [368, 217, 673, 233])
        self.assertEqual(older["rows"][2]["bounds"], [368, 239, 673, 255])
        self.assert_click("older-slot-selected", newest["rows"][2]["bounds"])
        self.assert_click("newest-slot-loaded-tutorial", newest["ok"]["bounds"])
        self.assert_click("older-slot-loaded", older["ok"]["bounds"])
        for phase, selection in (("newest", "newest-slot-default"), ("older", "older-load-folder-default")):
            title = self.paint(f"fresh-title-{phase}-load")
            self.assertTrue(self.steps[f"fresh-title-{phase}-load"]["restart"])
            self.assertEqual([row["label"] for row in title["buttons"] if row["selected"]], ["START GAME"])
            root = self.paint(f"{phase}-load-parent-folder")
            self.assertEqual([row["label"] for row in root["rows"] if row["selected"]], [".."])
            self.assert_click(selection, root["rows"][1]["bounds"])

    def test_newest_load_reopens_tutorial_with_recentered_map_pointer(self):
        write, loaded = (self.paint(key) for key in ("second-autosave-written", "newest-slot-loaded-tutorial"))
        self.assertIn("production_notice", write)
        self.assertFalse(loaded["production_notice_visible"])
        self.assertEqual(write["tutorial"]["topic"], "Mind Worms")
        for key in ("topic", "text_frame", "line_bounds", "close"):
            self.assertEqual(write["tutorial"][key], loaded["tutorial"][key])
        self.assertEqual(write["tutorial"]["map_pointer_bounds"], [354, 260, 529, 650])
        self.assertEqual(loaded["tutorial"]["map_pointer_bounds"], [354, 356, 529, 650])
        self.assert_click("second-turn-tutorial-closed", write["tutorial"]["close"]["bounds"])
        self.assert_click("newest-slot-loaded", loaded["tutorial"]["close"]["bounds"])
        self.assertEqual(self.world("newest-slot-loaded-tutorial"), self.world("newest-slot-loaded"))

    def test_fresh_loads_bind_actual_dates_city_stock_and_birth_to_the_two_files(self):
        newest, older = self.world("newest-slot-loaded"), self.world("older-slot-loaded")
        self.assertEqual(older, self.world("auto-written"))
        self.assertEqual(newest, self.world("second-autosave-written"))
        for identity, year, energy in (("newest-slot-loaded", 2114, 122), ("older-slot-loaded", 2113, 121)):
            campaign = self.paint(identity)["campaign"]
            self.assertEqual(campaign["year"]["label"], f"MISSION YEAR {year}")
            self.assertEqual(campaign["energy"]["label"], f"ENERGY: {energy}")
        self.assertEqual((len(newest["units"]), len(older["units"])), (5, 4))
        city = next(row for row in newest["bases"] if row["name"] == "Sparta Command")
        before = older["bases"][city["slot"]]
        self.assertEqual((city["population"], before["population"]), (1, 2))
        self.assertEqual((city["production"]["minerals"], before["production"]["minerals"]), (1, 25))
        pod, = [row for row in newest["units"] if row["name"] == "Colony Pod"]
        self.assertEqual((pod["home_slot"], pod["x"], pod["y"]), (city["slot"], city["x"], city["y"]))
        self.assertIn(pod["slot"], city["supported_unit_slots"])

    def test_native_rosters_account_for_all_seven_slots_and_both_native_units(self):
        for point in self.trace:
            if "world" not in point:
                continue
            world = point["world"]
            self.assertEqual(world["map_dimensions"], [48, 48])
            self.assertEqual([slot["slot"] for slot in world["players"]], list(range(1, 8)))
            self.assertEqual(world["native_unit_slots"], [2, 3])
            for kind in ("bases", "units"):
                covered = [index for slot in world["players"] for index in slot[kind]]
                if kind == "units":
                    covered.extend(world["native_unit_slots"])
                self.assertEqual(sorted(covered), list(range(len(world[kind]))))
                for actor in world[kind]:
                    x, y = actor["x"], actor["y"]
                    self.assertEqual((x + y) % 2, 0)
                    self.assertEqual(actor["tile_offset_bytes"], (24 * y + x // 2) * 44)


if __name__ == "__main__":
    unittest.main()
