"""Verify original Classic Save, process restart, Load and movement evidence."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CASE = "classic-conquer-rover-fresh-save-resume"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicConquerSaveResumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-conquer-save-resume.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-conquer-save-resume.json")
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
        x0, y0, x1, y1 = bounds
        self.assertTrue(x0 <= x < x1 and y0 <= y < y1, (identity, bounds))

    def test_exact_repeat_binds_stock_launch_and_two_processes_per_run(self):
        launch = self.output["launch"]
        prefix_path = UI / "observations/smac-gog-classic-conquer-capture.json"
        previous = validate_observations(read_json(prefix_path), read_json(UI / "cases/classic-conquer-capture.json"))
        self.assertEqual(launch["case"], self.case["input"]["launch_prefix"])
        self.assertEqual(launch["checkpoints"], 7)
        self.assertEqual(previous[launch["case"]]["trace"][6]["id"], "stock-world")
        self.assertEqual(launch["observation_sha256"], hashlib.sha256(prefix_path.read_bytes()).hexdigest())
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(self.output["save"], {"filename": "TRACE.SAV", "fresh_process": True,
                                               "contents_unchanged": True, "confirmed_quit_status": 1})
        self.assertEqual(len(self.trace), 14)
        self.assertEqual([(row["id"], row["view"]) for row in self.trace],
                         [(row["id"], row["view"]) for row in self.steps.values()])

    def test_original_save_selector_directory_and_named_disk_path(self):
        root = self.paint("save-selector-root")
        self.assertEqual(root["title"]["label"], "SAVE")
        self.assertEqual(len(root["entries"]), 13)
        self.assertEqual([row["label"] for row in root["entries"] if row["selected"]], [".."])
        self.assertEqual(root["filename"]["text"], "SANTIAGO OF THE SPARTANS, 2169.SAV")
        self.assertEqual(set(root["scrollbar"]), {"up", "thumb", "down"})
        folder, = [row for row in root["entries"] if row["label"] == "SAVES"]
        self.assert_click("save-selector-saves", folder["bounds"])
        subfolder = self.paint("save-selector-saves")
        self.assertEqual([row["label"] for row in subfolder["entries"] if row["selected"]], ["AUTO"])
        draft = self.paint("private-filename-entered")
        self.assertEqual((draft["filename"]["text"], draft["filename"]["selected"]), ("TRACE.SAV", False))
        self.assertEqual(subfolder["filename"]["frame"], draft["filename"]["frame"])
        self.assert_click("game-saved", draft["ok"]["bounds"])
        for identity in ("save-selector-root", "save-selector-saves", "private-filename-entered", "game-saved"):
            self.assertEqual(self.world("rover-moved-to-save-tile"), self.world(identity))

    def test_real_quit_fresh_load_cancel_and_confirmation(self):
        first, yes = (self.paint(phase) for phase in ("quit-confirmation", "quit-yes"))
        self.assertEqual(first["prompt"]["label"], "DO YOU REALLY WANT TO QUIT?")
        self.assertEqual([row["selected"] for row in first["choices"]], [True, False])
        self.assertEqual([row["selected"] for row in yes["choices"]], [False, True])
        self.assert_click("quit-yes", first["choices"][1]["bounds"])
        self.assert_click("fresh-original-title", yes["ok"]["bounds"])
        launch, canceled = (self.paint(phase) for phase in ("fresh-original-title", "fresh-load-cancelled"))
        self.assertEqual([row["label"] for row in launch["buttons"] if row["selected"]], ["START GAME"])
        self.assertEqual([row["label"] for row in canceled["buttons"] if row["selected"]], ["LOAD GAME"])
        initial = self.paint("first-fresh-load-selector")
        self.assertEqual(initial, self.paint("fresh-load-reopened"))
        self.assertEqual([row["label"] for row in initial["rows"] if row["selected"]], ["TRACE.SAV"])
        self.assertEqual(initial["filename_field"]["text"], "TRACE.SAV")
        self.assert_click("fresh-load-cancelled", initial["cancel"]["bounds"])
        self.assert_click("fresh-save-restored", initial["ok"]["bounds"])
        self.assertNotIn("world", self.points["fresh-load-cancelled"])

    def test_restores_saved_rover_selection_and_moves_then_replays_later_move(self):
        start = self.output["starting_world"]
        checkpoint, changed, restored, replayed = (self.world(phase) for phase in
            ("game-saved", "live-rover-moved-again", "fresh-save-restored", "same-move-after-reload"))
        self.assertEqual(restored, checkpoint)
        self.assertEqual(replayed, changed)
        self.assertEqual(self.world("quit-yes"), changed)
        self.assertEqual([(world["units"][2]["x"], world["units"][2]["y"], world["units"][2]["moves_spent"])
                          for world in (start, checkpoint, changed)], [(30, 22, 0), (28, 22, 3), (26, 22, 9)])
        for key in ("game-saved", "fresh-save-restored"):
            paint = self.paint(key)
            self.assertEqual((paint["unit"]["label"], paint["home"]["label"], paint["moves"]["label"]),
                             ("UNITY ROVER", "BUNKER 118", "MOVES: 1"))
            self.assertEqual(paint["tile"]["coordinates"], [28, 22])
        for key in ("live-rover-moved-again", "same-move-after-reload"):
            paint = self.paint(key)
            self.assertEqual((paint["unit"]["label"], paint["home"]["label"], paint["tile"]["coordinates"]),
                             ("SCOUT PATROL", "IRONHOLM", [25, 23]))
        for role in ("caption", "project"):
            previous, shifted = (self.paint(key)["base_marker"][role]["bounds"] for key in
                                 ("game-saved", "fresh-save-restored"))
            self.assertEqual([new - old for old, new in zip(previous, shifted, strict=True)], [96, 0, 96, 0])

    def test_all_player_actor_and_world_locations_are_accounted_for(self):
        start = self.output["starting_world"]
        for point in self.trace:
            if "world" not in point:
                continue
            world = point["world"]
            self.assertEqual(world["map_dimensions"], [48, 48])
            self.assertEqual(world["bases"], start["bases"])
            self.assertEqual(world["players"], start["players"])
            self.assertEqual(world["units"][:2] + world["units"][3:], start["units"][:2] + start["units"][3:])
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
