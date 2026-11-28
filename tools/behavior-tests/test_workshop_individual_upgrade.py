"""Validate original individual Upgrade Unit outcomes and painted controls."""

from copy import deepcopy
from pathlib import Path
import unittest

from compare import read_json, validate_observations
from protocol import ProtocolError
from ui import workshop_individual_upgrade_contract as contract


UI = Path(__file__).resolve().parent / "ui"
CASES = UI / "cases/design-workshop-individual-upgrade.json"
OBSERVATIONS = UI / "observations/smacx-gog-2.0-design-workshop-individual-upgrade.json"


class WorkshopIndividualUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suite = read_json(CASES)
        cls.record = read_json(OBSERVATIONS)
        cls.cases = {case["id"]: case for case in suite["cases"]}
        cls.outputs = validate_observations(cls.record, suite)
        cls.points = {name: {p["action"]: p for p in result["trace"]} for name, result in cls.outputs.items()}

    def elements(self, case, action):
        return {row["id"]: row for row in self.points[case][action]["locations"]["elements"]}

    def test_two_independent_matching_repeats_at_both_balances(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["reference"]["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        expected = {contract.NATURAL_CASE: (5, 64), contract.FUNDED_CASE: (9, 127)}
        for name, result in self.outputs.items():
            with self.subTest(case=name):
                contract.validate_case(self.cases[name])
                contract.validate_output(result, self.cases[name])
                trace = result["trace"]
                self.assertEqual((len(trace), sum(len(p["locations"]["elements"]) for p in trace)), expected[name])
        contract.validate_pair(self.outputs)

    def test_original_action_row_and_shortcut_are_measured(self):
        for case in self.cases:
            with self.subTest(case=case):
                root = self.elements(case, "open-menu")
                actions = self.elements(case, "open-action")
                self.assertFalse(root["action-header"]["selected"])
                self.assertTrue(actions["action-header"]["selected"])
                self.assertEqual(actions["upgrade-command"]["label"], "UPGRADE UNIT")
                self.assertEqual(actions["upgrade-command"]["tone"], "light")
                self.assertEqual(actions["upgrade-command"]["bounds"], [140, 301, 418, 321])
                self.assertEqual(actions["upgrade-shortcut"]["label"], "CTRL+U")
                self.assertEqual(actions["upgrade-shortcut"]["bounds"], [365, 305, 405, 317])

    def test_underfunded_original_shows_only_acknowledgment_and_preserves_state(self):
        case = contract.NATURAL_CASE
        notice = self.elements(case, "request-upgrade")
        self.assertEqual(notice["dialog"]["bounds"], [172, 255, 852, 546])
        self.assertEqual(notice["ok"]["bounds"], [182, 422, 840, 442])
        self.assertEqual(tuple(notice[f"line-{i}"]["label"] for i in range(3)), contract.NOTICE_LINES)
        self.assertFalse(any(r["role"] == "option" and r["parent"] == "dialog" for r in notice.values()))
        before, after = (self.points[case][action] for action in ("built", "acknowledge"))
        for key in ("world", "energy", "queue", "designs", "map_selection"):
            self.assertEqual(before[key], after[key])
        self.assertEqual(after["energy"]["1"], 14)

    def test_funded_default_decline_and_keyboard_reopen_confirmation(self):
        case = contract.FUNDED_CASE
        initial = self.points[case]["built"]
        for name, focus in (("request-upgrade", 0), ("reopen-quote", 0), ("highlight-confirm", 1)):
            with self.subTest(action=name):
                layout = self.elements(case, name)
                self.assertEqual(layout["dialog"]["bounds"], [173, 255, 850, 546])
                self.assertEqual(layout["choice-0"]["bounds"], [183, 420, 838, 440])
                self.assertEqual(layout["choice-1"]["bounds"], [183, 442, 838, 462])
                self.assertEqual(layout["ok"]["bounds"], [183, 472, 838, 492])
                self.assertTrue(layout[f"choice-{focus}"]["selected"])
                self.assertEqual(layout["choice-highlight"]["parent"], f"choice-{focus}")
                self.assertEqual(self.points[case][name]["world"], initial["world"])
        for key in ("world", "energy", "queue", "designs", "map_selection"):
            self.assertEqual(self.points[case]["decline"][key], initial[key])

    def test_confirm_changes_one_unit_and_spends_its_move_and_40_credits(self):
        case = contract.FUNDED_CASE
        confirmed = self.points[case]["confirm-upgrade"]
        self.assertIn(contract.UPGRADED_UNIT, confirmed["world"]["units"])
        self.assertEqual(confirmed["energy"]["1"], 74)
        self.assertEqual(confirmed["queue"], {"current": 66, "waiting": []})
        self.assertEqual(confirmed["designs"], contract.DESIGNS)
        self.assertEqual(confirmed["map_selection"], {"mode": 0, "unit_runtime_id": -1})
        layout = self.elements(case, "confirm-upgrade")
        self.assertEqual(layout["unit"]["label"], "LASER SQUAD")
        self.assertEqual(layout["stats"]["label"], "(2-2-1)")
        self.assertEqual(layout["map-project"]["label"], "LASER INFANTRY")
        self.assertEqual(layout["movement"]["label"], "ALREADY MOVED")
        self.assertEqual(layout["movement"]["bounds"], [14, 698, 112, 707])
        self.assertEqual(self.elements(case, "inspect-spent"), layout)
        self.assertEqual(self.points[case]["inspect-spent"]["world"], confirmed["world"])

    def test_reject_bulk_production_change_or_unobserved_movement_refund(self):
        case = contract.FUNDED_CASE
        for change in ("project", "movement", "rival"):
            with self.subTest(change=change):
                result = deepcopy(self.outputs[case])
                point = result["trace"][-1]
                if change == "project":
                    point["human_base"]["project_id"] = 65
                elif change == "movement":
                    unit = next(u for u in point["world"]["units"] if u["runtime_id"] == 7)
                    unit["movement_spent"] = 0
                else:
                    point["energy"]["4"] -= 1
                with self.assertRaises(ProtocolError):
                    contract.validate_output(result, self.cases[case])


if __name__ == "__main__":
    unittest.main()
