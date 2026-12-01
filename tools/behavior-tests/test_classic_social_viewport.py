"""Validate original Classic Social Engineering and allocation controls at 800×600."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from original_locations import VIEWPORT_SPACE, element_metadata, walk_geometry


UI = Path(__file__).with_name("ui")
CASES = UI / "cases/classic-social-viewport.json"
RECORD = UI / "observations/smac-gog-classic-social-viewport.json"
SOURCE_CASES = UI / "cases/classic-conquer-save-resume.json"
SOURCE_RECORD = UI / "observations/smac-gog-classic-conquer-save-resume.json"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"
ALLOCATIONS = ("economy", "psych", "labs")


class ClassicSocialViewportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read_json(RECORD)
        cls.original, = validate_observations(cls.record, read_json(CASES)).values()
        cls.trace = {point["id"]: point for point in cls.original["trace"]}
        cls.source, = validate_observations(read_json(SOURCE_RECORD), read_json(SOURCE_CASES)).values()

    def view(self, phase):
        return self.trace[phase]["locations"]

    def test_original_provenance_and_all_native_actors(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"], CLASSIC)
        self.assertEqual(self.record["reference"]["contract"], "ui.classic_social_viewport.v1")
        self.assertEqual((self.original["space"], self.original["size"]), (VIEWPORT_SPACE, [800, 600]))
        self.assertEqual(self.original["source"], {
            "case": "classic-conquer-rover-fresh-save-resume", "sha256": CLASSIC,
            "launch_checkpoints": 7, "save_checkpoints": 5,
        })
        self.assertEqual(len(self.trace), 12)
        world = self.source["trace"][4]["world"]
        self.assertEqual((len(world["players"]), len(world["bases"]), len(world["units"])), (7, 6, 9))
        self.assertEqual([point["world"] for point in self.trace.values()], [world] * 12)

    def test_original_policy_grid_and_spartan_ratings(self):
        view = self.view("social-open")
        self.assertEqual(view["panel_frame"], [23, 33, 778, 337])
        self.assertEqual([row["heading"]["label"] for row in view["policies"]],
                         ["POLITICS", "ECONOMICS", "VALUES", "FUTURE SOCIETY"])
        self.assertEqual([len(row["cells"]) for row in view["policies"]], [4, 4, 4, 4])
        self.assertEqual([row["cells"][0]["selected_option"]["label"] for row in view["policies"]],
                         ["FRONTIER", "SIMPLE", "SURVIVAL", "NONE"])
        self.assertEqual([row["value"]["label"] for row in view["society"]["ratings"]],
                         ["0", "0", "0", "+2", "+1", "0", "0", "0", "-1", "0"])
        self.assertEqual(len(view["lower_panel"]["effect_lines"]), 10)

    def test_cancel_restores_values_and_retains_lab_lock(self):
        for phase, rates, lock in (
            ("social-open", [50, 0, 50], False),
            ("labs-locked", [50, 0, 50], True),
            ("psych-raised", [40, 10, 50], True),
            ("reopened-after-cancel", [50, 0, 50], True),
        ):
            allocations = self.view(phase)["allocations"]
            self.assertEqual([allocations[key]["percent"] for key in ALLOCATIONS], rates)
            self.assertEqual(allocations["labs"]["locked"], lock)
        self.assertEqual({entry["id"] for entry in self.view("social-canceled")["elements"]},
                         {"menu", "commlink", "turn", "year"})

    def test_reset_then_psych_click_and_ok(self):
        for phase, rates in (
            ("raised-for-reset", [40, 10, 50]), ("reset", [50, 0, 50]),
            ("raised-after-reset", [30, 20, 50]), ("reopened-after-ok", [30, 20, 50]),
        ):
            allocations = self.view(phase)["allocations"]
            self.assertEqual([allocations[key]["percent"] for key in ALLOCATIONS], rates)
            self.assertTrue(allocations["labs"]["locked"])
            self.assertEqual(allocations["psych"]["bar_fill"] is not None, rates[1] > 0)
        self.assertEqual(self.view("raised-after-reset"), self.view("reopened-after-ok"))

    def test_spatial_index_retains_original_control_states(self):
        rows = list(walk_geometry(self.original, ("rectangle",)))
        self.assertGreater(len(rows), 700)
        self.assertTrue(all(row[3] in self.trace and row[4] == VIEWPORT_SPACE for row in rows))
        for stage, locked in (("social-open", False), ("labs-locked", True)):
            _, path, _, _, space, bounds = next(row for row in rows
                                                  if row[3] == stage and row[1][-3:] == ("allocations", "labs", "lock"))
            self.assertTrue(bounds[0] <= 381 < bounds[2] and bounds[1] <= 578 < bounds[3])
            state = element_metadata(self.original, path, space)
            self.assertEqual(state, {"element_state": {"locked": locked}, "viewport_size": [800, 600]})
