"""Unit tests for the clean-room C++23 chained scenarios candidate probe harness."""

from copy import deepcopy
import os
from pathlib import Path
import shlex
import shutil
import sys
import unittest

import compare
import candidate_chained_scenarios
from protocol import ProtocolError


DIRECTORY = Path(__file__).resolve().parent

CHAINED_SUITES = (
    (
        "chained_scenarios.economy.v1",
        "cases/chained-scenarios-economy.json",
        "observations/smacx-gog-2.0-chained-scenarios-economy.json",
        12,
    ),
    (
        "chained_scenarios.combat.v1",
        "cases/chained-scenarios-combat.json",
        "observations/smacx-gog-2.0-chained-scenarios-combat.json",
        9,
    ),
    (
        "chained_scenarios.diplomacy_council.v1",
        "cases/chained-scenarios-diplomacy-council.json",
        "observations/smacx-gog-2.0-chained-scenarios-diplomacy-council.json",
        32,
    ),
    (
        "chained_scenarios.base_lifecycle.v1",
        "cases/chained-scenarios-base-lifecycle.json",
        "observations/smacx-gog-2.0-chained-scenarios-base-lifecycle.json",
        15,
    ),
)


class CandidateChainedScenariosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {}
        cls.suites = {}
        cls.observations = {}
        for algorithm, cases_rel, obs_rel, _ in CHAINED_SUITES:
            suite = compare.read_json(DIRECTORY / cases_rel)
            record = compare.read_json(DIRECTORY / obs_rel)
            cls.suites[algorithm] = suite["cases"]
            cls.observations[algorithm] = {row["id"]: row["output"] for row in record["observations"]}
            cls.examples[algorithm] = suite["cases"][0]["input"]

    def test_all_four_contracts_have_strict_field_validation(self):
        self.assertEqual(set(self.examples), set(candidate_chained_scenarios.ALGORITHMS))
        for algorithm, data in self.examples.items():
            with self.subTest(algorithm=algorithm):
                self.assertTrue(candidate_chained_scenarios.encode_input(algorithm, data).endswith("\n"))
                extra = deepcopy(data)
                extra["unexpected"] = 0
                with self.assertRaises(ProtocolError):
                    candidate_chained_scenarios.encode_input(algorithm, extra)
                missing = deepcopy(data)
                del missing[next(iter(missing))]
                with self.assertRaises(ProtocolError):
                    candidate_chained_scenarios.encode_input(algorithm, missing)

    def test_integer_and_boolean_fields_reject_wrong_types(self):
        for algorithm, data in self.examples.items():
            for key, value in data.items():
                if type(value) is int:
                    for replacement in (False, True, float(value), str(value)):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement), \
                                self.assertRaises(ProtocolError):
                            candidate_chained_scenarios.encode_input(algorithm, changed)
                elif type(value) is bool:
                    for replacement in (0, 1, "true", None):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement), \
                                self.assertRaises(ProtocolError):
                            candidate_chained_scenarios.encode_input(algorithm, changed)

    def test_economy_validation(self):
        algo = "chained_scenarios.economy.v1"
        invalid = [
            ("models", [0, 0, 0]),
            ("models", [0, 0, 0, 2]),
            ("models", [0, -1, 0, 0]),
            ("models", [True, 0, 0, 0]),
            ("difficulty", -1),
            ("difficulty", 6),
            ("payment", "partial"),
            ("payment", -1),
            ("payment", 1_000_001),
            ("payment", True),
            ("facilities", "unknown"),
            ("intake", -1),
            ("intake", 12001),
            ("psych_tenths", -1),
            ("psych_tenths", 8),
            ("units", ["infantry"] * 17),
            ("units", ["probe_team"]),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_chained_scenarios.encode_input(algo, changed)

    def test_combat_validation(self):
        algo = "chained_scenarios.combat.v1"
        invalid = [
            ("attacker", "garrison"),
            ("attacker", 1),
            ("defenders", ["garrison"]),
            ("defenders", ["garrison", "rover"]),
            ("site", "ocean"),
            ("first_damage", -1),
            ("first_damage", 20),
            ("morale", -1),
            ("morale", 7),
            ("seed", -1),
            ("seed", 1 << 32),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_chained_scenarios.encode_input(algo, changed)

    def test_diplomacy_council_validation(self):
        algo = "chained_scenarios.diplomacy_council.v1"
        invalid = [
            ("treaty", "vendetta"),
            ("event", "minor"),
            ("prior_atrocities", -1),
            ("prior_atrocities", 101),
            ("charter_repeals", -1),
            ("charter_repeals", 11),
            ("friction_delta", -101),
            ("friction_delta", 101),
            ("proposal", -1),
            ("proposal", 10),
            ("target_population", 0),
            ("target_population", 128),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_chained_scenarios.encode_input(algo, changed)

    def test_base_lifecycle_validation(self):
        algo = "chained_scenarios.base_lifecycle.v1"
        invalid = [
            ("background", "moist"),
            ("land", "mine"),
            ("population", 0),
            ("population", 128),
            ("food_store", -1001),
            ("food_store", 10001),
            ("saved_specialists", -1),
            ("saved_specialists", 4),
            ("psych_tenths", -1),
            ("psych_tenths", 9),
            ("social_talent", -9),
            ("social_talent", 9),
            ("seed", -1),
            ("seed", 1 << 32),
            ("orbitals", -1),
            ("orbitals", 101),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_chained_scenarios.encode_input(algo, changed)

    def test_unknown_contract_reports_unsupported_without_building(self):
        request = {"version": 1, "cases": [{"id": "unknown", "algorithm": "unknown.v1", "input": {}}]}
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_chained_scenarios.py")])
        response = compare.run_probe(command, request)
        self.assertEqual(response["results"][0]["status"], "unsupported")

    def test_native_parity_and_state_isolation_across_all_four_suites(self):
        mixed_cases = []
        expected = []
        for algorithm, _, _, expected_checkpoints in CHAINED_SUITES:
            suite_cases = self.suites[algorithm]
            obs = self.observations[algorithm]
            picks = [suite_cases[0], suite_cases[len(suite_cases) // 2], suite_cases[-1], suite_cases[0]]
            for idx, case in enumerate(picks):
                mixed_cases.append({
                    "id": f"{algorithm}-{idx}",
                    "algorithm": algorithm,
                    "input": case["input"],
                })
                ref_output = obs[case["id"]]
                self.assertEqual(len(ref_output["checkpoints"]), expected_checkpoints)
                expected.append(ref_output)

        actual = candidate_chained_scenarios.run_cases(mixed_cases, "native")
        self.assertEqual(actual, expected)

    def test_full_native_parity_all_2208_scenarios(self):
        all_cases = []
        expected = []
        total_checkpoints = 0
        for algorithm, _, _, expected_checkpoints in CHAINED_SUITES:
            suite_cases = self.suites[algorithm]
            obs = self.observations[algorithm]
            for case in suite_cases:
                all_cases.append(case)
                ref_output = obs[case["id"]]
                self.assertEqual(len(ref_output["checkpoints"]), expected_checkpoints)
                total_checkpoints += expected_checkpoints
                expected.append(ref_output)

        self.assertEqual(len(all_cases), 2208)
        self.assertEqual(total_checkpoints, 39024)
        actual = candidate_chained_scenarios.run_cases(all_cases, "native")
        self.assertEqual(actual, expected)

    def test_wasm_parity_matches_native(self):
        emxx = os.environ.get("EMXX", "em++")
        if not (shutil.which(emxx) and shutil.which("node")):
            msg = f"em++ ({emxx!r}) and node required for WASM parity test"
            if os.environ.get("REQUIRE_WASM_CANDIDATE_TESTS") == "1":
                self.fail(msg)
            self.skipTest(msg)
        sample_cases = [self.suites[algo][0] for algo, _, _, _ in CHAINED_SUITES]
        native = candidate_chained_scenarios.run_cases(sample_cases, "native")
        wasm = candidate_chained_scenarios.run_cases(sample_cases, "wasm")
        self.assertEqual(wasm, native)


if __name__ == "__main__":
    unittest.main()
