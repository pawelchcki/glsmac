"""Asset-free integrity, carryover and controlled contrasts for the economy chain."""
import hashlib
from pathlib import Path
import unittest

from chained_scenarios import economy_original as adapter
from compare import read_json, validate_observations
from generate_chained_scenarios_economy import generate
from protocol import ProtocolError

ROOT = Path(__file__).resolve().parent
STEPS = ("switch_quote", "switch_payment", "policy_ratings", "hurry_quote", "hurry_payment",
         "energy_split", "energy_facilities", "energy_final", "support", "radius_scan",
         "minerals", "psych")


class EconomyChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(ROOT / "cases/chained-scenarios-economy.json")
        cls.record = read_json(ROOT / "observations/smacx-gog-2.0-chained-scenarios-economy.json")
        cls.results = validate_observations(cls.record, cls.suite)

    def test_exact_generator_and_provenance(self):
        self.assertEqual(self.suite, generate())
        self.assertEqual(len(self.results), 432)
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["executable_sha256"],
                         "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf")
        self.assertEqual(ref["engine_version"], "2.1.4")
        self.assertEqual(ref["pefile_version"], "2024.8.26")
        for field, path in (("adapter_sha256", Path(adapter.__file__)),
                            ("runner_sha256", ROOT / "base_lifecycle/runtime.py"),
                            ("runtime_sha256", ROOT / "unicorn_runtime.py")):
            self.assertEqual(ref[field], hashlib.sha256(path.read_bytes()).hexdigest())

    def test_inputs(self):
        for case in self.suite["cases"]:
            adapter.validate_case(case)
        case = self.suite["cases"][0]
        for field, bad in (("models", [False, 0, 0, 0]), ("difficulty", True),
                           ("payment", 32.0), ("facilities", {}), ("units", ["other"])):
            with self.subTest(field=field), self.assertRaises(ProtocolError):
                adapter.validate_case({**case, "input": {**case["input"], field: bad}})

    def test_sequence_and_carryover(self):
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                rows = self.results[case["id"]]["checkpoints"]
                self.assertEqual(tuple(row["step"] for row in rows), STEPS)
                switch, paid, policy, hurry, confirmed, split, _, final, support, _, minerals, psych = rows
                self.assertEqual(switch["cost"], paid["ledger"])
                self.assertEqual(switch["treasury"] - paid["ledger"], paid["treasury"])
                self.assertEqual(paid["pending_models"], case["input"]["models"])
                self.assertEqual(policy["current_models"], [0] * 4)
                self.assertEqual(len(policy["ratings"]), 11)
                self.assertEqual(hurry["treasury"], paid["treasury"])
                if case["input"]["payment"] == "full":
                    self.assertEqual(confirmed["treasury"], hurry["treasury"] - hurry["cost"])
                    self.assertEqual(confirmed["minerals"], hurry["target"])
                self.assertEqual(split["intake"], case["input"]["intake"])
                self.assertEqual(support["upkeep"], minerals["consumption"])
                self.assertEqual(len(support["unit_flags"]), len(case["input"]["units"]))
                self.assertEqual(final["psych"], psych["spending"])
                self.assertEqual(len(psych["rows"]), 5)
                self.assertEqual(psych["rows"][-1], psych["final"])

    def test_treasury_and_policy_contrasts(self):
        # Same base, garrison, slider, opening treasury and hurry confirmation.
        def project(policy):
            rows = self.results[f"econ-{policy}-d4-32-tree_node-e18-u6"]["checkpoints"]
            return (rows[1]["treasury"], rows[3]["target"], rows[4]["treasury"], rows[4]["minerals"],
                    rows[5]["inefficiency"], rows[8]["upkeep"], rows[10]["eco_damage"], rows[11]["final"])

        self.assertEqual(project("0000"), (120, 120, 88, 12, 4, 4, 56, [1, 5, 0]))
        self.assertEqual(project("0100"), (88, 96, 56, 12, 9, 4, 93, [1, 5, 0]))
        self.assertEqual(project("0110"), (12, 108, 0, 7, 4, 5, 74, [2, 5, 0]))
        self.assertEqual(project("1001"), (12, 120, 0, 7, 3, 2, 19, [1, 5, 0]))

    def test_facilities_carry_into_psych_and_ecology(self):
        def project(facilities):
            key = f"econ-0000-d4-32-{facilities}-e18-u6"
            rows = self.results[key]["checkpoints"]
            return (rows[6]["economy"], rows[6]["psych"], rows[6]["labs"], rows[9]["terraform_weight"],
                    rows[10]["eco_damage"], rows[11]["final"])

        self.assertEqual(project("bare"), (8, 1, 5, 240, 83, [0, 5, 0]))
        self.assertEqual(project("bank_theatre"), (12, 2, 5, 240, 83, [1, 3, 0]))
        self.assertEqual(project("tree_node"), (12, 2, 8, 120, 56, [1, 5, 0]))


if __name__ == "__main__":
    unittest.main()
