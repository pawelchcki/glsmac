"""Verify frozen geometry for the rendered original Workshop Upgrade quote."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_quote_locations_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/workshop-upgrade-quote-locations.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-workshop-upgrade-quote-locations.json"


class WorkshopQuoteLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        evidence = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(evidence, suite)[cls.case["id"]]

    def test_layout_contains_all_measured_quote_elements(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(len(self.output["checkpoints"]), 3)
        first = self.output["checkpoints"][0]["locations"]
        elements = {row["id"]: row for row in first["elements"]}
        self.assertEqual(len(elements), 16)
        for identity, bounds in {
            "dialog": [164, 253, 859, 514],
            "dialog-outline": [171, 260, 852, 509],
            "title-panel": [177, 266, 846, 290],
            "caption": [428, 273, 592, 283],
            "portrait": [178, 294, 378, 414],
            "message-panel": [383, 294, 846, 363],
            "message-line-0": [390, 300, 841, 315],
            "message-line-1": [389, 320, 846, 335],
            "message-line-2": [390, 340, 493, 355],
            "choice-0": [183, 427, 838, 447],
            "choice-0-label": [187, 431, 347, 445],
            "choice-1": [183, 449, 838, 469],
            "choice-1-label": [186, 453, 479, 468],
            "ok": [183, 479, 838, 499],
            "ok-label": [501, 483, 520, 495],
        }.items():
            with self.subTest(element=identity):
                self.assertEqual(elements[identity]["bounds"], bounds)
        self.assertEqual(elements["dialog"]["measurement"], "painted-composite-component")

    def test_selection_moves_between_same_measured_options(self):
        first, reopened, selected = self.output["checkpoints"]
        self.assertEqual(first["locations"], reopened["locations"])
        before = {row["id"]: row for row in first["locations"]["elements"]}
        after = {row["id"]: row for row in selected["locations"]["elements"]}
        for identity in before.keys() - {"choice-highlight"}:
            with self.subTest(element=identity):
                self.assertEqual(before[identity]["bounds"], after[identity]["bounds"])
        self.assertEqual(before["choice-highlight"]["parent"], "choice-0")
        self.assertEqual(before["choice-highlight"]["bounds"], [183, 427, 838, 447])
        self.assertEqual(after["choice-highlight"]["parent"], "choice-1")
        self.assertEqual(after["choice-highlight"]["bounds"], [183, 449, 838, 469])

    def test_element_outside_parent_is_rejected(self):
        invalid = deepcopy(self.output)
        notice = invalid["checkpoints"][0]["locations"]
        ink = next(row for row in notice["elements"] if row["id"] == "ok-label")
        ink["bounds"] = [10, 10, 20, 20]
        with self.assertRaises(ProtocolError):
            contract.validate_output(invalid)


if __name__ == "__main__":
    unittest.main()
