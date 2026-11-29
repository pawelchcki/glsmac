"""Verify two original Classic saves accepted by fresh original Alien Crossfire runs."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CASE = "classic-conquer-save-to-alien-crossfire"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
CROSSFIRE = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"


class ClassicToCrossfireLoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-to-crossfire-load.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smacx-gog-2.0-classic-to-crossfire-load.json")
        cls.output = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["target_steps"]}

    def paint(self, identity):
        return self.points[identity]["locations"]

    def world(self, identity):
        return self.points[identity]["world"]

    def assert_click(self, identity, bounds):
        x, y = self.steps[identity]["actions"][0]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_pins_both_original_editions_and_the_classic_save_source(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CROSSFIRE)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        source = self.output["source"]
        path = UI / "observations/smac-gog-classic-conquer-save-resume.json"
        prior = validate_observations(read_json(path), read_json(UI / "cases/classic-conquer-save-resume.json"))
        self.assertEqual(source["executable_sha256"], CLASSIC)
        self.assertEqual(source["case"], self.case["input"]["source_case"])
        self.assertEqual(source["observation_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual((source["launch_checkpoints"], source["save_checkpoints"]), (7, 5))
        self.assertEqual(source["saved_state"], prior[source["case"]]["trace"][4])

    def test_crossfire_selector_and_cancel_keep_the_transferred_file_selected(self):
        self.assertEqual(len(self.trace), 6)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        opening, cancelled = (self.points[key]["surface"] for key in ("crossfire-title", "crossfire-load-cancelled"))
        self.assertEqual(opening["selected"], ["START GAME"])
        self.assertEqual(cancelled["selected"], ["LOAD GAME"])
        selector = self.paint("crossfire-load-selected")
        self.assertEqual(selector, self.paint("crossfire-load-reopened"))
        self.assertEqual(selector["title"]["label"], "LOAD")
        self.assertEqual([row["label"] for row in selector["rows"]], ["..", "AUTO", "TRACE.SAV"])
        self.assertEqual([row["label"] for row in selector["rows"] if row["selected"]], ["TRACE.SAV"])
        self.assertEqual(selector["rows"][2]["bounds"], [368, 239, 673, 255])
        self.assertEqual(selector["filename_field"]["text"], "TRACE.SAV")
        self.assertTrue(selector["filename_field"]["selected"])
        self.assert_click("crossfire-load-cancelled", selector["cancel"]["bounds"])
        self.assert_click("crossfire-loaded", selector["ok"]["bounds"])
        for point in self.trace[:4]:
            self.assertEqual(point["native_header"], [0, 0, 0, 0, 0])

    def test_direct_load_retains_the_classic_world_and_exact_native_date(self):
        self.assertEqual(self.output["result"], {"filename": "TRACE.SAV", "accepted": True,
                                                "byte_identical_transfer_and_load": True})
        original = self.output["source"]["saved_state"]["world"]
        loaded = self.world("crossfire-loaded")
        self.assertEqual((loaded["native_turn"], loaded["human_slots"]), (69, [5]))
        for key in ("map_dimensions", "bases", "units", "players", "native_unit_slots"):
            self.assertEqual(loaded[key], original[key])
        self.assertEqual((len(loaded["bases"]), len(loaded["units"])), (6, 9))
        self.assertEqual(self.paint("crossfire-loaded")["campaign"]["year"]["label"], "MISSION YEAR 2169")
        self.assertEqual(self.paint("crossfire-loaded")["campaign"]["energy"]["amount"], 91)

    def test_original_crossfire_continues_the_saved_rovers_remaining_move(self):
        ready, exhausted = (self.world(key) for key in ("crossfire-loaded", "rover-moved-after-crossfire-load"))
        for world, x, moves in ((ready, 28, 3), (exhausted, 26, 9)):
            rover = world["units"][2]
            self.assertEqual((rover["x"], rover["y"], rover["moves_spent"], rover["prototype_name"]),
                             (x, 22, moves, "Unity Rover"))
            self.assertEqual(world["bases"][rover["home_slot"]]["name"], "Bunker 118")
        self.assertEqual(ready["units"][:2] + ready["units"][3:], exhausted["units"][:2] + exhausted["units"][3:])
        self.assertEqual(ready["bases"], exhausted["bases"])
        before, after = (self.paint(key) for key in ("crossfire-loaded", "rover-moved-after-crossfire-load"))
        self.assertEqual((before["tile"]["coordinates"], before["moves"]["label"], before["unit"]["label"]),
                         ([28, 22], "MOVES: 1", "UNITY ROVER"))
        self.assertEqual((after["tile"]["coordinates"], after["unit"]["label"]), ([25, 23], "SCOUT PATROL"))
        self.assertEqual(before["base_marker"]["caption"]["bounds"], [594, 279, 655, 288])
        self.assertEqual(before["base_marker"]["project"]["bounds"], [574, 293, 673, 304])
        self.assertEqual(self.steps["rover-moved-after-crossfire-load"]["actions"], ["KP_Left"])

    def test_maps_every_playable_roster_and_native_actor_to_original_tile_offsets(self):
        for key in ("crossfire-loaded", "rover-moved-after-crossfire-load"):
            world = self.world(key)
            self.assertEqual([row["slot"] for row in world["players"]], list(range(1, 8)))
            self.assertEqual(world["map_dimensions"], [48, 48])
            for kind, slots in (("bases", "base_slots"), ("units", "unit_slots")):
                covered = [slot for player in world["players"] for slot in player[slots]]
                if kind == "units":
                    covered.extend(world["native_unit_slots"])
                self.assertEqual(sorted(covered), list(range(len(world[kind]))))
                for actor in world[kind]:
                    x, y = actor["x"], actor["y"]
                    self.assertEqual((x + y) % 2, 0)
                    self.assertEqual(actor["tile_offset_bytes"], (24 * y + x // 2) * 44)


if __name__ == "__main__":
    unittest.main()
