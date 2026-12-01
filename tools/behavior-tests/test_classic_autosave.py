"""Verify original Classic autosave creation, disabled-turn behavior and fresh recovery."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CASE = "classic-explore-autosave-fresh-load"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
FILENAME = "Alpha Centauri Autosave 1.SAV"


class ClassicAutosaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-autosave.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-autosave.json")
        cls.output = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def paint(self, identity):
        return self.points[identity]["locations"]

    def world(self, identity):
        return self.points[identity]["world"]

    def assert_click(self, identity, bounds):
        action = self.steps[identity]["actions"][0]
        x, y = action["double"] if isinstance(action, dict) else action
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_two_originals_bind_the_frozen_explore_launcher(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 19)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        launcher = self.output["launch"]
        path = UI / "observations/smac-gog-classic-stock-scenario.json"
        prior = validate_observations(read_json(path), read_json(UI / "cases/classic-stock-scenario.json"))
        self.assertEqual(launcher["case"], self.case["input"]["launch_case"])
        self.assertEqual(launcher["observation_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(len(prior[launcher["case"]]["trace"]), launcher["checkpoints"])

    def test_original_default_checkbox_and_committed_disable(self):
        initial = self.paint("default-autosave-enabled")
        self.assertEqual(initial, self.paint("settings-reopened"))
        self.assertEqual(len(initial["rows"]), 8)
        self.assertEqual([label for label, control in initial["controls"].items() if control["highlighted"]], ["PREFERENCES"])
        row = next(row for row in initial["rows"] if row["label"] == "AUTOSAVE EACH TURN.")
        off = self.paint("autosave-off-preview")["rows"][4]
        self.assertTrue(row["checked"])
        self.assertFalse(off["checked"])
        self.assertEqual(row["checkbox_bounds"], [418, 259, 436, 277])
        self.assertEqual(row["label_bounds"], off["label_bounds"])
        self.assertEqual(initial["rows"][:4] + initial["rows"][5:],
                         self.paint("autosave-off-preview")["rows"][:4] + self.paint("autosave-off-preview")["rows"][5:])
        self.assert_click("autosave-off-preview", row["checkbox_bounds"])
        self.assert_click("settings-closed", initial["controls"]["CANCEL"]["painted_bounds"])
        self.assert_click("autosave-off-committed", initial["controls"]["OK"]["painted_bounds"])

    def test_enabled_turn_writes_one_file_and_disabled_turn_leaves_it(self):
        self.assertEqual(self.output["save"], {"filename": FILENAME, "confirmed_quit_status": 1,
                                               "fresh_load": True, "bytes_retained": True})
        self.assertEqual([key for key, step in self.steps.items() if step.get("creates")], ["auto-written"])
        self.assertEqual([point["saved_paths"] for point in self.trace[:5]], [[]] * 5)
        self.assertEqual([point["saved_paths"] for point in self.trace[5:]], [[f"auto/{FILENAME}"]] * 14)
        seed = self.case["input"]["turn_seed"]
        seeded = [(point["id"], point["seed_readback"]) for point in self.trace if "seed_readback" in point]
        self.assertEqual(seeded, [(identity, {"crt": seed, "game": seed})
                                  for identity, step in self.steps.items() if step.get("seed_before")])
        self.assertEqual([identity for identity, _ in seeded], ["auto-written", "disabled-year-native-tutorial"])
        for phase, beginning, result in (
            ("enabled", "settings-closed", "auto-written"),
            ("disabled", "autosave-off-committed", "disabled-year-native-tutorial"),
        ):
            self.assert_click(f"{phase}-turn-warning", self.paint(beginning)["turn_complete"])
            warning = self.paint(f"{phase}-turn-warning")
            selected = self.paint(f"{phase}-turn-confirmation")
            self.assertEqual([row["selected"] for row in warning["choices"]], [True, False])
            self.assertEqual([row["selected"] for row in selected["choices"]], [False, True])
            self.assert_click(f"{phase}-turn-confirmation", warning["choices"][1]["bounds"])
            self.assert_click(result, selected["ok"]["bounds"])
        tutorial = self.paint("disabled-year-native-tutorial")
        self.assertEqual(tutorial["tutorial"]["topic"], "Mind Worms")
        self.assertEqual(len(tutorial["tutorial"]["line_bounds"]), 2)
        self.assertEqual(tutorial["production_notice"]["label"], "GOVERNOR OF SPARTA COMMAND BUILDS COLONY POD.")
        self.assert_click("turn-with-autosave-off", tutorial["tutorial"]["close"]["bounds"])
        self.assertEqual(self.world("disabled-year-native-tutorial"), self.world("turn-with-autosave-off"))

    def test_fresh_title_load_locates_real_automatic_file_and_selected_text(self):
        title = self.paint("fresh-original-title")
        self.assertTrue(self.steps["fresh-original-title"]["restart"])
        self.assertEqual([row["label"] for row in title["buttons"] if row["selected"]], ["START GAME"])
        quit_panel = self.paint("quit-confirmation")
        self.assertEqual([row["selected"] for row in quit_panel["choices"]], [False, True])
        self.assert_click("fresh-original-title", quit_panel["ok"]["bounds"])
        self.assert_click("fresh-load-saves", next(row for row in title["buttons"] if row["label"] == "LOAD GAME")["plate_bounds"])
        directory = self.paint("fresh-load-saves")
        selected = self.paint("fresh-load-auto-selected")
        self.assertEqual([row["label"] for row in directory["rows"] if row["selected"]], [".."])
        self.assertEqual(directory["filename_field"]["text"], "")
        self.assertEqual(directory["frame"], selected["frame"])
        self.assertEqual([row["label"] for row in selected["rows"] if row["selected"]], [FILENAME.upper()])
        self.assertEqual(selected["filename_field"]["text"], FILENAME)
        self.assertTrue(selected["filename_field"]["selected"])
        self.assertEqual(selected["filename_field"]["selection"], [375, 488, 548, 501])
        self.assert_click("fresh-load-auto-selected", directory["rows"][1]["bounds"])
        self.assert_click("autosave-loaded", selected["ok"]["bounds"])
        self.assertNotIn("world", self.points["fresh-original-title"])

    def test_load_restores_original_date_credits_crew_and_city_state(self):
        for phase, year, credits in (
            ("opening-map", 2112, 120),
            ("auto-written", 2113, 121),
            ("turn-with-autosave-off", 2114, 122),
            ("autosave-loaded", 2113, 121),
        ):
            campaign = self.paint(phase)["campaign"]
            self.assertEqual(campaign["year"]["label"], f"MISSION YEAR {year}")
            self.assertEqual(campaign["energy"]["label"], f"ENERGY: {credits}")
        saved = self.world("auto-written")
        later = self.world("turn-with-autosave-off")
        self.assertEqual(saved, self.world("autosave-loaded"))
        self.assertEqual((len(saved["units"]), len(later["units"])), (4, 5))
        city = next(row for row in saved["bases"] if row["name"] == "Sparta Command")
        advanced = later["bases"][city["slot"]]
        self.assertEqual((city["population"], advanced["population"]), (2, 1))
        starting = self.world("opening-map")["bases"][city["slot"]]
        self.assertEqual([base["production"]["minerals"] for base in (starting, city, advanced)], [22, 25, 1])
        self.assertEqual([base["production"]["design_name"] for base in (starting, city, advanced)], ["Colony Pod"] * 3)
        self.assertEqual((city["x"], city["y"]), (22, 26))
        self.assertEqual(self.paint("autosave-loaded")["tile"]["label"], "(24,24)")
        pod, = [unit for unit in later["units"] if unit["name"] == "Colony Pod"]
        self.assertEqual((pod["home_slot"], pod["owner"], pod["x"], pod["y"]),
                         (advanced["slot"], advanced["owner"], advanced["x"], advanced["y"]))
        self.assertNotIn(pod["slot"], city["supported_unit_slots"])
        self.assertIn(pod["slot"], advanced["supported_unit_slots"])
        for marker in ("title", "project"):
            original, loaded = (self.paint(key)["base"][marker]["bounds"] for key in ("auto-written", "autosave-loaded"))
            self.assertEqual([new - old for old, new in zip(original, loaded, strict=True)], [-240, 72, -240, 72])

    def test_all_player_entities_and_native_locations_are_accounted_for(self):
        for point in self.trace:
            if "world" not in point:
                continue
            world = point["world"]
            self.assertEqual(world["map_dimensions"], [48, 48])
            self.assertEqual(len(world["bases"]), 2)
            self.assertEqual([row["slot"] for row in world["players"]], list(range(1, 8)))
            for kind in ("bases", "units"):
                covered = [slot for row in world["players"] for slot in row[kind]]
                if kind == "units":
                    covered.extend(world["native_unit_slots"])
                self.assertEqual(sorted(covered), list(range(len(world[kind]))))
                for actor in world[kind]:
                    x, y = actor["x"], actor["y"]
                    self.assertEqual((x + y) % 2, 0)
                    self.assertEqual(actor["tile_offset_bytes"], (24 * y + x // 2) * 44)


if __name__ == "__main__":
    unittest.main()
