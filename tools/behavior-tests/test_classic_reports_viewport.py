"""Validate original Classic Headquarters and report layouts at 800×600."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/classic-reports-viewport.json"
RECORD = UI / "observations/smac-gog-classic-reports-viewport.json"
SOURCE_CASES = UI / "cases/classic-conquer-save-resume.json"
SOURCE_RECORD = UI / "observations/smac-gog-classic-conquer-save-resume.json"
PRIOR_HQ = UI / "observations/smac-gog-classic-hq-reports.json"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"


class ClassicReportsViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.original, = validate_observations(cls.record, read_json(CASES)).values()
        cls.trace = {point["id"]: point for point in cls.original["trace"]}
        cls.source, = validate_observations(read_json(SOURCE_RECORD), read_json(SOURCE_CASES)).values()

    def view(self, phase):
        return self.trace[phase]["locations"]

    def test_two_real_classic_runs_and_all_player_world(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_reports_viewport.v1")
        self.assertEqual((self.original["space"], self.original["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.original["source"], {
            "case": "classic-conquer-rover-fresh-save-resume", "sha256": CLASSIC,
            "launch_checkpoints": 7, "save_checkpoints": 5,
        })
        self.assertEqual(len(self.trace), 9)
        world = self.source["trace"][4]["world"]
        self.assertEqual((len(world["players"]), len(world["bases"]), len(world["units"])), (7, 6, 9))
        self.assertEqual([point["world"] for point in self.trace.values()], [world] * 9)

    def test_original_headquarters_cascade_and_compact_row_pitch(self):
        menu = self.view("menu")
        hq = self.view("hq-menu")
        self.assertEqual(len(menu["headers"]), 9)
        self.assertEqual([row["label"] for row in hq["headers"] if row["selected"]], ["HQ"])
        self.assertEqual(menu["menu_bounds"], hq["menu_bounds"])
        rows = hq["child"]["rows"]
        self.assertEqual(len(rows), 18)
        self.assertEqual([row["label"] for row in rows if "label" in row],
                         ["Datalinks", "Laboratories Status", "Energy Banks"])
        starts = [row["bounds"][1] for row in rows if row.get("label")]
        self.assertEqual([starts[1] - starts[0], starts[2] - starts[1]], [14, 14])
        prior = read_json(PRIOR_HQ)["observations"][0]["output"]
        old_menu = next(point["paint"] for point in prior["trace"] if point["id"] == "headquarters")
        self.assertEqual(len(old_menu["child"]["rows"]), len(rows))
        self.assertEqual(old_menu["child"]["rows"][7]["bounds"][1] - old_menu["child"]["rows"][6]["bounds"][1], 20)
        left, top, right, bottom = rows[7]["bounds"]
        self.assertTrue(left <= 280 < right and top <= 318 < bottom)

    def test_energy_reserves_and_original_report_icon_switch(self):
        first = self.view("energy-banks")
        second = self.view("energy-returned")
        self.assertEqual(first, second)
        self.assertEqual(first["reserves"], 91)
        self.assertEqual([item["label"] for item in first["report_icons"] if item["selected"]],
                         ["Energy Banks"])
        lab = self.view("laboratory")
        self.assertEqual([item["label"] for item in lab["report_icons"] if item["selected"]],
                         ["Laboratory"])
        self.assertEqual(len(lab["report_icons"]), 7)
        self.assertEqual({item["label"] for item in self.view("closed-map")["elements"]},
                         {"MENU", "COMMLINK", "TURN COMPLETE", "MISSION YEAR 2169"})

    def test_laboratory_focus_shows_the_original_lists(self):
        first, bases, returned = (self.view(phase) for phase in ("laboratory", "lab-bases", "lab-technology-returned"))
        self.assertEqual(first, returned)
        self.assertEqual([tab["label"] for tab in bases["tabs"].values() if tab["selected"]], ["BASES"])
        self.assertEqual([entry["label"] for entry in first["elements"] if entry["id"].startswith("technology-name-")],
                         ["DOCTRINE: MOBILITY", "BIOGENETICS", "INFORMATION NETWORKS", "INDUSTRIAL BASE",
                          "APPLIED PHYSICS", "NONLINEAR MATHEMATICS"])
        self.assertEqual([entry["label"] for entry in bases["elements"] if entry["id"].startswith("bases-name-")],
                         ["SPARTA COMMAND", "IRONHOLM", "BUNKER 118"])
        for view in (first, bases):
            self.assertEqual(next(entry["label"] for entry in view["elements"] if entry["id"] == "graph-title"),
                             "BIOGENETICS")

    def test_every_rectangle_preserves_original_space_and_checkpoint(self):
        boxes = list(walk_geometry(self.original, ("rectangle",)))
        self.assertGreater(len(boxes), 200)
        for _, _, _, phase, space, (left, top, right, bottom) in boxes:
            self.assertIn(phase, self.trace)
            self.assertEqual(space, VIEWPORT_SPACE)
            self.assertTrue(0 <= left < right <= 800 and 0 <= top < bottom <= 600)
