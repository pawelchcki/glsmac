"""Check frozen viewport locations of the original Save/Load flow."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import save_load_locations_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/save-load-locations.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-save-load-locations.json"


class SaveLoadLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.case, = suite["cases"]
        cls.output = validate_observations(read_json(OBSERVATIONS), suite)[cls.case["id"]]
        cls.points = {point["checkpoint"]: point for point in cls.output["checkpoints"]}

    def elements(self, checkpoint):
        return {element["id"]: element for element in self.points[checkpoint]["locations"]["elements"]}

    def test_complete_original_geometry_sequence(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual([len(point["locations"]["elements"]) for point in self.output["checkpoints"]],
                         [19, 19, 18, 22, 12])
        self.assertEqual([point["save_present"] for point in self.output["checkpoints"]],
                         [False, False, False, True, True])

    def test_save_geometry_and_filename_edit(self):
        initial = self.elements("save-dialog")
        self.assertEqual(initial, self.elements("reopened-save"))
        self.assertEqual(initial["dialog"]["bounds"], [331, 154, 693, 555])
        self.assertEqual(initial["visible-outline"]["bounds"], [354, 154, 670, 544])
        self.assertEqual(initial["filename"]["bounds"], [362, 476, 662, 496])
        self.assertEqual(initial["entry-parent-icon"]["bounds"], [364, 188, 379, 201])
        self.assertEqual(initial["entry-auto-label"]["bounds"], [385, 212, 407, 221])
        self.assertEqual(initial["file-row-highlight"]["bounds"], [359, 186, 664, 202])
        self.assertEqual(initial["filename-selection"]["bounds"], [366, 479, 543, 493])
        named = self.elements("named-save")
        self.assertEqual(named["filename"]["bounds"], initial["filename"]["bounds"])
        self.assertNotIn("filename-selection", named)
        self.assertEqual((named["filename-ink"]["label"], named["filename-ink"]["bounds"]),
                         ("TRACE.SAV", [366, 482, 431, 491]))

    def test_load_selector_has_a_selected_save_row(self):
        loaded = self.elements("load-dialog")
        self.assertEqual(loaded["dialog"]["label"], "LOAD")
        self.assertFalse(loaded["entry-parent"]["selected"])
        self.assertFalse(loaded["entry-auto"]["selected"])
        self.assertTrue(loaded["entry-file"]["selected"])
        self.assertEqual(loaded["file-row-highlight"]["parent"], "entry-file")
        self.assertEqual(loaded["file-row-highlight"]["bounds"], [359, 230, 664, 246])
        self.assertEqual(loaded["entry-file-label"]["bounds"], [384, 234, 449, 243])
        self.assertEqual(loaded["filename-selection"]["bounds"], [366, 479, 434, 493])
        self.assertEqual(loaded["filename-ink"]["label"], "TRACE.SAV")

    def test_summary_measures_its_portrait_labels_and_controls(self):
        summary = self.elements("load-summary")
        self.assertEqual(summary["dialog"]["bounds"], [172, 255, 851, 555])
        self.assertEqual(summary["caption"]["label"], "DIFFICULTY LEVEL: CITIZEN")
        self.assertEqual(summary["caption"]["bounds"], [414, 266, 602, 276])
        self.assertEqual(summary["portrait"]["bounds"], [200, 287, 331, 444])
        self.assertEqual(summary["summary-info"]["bounds"], [336, 287, 824, 336])
        self.assertEqual((summary["leader-and-faction"]["label"], summary["leader-and-faction"]["bounds"]),
                         ("LADY DEIRDRE OF THE GAIANS", [489, 293, 672, 308]))
        self.assertEqual((summary["mission-year"]["label"], summary["mission-year"]["bounds"]),
                         ("MISSION YEAR 2101", [517, 313, 640, 325]))
        self.assertEqual(summary["ok"]["bounds"], [206, 459, 508, 479])
        self.assertEqual(summary["cancel"]["bounds"], [514, 459, 816, 479])

    def test_element_outside_parent_is_rejected(self):
        invalid = deepcopy(self.output)
        point = next(row for row in invalid["checkpoints"] if row["checkpoint"] == "load-summary")
        glyph = next(row for row in point["locations"]["elements"] if row["id"] == "mission-year")
        glyph["bounds"] = [10, 10, 15, 15]
        with self.assertRaises(ProtocolError):
            contract.validate_output(invalid)


if __name__ == "__main__":
    unittest.main()
