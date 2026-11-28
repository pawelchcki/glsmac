"""Validate original retirement of a built design with a nonempty production queue."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_queued_retirement_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-queued-retirement.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-queued-retirement.json"


class WorkshopQueuedRetirementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.case, = suite["cases"]
        cls.output = validate_observations(cls.record, suite)[cls.case["id"]]
        cls.points = {point["action"]: point for point in cls.output["trace"]}

    def elements(self, action):
        return {row["id"]: row for row in self.points[action]["locations"]["elements"]}

    def test_record_matches_the_original_built_fixture_twice(self):
        contract.validate_case(self.case)
        contract.validate_output(self.output)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        self.assertEqual(len(self.points), 21)
        self.assertEqual(sum(len(point["locations"]["elements"]) for point in self.points.values()), 608)
        prior = read_json(UI / "observations/smacx-gog-2.0-design-workshop-built-retirement.json")
        self.assertEqual(self.points["built"]["world"], prior["observations"][0]["output"]["trace"][0]["world"])

    def test_real_insertions_build_the_waiting_queue_and_advance_separate_focus(self):
        actions = ("open-queue", "insert-laser", "insert-scout", "insert-pod")
        for action, waiting, focus, selected in zip(
            actions, ([], [64], [64, 2], [64, 2, 0]), (1, 2, 3, 4), (2, 0, 1, 2), strict=True,
        ):
            with self.subTest(action=action):
                point = self.points[action]
                self.assertEqual(point["queue"], {"size": len(waiting), "current": 64, "waiting": waiting})
                self.assertEqual(point["picker"]["selected_index"], selected)
                layout = self.elements(action)
                self.assertTrue(layout[f"waiting-{focus}"]["selected"])
                self.assertTrue(layout[f"option-{selected}"]["selected"])
        layout = self.elements("insert-pod")
        self.assertEqual(layout["waiting-1"]["bounds"], [149, 601, 231, 612])
        self.assertEqual(layout["waiting-1"]["label"], "1. LASER SQUAD")
        self.assertEqual(layout["waiting-4-highlight"]["bounds"], [148, 640, 233, 654])
        self.assertEqual(self.points["accept-queue"]["queue"], self.points["insert-pod"]["queue"])

    def test_queue_picker_measures_all_cells_and_footer_controls(self):
        expected_bounds = ([203, 505, 303, 525], [306, 505, 406, 525], [409, 505, 509, 525],
                           [512, 505, 612, 525], [615, 505, 715, 525], [718, 505, 818, 525])
        for action, offered in (("open-queue", [64, 2, 0, 69]), ("reopen-queue", [2, 0, 69])):
            with self.subTest(action=action):
                layout = self.elements(action)
                cells = [row for row in layout.values() if row["role"] == "option"]
                self.assertEqual(len(cells), 20)
                self.assertEqual([row["native_id"] for row in cells if row["occupied"]], offered)
                for name, bounds in zip(contract.FOOTER, expected_bounds, strict=True):
                    self.assertEqual(layout[f"queue-{name}"]["bounds"], bounds)
                    self.assertEqual(layout[f"queue-{name}-label"]["label"], name.upper())

    def test_retire_removes_only_the_matching_queue_entry_and_switches_current_project(self):
        got = self.points["confirm-retire"]
        self.assertEqual(self.points["highlight-retire"]["queue"], {"size": 3, "current": 64, "waiting": [64, 2, 0]})
        self.assertTrue(self.elements("request-retire")["decline"]["selected"])
        self.assertTrue(self.elements("highlight-retire")["confirm"]["selected"])
        self.assertEqual(got["queue"], {"size": 2, "current": -69, "waiting": [2, 0]})
        self.assertIsNone(got["design"])
        self.assertEqual([u["runtime_id"] for u in got["world"]["units"] if u["owner"] == 1], [0])
        self.assertEqual(got["human_base"]["raw_minerals"], 0)
        self.assertEqual(got["energy"], self.points["built"]["energy"])
        self.assertEqual(len(got["rival_queues"]), 6)
        self.assertEqual(got["rival_queues"], self.points["built"]["rival_queues"])

    def test_reopening_the_city_and_picker_preserves_painted_rows(self):
        layout = self.elements("reopen-city")
        self.assertEqual(layout["base-project"]["label"], "STOCKPILE ENERGY")
        self.assertEqual(layout["base-project"]["bounds"], [36, 643, 101, 666])
        self.assertEqual([layout[f"waiting-{i}"]["label"] for i in (1, 2, 3)],
                         ["1. SCOUT PATROL", "2. COLONY POD", "3. EMPTY SLOT"])
        reopened = self.elements("reopen-queue")
        self.assertTrue(reopened["waiting-3"]["selected"])
        self.assertEqual(reopened["waiting-3-highlight"]["bounds"], [148, 626, 233, 640])
        self.assertEqual(self.points["cancel-reopened"]["queue"], self.points["confirm-retire"]["queue"])
        self.assertEqual(self.elements("finish-map")["map-project"]["label"], "STOCKPILE ENERGY")

    def test_reject_unobserved_promotion_reorder_or_rival_queue_change(self):
        for field in ("project", "waiting", "rival"):
            with self.subTest(field=field):
                changed = deepcopy(self.output)
                point = changed["trace"][-1]
                if field == "project":
                    point["human_base"]["project_id"] = 2
                elif field == "waiting":
                    point["queue"]["waiting"].reverse()
                else:
                    point["rival_queues"][0]["waiting"].append(1)
                with self.assertRaises(ProtocolError):
                    contract.validate_output(changed)


if __name__ == "__main__":
    unittest.main()
