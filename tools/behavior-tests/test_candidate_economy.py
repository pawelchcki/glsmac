"""Unit tests for the clean-room C++23 economy candidate probe harness."""

from copy import deepcopy
import os
from pathlib import Path
import shlex
import shutil
import sys
import unittest

import compare
import candidate_economy
from protocol import ProtocolError


DIRECTORY = Path(__file__).resolve().parent

PRIMARY_SUITES = (
    ("economy.base_hurry.v1", "cases/economy-hurry.json", "observations/smacx-gog-2.0-economy-hurry.json"),
    ("economy.stock_social_ratings_and_upheaval.v1", "cases/economy-social.json", "observations/smacx-gog-2.0-economy-social.json"),
    ("economy.base_energy_allocation.v1", "cases/economy-energy.json", "observations/smacx-gog-2.0-economy-energy.json"),
    ("economy.base_eco_damage.v1", "cases/economy-ecology.json", "observations/smacx-gog-2.0-economy-ecology.json"),
    ("economy.garrison_support_psych.v1", "cases/economy-garrison.json", "observations/smacx-gog-2.0-economy-garrison.json"),
)


class CandidateEconomyInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {}
        cls.suites = {}
        cls.observations = {}
        for algorithm, cases_rel, obs_rel in PRIMARY_SUITES:
            suite = compare.read_json(DIRECTORY / cases_rel)
            record = compare.read_json(DIRECTORY / obs_rel)
            cls.suites[algorithm] = suite["cases"]
            cls.observations[algorithm] = {row["id"]: row["output"] for row in record["observations"]}
            cls.examples[algorithm] = suite["cases"][0]["input"]

    def test_all_five_economy_contracts_have_strict_field_validation(self):
        self.assertEqual(set(self.examples), set(candidate_economy.ALGORITHMS))
        for algorithm, data in self.examples.items():
            with self.subTest(algorithm=algorithm):
                self.assertTrue(candidate_economy.encode_input(algorithm, data).endswith("\n"))
                extra = deepcopy(data)
                extra["unexpected"] = 0
                with self.assertRaises(ProtocolError):
                    candidate_economy.encode_input(algorithm, extra)
                missing = deepcopy(data)
                del missing[next(iter(missing))]
                with self.assertRaises(ProtocolError):
                    candidate_economy.encode_input(algorithm, missing)

    def test_integer_and_boolean_fields_reject_wrong_types(self):
        for algorithm, data in self.examples.items():
            for key, value in data.items():
                if type(value) is int:
                    for replacement in (False, True, float(value), str(value)):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement), self.assertRaises(ProtocolError):
                            candidate_economy.encode_input(algorithm, changed)
                elif type(value) is bool:
                    for replacement in (0, 1, "true", None):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement), self.assertRaises(ProtocolError):
                            candidate_economy.encode_input(algorithm, changed)

    def test_hurry_bounds_and_payment_validation(self):
        algo = "economy.base_hurry.v1"
        invalid = [
            ("item", -134), ("item", 512),
            ("cost_rows", 0), ("cost_rows", 33),
            ("minerals", -1), ("minerals", 1025),
            ("industry", -9), ("industry", 9),
            ("map_size_level", -1), ("map_size_level", 5),
            ("faction_id", 0), ("faction_id", 8),
            ("difficulty", -1), ("difficulty", 6),
            ("early_threshold", -1), ("early_threshold", 41),
            ("faction_hurry_percent", 9), ("faction_hurry_percent", 301),
            ("credits", -1), ("credits", 1_000_001),
            ("payment", "partial"), ("payment", -1), ("payment", 1_000_001), ("payment", True),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_economy.encode_input(algo, changed)

    def test_social_bounds_and_faction_validation(self):
        algo = "economy.stock_social_ratings_and_upheaval.v1"
        invalid = [
            ("faction", "unknown"), ("faction", 1),
            ("current", [0, 0, 0]), ("current", [0, 0, 0, 4]), ("current", [0, -1, 0, 0]), ("current", [True, 0, 0, 0]),
            ("proposed", [0, 0, 0, 0, 0]), ("proposed", [0, 4, 0, 0]),
            ("difficulty", -1), ("difficulty", 6),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_economy.encode_input(algo, changed)

    def test_energy_bounds_parity_sliders_and_facilities_validation(self):
        algo = "economy.base_energy_allocation.v1"
        invalid = [
            ("width", 14), ("width", 258), ("width", 33),
            ("base_xy", [1, 4]), ("base_xy", [64, 0]), ("base_xy", [0, 128]), ("base_xy", [0]),
            ("hq_xy", [3, 4]), ("hq_xy", [0, 129]), ("hq_xy", "none"),
            ("faction_id", 0), ("faction_id", 8),
            ("efficiency", -7), ("efficiency", 9),
            ("intake", -1), ("intake", 12001),
            ("convoy_in", -1), ("convoy_in", 129),
            ("convoy_out", -1), ("convoy_out", 129),
            ("psych_tenths", 11), ("labs_tenths", -1),
            ("facilities", ["unknown_building"]),
            ("facilities", ["energy_bank", "energy_bank"]),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_economy.encode_input(algo, changed)

        over_ten = deepcopy(self.examples[algo])
        over_ten["psych_tenths"] = 6
        over_ten["labs_tenths"] = 5
        with self.assertRaises(ProtocolError):
            candidate_economy.encode_input(algo, over_ten)

    def test_ecology_bounds_tiles_and_facilities_validation(self):
        algo = "economy.base_eco_damage.v1"
        invalid = [
            ("minerals", -1), ("minerals", 201),
            ("clean_mineral_modifier", -1), ("clean_mineral_modifier", 65),
            ("planet", -7), ("planet", 7),
            ("difficulty", -1), ("difficulty", 6),
            ("native_life", -1), ("native_life", 3),
            ("tech_ranking", -1), ("tech_ranking", 181),
            ("transcendent_techs", -1), ("transcendent_techs", 90),
            ("convoy_in", 17), ("convoy_out", 17), ("unit_upkeep", 33),
            ("facilities", ["bad_fac"]),
            ("facilities", ["tree_farm", "tree_farm"]),
            ("tiles", [{"slot": 0, "worked": False, "items": []}, {"slot": 0, "worked": True, "items": []}]),
            ("tiles", [{"slot": 21, "worked": False, "items": []}]),
            ("tiles", [{"slot": 0, "worked": 1, "items": []}]),
            ("tiles", [{"slot": 0, "worked": False, "items": ["road", "road"]}]),
            ("tiles", [{"slot": 0, "worked": False, "items": ["monolith"]}]),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_economy.encode_input(algo, changed)

        too_many_transcend = deepcopy(self.examples[algo])
        too_many_transcend["tech_ranking"] = 10
        too_many_transcend["transcendent_techs"] = 11
        with self.assertRaises(ProtocolError):
            candidate_economy.encode_input(algo, too_many_transcend)

    def test_garrison_bounds_units_and_facilities_validation(self):
        algo = "economy.garrison_support_psych.v1"
        invalid = [
            ("population", 0), ("population", 17),
            ("support", -7), ("support", 7),
            ("police", -7), ("police", 7),
            ("talent", -5), ("talent", 5),
            ("difficulty", -1), ("difficulty", 6),
            ("psych", -1), ("psych", 81),
            ("faction_base_count", 0), ("faction_base_count", 97),
            ("units", ["infantry"] * 17),
            ("units", ["probe_team"]),
            ("facilities", ["recreation_commons", "recreation_commons"]),
            ("facilities", ["energy_bank"]),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_economy.encode_input(algo, changed)

    def test_unknown_contract_reports_unsupported_without_building(self):
        request = {"version": 1, "cases": [{"id": "unknown", "algorithm": "unknown.v1", "input": {}}]}
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_economy.py")])
        response = compare.run_probe(command, request)
        self.assertEqual(response["results"][0]["status"], "unsupported")

    def test_native_parity_and_state_isolation_across_all_five_contracts(self):
        mixed_cases = []
        expected = []
        for algorithm, _, _ in PRIMARY_SUITES:
            suite_cases = self.suites[algorithm]
            obs = self.observations[algorithm]
            picks = [suite_cases[0], suite_cases[len(suite_cases) // 2], suite_cases[-1], suite_cases[0]]
            for idx, case in enumerate(picks):
                mixed_cases.append({
                    "id": f"{algorithm}-{idx}",
                    "algorithm": algorithm,
                    "input": case["input"],
                })
                expected.append(obs[case["id"]])

        actual = candidate_economy.run_cases(mixed_cases, "native")
        self.assertEqual(actual, expected)

    def test_wasm_parity_matches_native(self):
        emxx = os.environ.get("EMXX", "em++")
        if not (shutil.which(emxx) and shutil.which("node")):
            msg = f"em++ ({emxx!r}) and node required for WASM parity test"
            if os.environ.get("REQUIRE_WASM_CANDIDATE_TESTS") == "1":
                self.fail(msg)
            self.skipTest(msg)
        sample_cases = [self.suites[algo][0] for algo, _, _ in PRIMARY_SUITES]
        native = candidate_economy.run_cases(sample_cases, "native")
        wasm = candidate_economy.run_cases(sample_cases, "wasm")
        self.assertEqual(wasm, native)


if __name__ == "__main__":
    unittest.main()
