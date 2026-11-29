"""Verify original Classic New Sargasso placement, cancellation, and removal."""

import hashlib
from pathlib import Path
import unittest

from compare import read_json, validate_observations


UI = Path(__file__).with_name("ui")
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
CASE = "classic-conquer-new-sargasso-place-and-remove"


class ClassicNaturalLandmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(UI / "cases/classic-natural-landmark.json")
        cls.case, = suite["cases"]
        cls.record = read_json(UI / "observations/smac-gog-classic-natural-landmark.json")
        cls.output = validate_observations(cls.record, suite)[CASE]
        cls.trace = cls.output["trace"]
        cls.points = {point["id"]: point for point in cls.trace}
        cls.steps = {step["id"]: step for step in cls.case["input"]["steps"]}

    def paint(self, identity):
        return self.points[identity]["locations"]

    def assert_click(self, identity, bounds):
        x, y = self.steps[identity]["actions"][0]
        left, top, right, bottom = bounds
        self.assertTrue(left <= x < right and top <= y < bottom, (identity, bounds))

    def test_two_independent_originals_and_frozen_launch(self):
        old = UI / "observations/smac-gog-classic-conquer-capture.json"
        self.assertEqual(self.output["launch"], {
            "case": self.case["input"]["launch_prefix"], "checkpoints": 8,
            "observation_sha256": hashlib.sha256(old.read_bytes()).hexdigest(),
        })
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], self.case["algorithm"])
        self.assertEqual(len(self.record["reference"]["adapter_sha256"]), 64)
        self.assertEqual((self.output["size"], self.output["space"]), ([1024, 768], "viewport-pixels-top-left"))
        self.assertEqual(len(self.trace), 24)
        self.assertEqual([(point["id"], point["view"]) for point in self.trace],
                         [(step["id"], step["view"]) for step in self.steps.values()])
        for key in ("new-sargasso-placed", "new-sargasso-removed"):
            self.assertTrue(self.steps[key]["seed_before"])
            self.assertEqual(self.points[key]["seed_readback"], {"crt": 1, "game": 1})

    def test_two_original_pickers_and_real_cancel(self):
        for menu_phase, chooser, label in (
            ("place-menu-visible", "placement-chooser", "PLACE NATURAL LANDMARK"),
            ("remove-menu-visible", "removal-chooser", "REMOVE NATURAL LANDMARK"),
        ):
            menu = self.paint(menu_phase)["menu"]
            item, = [row for row in menu["child"]["rows"] if row.get("label") == label]
            self.assertEqual(item["tone"], "light")
            self.assert_click(chooser, item["bounds"])
        place, remove = (self.paint(phase)["picker"] for phase in ("placement-chooser", "removal-chooser"))
        self.assertEqual((place["title"]["label"], remove["title"]["label"]),
                         ("SELECT NATURAL LANDMARK TO PLACE", "SELECT NATURAL LANDMARK TO REMOVE"))
        self.assertEqual(place["choices"], remove["choices"])
        self.assertEqual(len(place["choices"]), 14)
        self.assertEqual([row["label"]["label"] for row in place["choices"] if row["selected"]], ["GARLAND CRATER"])
        for select, source, confirm in (
            ("new-sargasso-selected", place, "new-sargasso-placed"),
            ("remove-choice-focused", remove, "removal-cancelled"),
            ("remove-choice-reselected", self.paint("removal-reopened")["picker"], "new-sargasso-removed"),
        ):
            name, = [row for row in source["choices"] if row["label"]["label"] == "NEW SARGASSO"]
            self.assert_click(select, name["bounds"])
            active = self.paint(select)["picker"]
            self.assertEqual([row["label"]["label"] for row in active["choices"] if row["selected"]], ["NEW SARGASSO"])
            self.assert_click(confirm, active["cancel" if confirm == "removal-cancelled" else "ok"]["bounds"])
        self.assertEqual(self.points["removal-cancelled"]["neighborhood"], self.points["target-placed-refreshed"]["neighborhood"])
        self.assertEqual(self.points["removal-cancelled"]["landmark_tiles"], 81)
        self.assertEqual(self.paint("removal-cancelled")["landmark_name"]["label"], "NEW SARGASSO")

    def test_original_flag_footprint_and_residual_shallower_contours(self):
        placed, removed, residual = (self.output["transitions"][key] for key in ("place", "remove", "residual"))
        expected = [(x, y) for y in range(17) for x in range(4, 21)
                    if (x + y) % 2 == 0 and abs(x - 12) + abs(y - 8) <= 8]
        self.assertEqual(len(expected), 81)
        for rows in (placed, removed, residual):
            self.assertEqual([tuple(row["xy"]) for row in rows], expected)
        for set_row, remove_row, residual_row in zip(placed, removed, residual, strict=True):
            base, marker, settled = set_row["before"], set_row["after"], remove_row["after"]
            self.assertEqual(remove_row["before"], marker)
            self.assertEqual(residual_row["before"], base)
            self.assertEqual(residual_row["after"], settled)
            self.assertEqual((base["altitude_band"], marker["altitude_band"], settled["altitude_band"]), (1, 2, 2))
            self.assertEqual((base["landmark_flags"], marker["landmark_flags"], settled["landmark_flags"]), (0, 16, 0))
            self.assertEqual(marker["contour"], settled["contour"])
            self.assertNotEqual(base["contour"], settled["contour"])
            self.assertFalse(base["fungus"])
            self.assertFalse(settled["fungus"])
        fungus = [row["xy"] for row in placed if row["after"]["fungus"]]
        self.assertEqual(len(fungus), 66)
        self.assertEqual([row["xy"] for row in removed if row["before"]["fungus"]], fungus)

    def test_map_label_changes_before_hud_and_neighbor_readbacks_preserve_depth(self):
        ocean = self.paint("open-ocean-target")
        placed = self.paint("new-sargasso-placed")
        refreshed = self.paint("target-placed-refreshed")
        removed = self.paint("new-sargasso-removed")
        final = self.paint("target-removed-refreshed")
        self.assertIsNone(ocean["landmark_name"])
        self.assertIsNone(removed["landmark_name"])
        self.assertIsNone(final["landmark_name"])
        self.assertEqual(placed["landmark_name"]["label"], "NEW SARGASSO")
        self.assertEqual(placed["landmark_name"]["bounds"], refreshed["landmark_name"]["bounds"])
        self.assertEqual(ocean["hud"], placed["hud"])
        self.assertEqual(refreshed["hud"], removed["hud"])
        self.assertEqual(ocean["hud"]["depth"]["metres"], 1990)
        self.assertEqual(final["hud"]["terrain"]["label"], "OCEANSHELF")
        self.assertIsNone(final["hud"]["feature"])
        for label, xy, before, expected_depth in (
            ("target", [12, 8], "open-ocean-target", 908), ("east", [14, 8], "east-neighbor-before", 282),
            ("north", [12, 6], "north-neighbor-before", 892),
        ):
            initial = self.paint(before)["hud"]
            placed_id = "target-placed-refreshed" if label == "target" else f"{label}-neighbor-placed"
            removed_id = "target-removed-refreshed" if label == "target" else f"{label}-neighbor-removed"
            raised, lowered = (self.paint(identity)["hud"] for identity in (placed_id, removed_id))
            self.assertEqual([view["tile"]["coordinates"] for view in (initial, raised, lowered)], [xy] * 3)
            self.assertEqual(initial["terrain"]["label"], "OCEAN")
            self.assertEqual(raised["terrain"]["label"], "OCEANSHELF")
            self.assertEqual(lowered["terrain"]["label"], "OCEANSHELF")
            self.assertEqual(raised["depth"], lowered["depth"])
            self.assertEqual((initial["depth"]["metres"], lowered["depth"]["metres"]), (1990, expected_depth))
            self.assertEqual(raised["feature"]["label"], "SEAFUNGUS")
            self.assertIsNone(lowered["feature"])

    def test_all_actor_and_neighborhood_locations_accounted_for(self):
        self.assertEqual(self.output["scanned_tiles_per_checkpoint"], 1152)
        self.assertEqual(self.output["verified_equal_actor_snapshots"], 24)
        self.assertEqual(self.output["terrain_fields"],
                         ["altitude_band", "contour", "rainfall", "region", "landmark_flags", "fungus"])
        world = self.output["world"]
        self.assertEqual((len(world["bases"]), len(world["units"])), (6, 9))
        self.assertEqual([player["slot"] for player in world["players"]], list(range(1, 8)))
        for point in self.trace:
            paint = point["locations"]
            self.assertEqual((paint["campaign"]["year"]["label"], paint["campaign"]["energy"]["amount"]),
                             ("MISSION YEAR 2169", 91))
            self.assertEqual(point["landmark_tiles"], 81 if point["terrain_phase"] == "placed" else 0)
            tiles = point["neighborhood"]["tiles"]
            self.assertEqual({(tile["x"], tile["y"]) for tile in tiles},
                             {(12, 8), (10, 8), (14, 8), (12, 6), (12, 10), (11, 7), (13, 7), (11, 9), (13, 9)})
            for tile in tiles:
                x, y = tile["x"], tile["y"]
                self.assertEqual(tile["address_offset_bytes"], (24 * y + x // 2) * 44)


if __name__ == "__main__":
    unittest.main()
