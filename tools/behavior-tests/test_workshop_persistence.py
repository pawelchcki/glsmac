"""Verify the original Workshop Save/Load restoration trace without assets."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_persistence_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-persistence.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-persistence.json"


class WorkshopPersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        observed = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(observed, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}
        cls.repeat = observed["repeat"]

    def test_fresh_original_repeats_and_private_filename(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.repeat, 2)
        self.assertEqual(len(self.points), 23)
        self.assertEqual(self.points["name-save"]["filename"], "LASER.SAV")
        self.assertFalse(self.points["name-save"]["save_present"])
        self.assertTrue(self.points["confirm-save"]["save_present"])
        self.assertEqual(self.points["choose-load-file"]["filename"], "LASER.SAV")
        self.assertTrue(self.output["save_unchanged"])

    def test_load_restores_the_retired_design_when_the_summary_opens(self):
        saved = self.points["confirm-save"]["design"]
        self.assertEqual(saved, contract.DESIGN)
        self.assertEqual(self.points["request-retirement"]["render"]["selected"], 0)
        self.assertEqual(self.points["highlight-retire-choice"]["render"]["selected"], 1)
        self.assertIsNone(self.points["confirm-retirement"]["design"])
        self.assertIsNone(self.points["choose-load-file"]["design"])
        self.assertEqual(self.points["choose-load-file"]["world_relation"], "held-scout")

        summary = self.points["confirm-file-choice"]
        self.assertEqual(summary["modal_state"], 1)
        self.assertEqual(summary["design"], saved)
        self.assertEqual(summary["world_relation"], "restored")
        self.assertEqual(summary["render"], {
            "difficulty": "DIFFICULTY LEVEL: CITIZEN", "mission_year": "MISSION YEAR 2101",
        })
        restored_map = self.points["confirm-load"]
        self.assertEqual(restored_map["modal_state"], 0)
        self.assertEqual(restored_map["design"], saved)
        self.assertEqual(restored_map["world_relation"], "restored")

    def test_scout_order_and_world_for_all_factions_are_restored(self):
        saved = self.output["saved_world"]
        self.assertEqual(saved, self.output["restored_world"])
        self.assertEqual([p["id"] for p in saved["players"]], list(range(1, 8)))
        held = deepcopy(saved)
        scout, = [u for u in held["units"] if u["owner"] == 1]
        self.assertEqual(scout["order_code"], 0)
        scout["order_code"] = 2
        self.assertEqual(held, self.output["held_world"])

    def test_restored_roster_cell_and_materials_match_the_prior_selection(self):
        applied = self.points["apply-design"]
        prior = self.points["select-design-to-retire"]
        restored = self.points["select-restored-design"]
        self.assertEqual(prior["locations"], restored["locations"])
        self.assertEqual(prior["draft"], restored["draft"])
        for point in (applied, prior, restored):
            self.assertEqual(point["render"]["cost_minerals"], 16)
            self.assertEqual(point["render"]["prototype_cost_minerals"], 16)
        geometry = {row["id"]: row for row in restored["locations"]["elements"]}
        self.assertEqual(geometry["roster-card"]["bounds"], [315, 706, 385, 756])
        self.assertEqual(geometry["roster-name"]["label"], "1. LASER")
        self.assertEqual(geometry["roster-name"]["bounds"], [321, 710, 357, 717])
        self.assertEqual(geometry["preview-name"]["bounds"], [453, 209, 568, 224])
        self.assertEqual(geometry["material-quote"]["bounds"], [483, 229, 540, 238])
        self.assertEqual(geometry["prototype-quote"]["bounds"], [446, 244, 578, 253])
        applied_card = next(row for row in applied["locations"]["elements"] if row["id"] == "roster-card")
        self.assertEqual(applied_card["bounds"], [387, 706, 457, 756])

    def test_late_restoration_and_out_of_parent_glyph_fail(self):
        for change in ("late-restore", "glyph-outside-parent"):
            with self.subTest(change=change):
                changed = deepcopy(self.output)
                if change == "late-restore":
                    summary = next(p for p in changed["trace"] if p["action"] == "confirm-file-choice")
                    summary["design"] = None
                else:
                    restored = next(p for p in changed["trace"] if p["action"] == "select-restored-design")
                    glyph = next(row for row in restored["locations"]["elements"] if row["id"] == "roster-name")
                    glyph["bounds"] = [10, 10, 20, 20]
                with self.assertRaises(ProtocolError):
                    contract.validate_output(changed)


if __name__ == "__main__":
    unittest.main()
