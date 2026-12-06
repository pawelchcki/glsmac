"""Asset-free checks on Classic policy, treasury and base-economy carryover."""

from pathlib import Path
import unittest

from compare import read_json, validate_observations
from test_chained_scenarios_economy_original import STEPS

ROOT = Path(__file__).resolve().parent


class ClassicEconomyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/classic-smac-chain-economy.json")
        record = read_json(ROOT / "observations/smac-gog-classic-chain-economy.json")
        cls.outputs = validate_observations(record, cls.suite)

    def test_payments_consume_the_same_treasury(self):
        self.assertEqual(len(self.outputs), 432)
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                rows = self.outputs[case["id"]]["checkpoints"]
                self.assertEqual(tuple(r["step"] for r in rows), STEPS)
                switch, paid, policy, hurry, confirmed = rows[:5]
                self.assertEqual(paid["ledger"], switch["cost"])
                self.assertEqual(switch["treasury"] - paid["treasury"], paid["ledger"])
                self.assertEqual(hurry["treasury"], paid["treasury"])
                self.assertEqual(paid["pending_models"], case["input"]["models"])
                self.assertEqual(policy["current_models"], [0] * 4)
                self.assertEqual(len(policy["ratings"]), 11)
                partial = case["input"]["payment"] == 32
                self.assertIs(confirmed["partial"], partial)
                debit = hurry["treasury"] - confirmed["treasury"]
                if partial:
                    self.assertEqual(debit, min(32, hurry["treasury"]))
                    self.assertLess(confirmed["minerals"], hurry["target"])
                else:
                    self.assertEqual(debit, hurry["cost"])
                    self.assertEqual(confirmed["minerals"], hurry["target"])

    def test_support_and_energy_flow_into_minerals_and_citizens(self):
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                rows = self.outputs[case["id"]]["checkpoints"]
                split, _, final, support, _, minerals, psych = rows[5:]
                self.assertEqual(split["intake"], case["input"]["intake"])
                self.assertEqual(support["upkeep"], minerals["consumption"])
                self.assertEqual(len(support["unit_flags"]), len(case["input"]["units"]))
                self.assertEqual(final["psych"], psych["spending"])
                self.assertEqual(len(psych["rows"]), 5)
                self.assertEqual(psych["rows"][-1], psych["final"])

    def test_selected_policy_changes_both_hurry_and_upkeep(self):
        def outcomes(policy):
            rows = self.outputs[f"econ-{policy}-d4-32-tree_node-e18-u6"]["checkpoints"]
            return (rows[1]["treasury"], rows[4]["treasury"], rows[4]["minerals"],
                    rows[8]["upkeep"], rows[10]["surplus"], rows[10]["eco_damage"], rows[11]["final"])

        self.assertEqual(outcomes("0000"), (120, 88, 12, 4, 28, 56, [1, 5, 0]))
        self.assertEqual(outcomes("0110"), (12, 0, 7, 5, 27, 74, [2, 5, 0]))
