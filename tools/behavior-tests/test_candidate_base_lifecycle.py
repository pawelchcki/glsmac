"""Unit tests for the clean-room C++23 base-lifecycle candidate probe harness."""

from copy import deepcopy
import os
from pathlib import Path
import shlex
import shutil
import sys
import unittest

import compare
import candidate_base_lifecycle
from protocol import ProtocolError


DIRECTORY = Path(__file__).resolve().parent

PRIMARY_SUITES = (
    ("base_lifecycle.orbital_output.v1", "cases/base-lifecycle-satellites.json", "observations/smacx-gog-2.0-base-lifecycle-satellites.json"),
    ("base_lifecycle.specialists.v1", "cases/base-lifecycle-specialists.json", "observations/smacx-gog-2.0-base-lifecycle-specialists.json"),
    ("base_lifecycle.ranked_commerce.v1", "cases/base-lifecycle-commerce.json", "observations/smacx-gog-2.0-base-lifecycle-commerce.json"),
    ("base_lifecycle.capture.v1", "cases/base-lifecycle-capture.json", "observations/smacx-gog-2.0-base-lifecycle-capture.json"),
    ("base_lifecycle.growth_and_upkeep.v1", "cases/base-lifecycle-growth.json", "observations/smacx-gog-2.0-base-lifecycle-growth.json"),
    ("base.nutrient_growth_decision.v1", "cases/units-facilities-growth.json", "observations/smacx-gog-2.0-units-facilities-growth.json"),
    ("base.facility_upkeep.v1", "cases/units-facilities-upkeep.json", "observations/smacx-gog-2.0-units-facilities-upkeep.json"),
    ("unit.base_production_quote.v1", "cases/units-facilities-production.json", "observations/smacx-gog-2.0-units-facilities-production.json"),
)

HELDOUT_SUITE = (
    "cases/heldout-v2-base-lifecycle.json",
    "observations/smacx-gog-2.0-heldout-v2-base-lifecycle.json",
)


class CandidateBaseLifecycleInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {}
        cls.sub_examples = {}
        cls.suites = {}
        cls.observations = {}
        for algorithm, cases_rel, obs_rel in PRIMARY_SUITES:
            suite = compare.read_json(DIRECTORY / cases_rel)
            record = compare.read_json(DIRECTORY / obs_rel)
            cls.suites[algorithm] = suite["cases"]
            cls.observations[algorithm] = {row["id"]: row["output"] for row in record["observations"]}
            cls.examples[algorithm] = suite["cases"][0]["input"]

        # Collect distinct sub-schemas for multi-mode algorithms.
        for case in cls.suites["base_lifecycle.growth_and_upkeep.v1"]:
            op = case["input"]["operation"]
            cls.sub_examples.setdefault(("base_lifecycle.growth_and_upkeep.v1", op), case["input"])
        for case in cls.suites["base.facility_upkeep.v1"]:
            mode = "availability" if "query" in case["input"] else "upkeep"
            cls.sub_examples.setdefault(("base.facility_upkeep.v1", mode), case["input"])
        for case in cls.suites["unit.base_production_quote.v1"]:
            mode = "custom" if case["input"]["unit_id"] >= 64 else "fixed"
            cls.sub_examples.setdefault(("unit.base_production_quote.v1", mode), case["input"])

        heldout_cases = compare.read_json(DIRECTORY / HELDOUT_SUITE[0])
        heldout_obs = compare.read_json(DIRECTORY / HELDOUT_SUITE[1])
        cls.heldout_cases = heldout_cases["cases"]
        cls.heldout_observations = {row["id"]: row["output"] for row in heldout_obs["observations"]}

    def test_all_eight_contracts_have_strict_field_validation(self):
        self.assertEqual(set(self.examples), set(candidate_base_lifecycle.ALGORITHMS))
        targets = [(algo, data) for algo, data in self.examples.items()]
        targets.extend((algo, data) for (algo, _), data in self.sub_examples.items())
        for algorithm, data in targets:
            with self.subTest(algorithm=algorithm, keys=sorted(data)):
                self.assertTrue(candidate_base_lifecycle.encode_input(algorithm, data).endswith("\n"))
                extra = deepcopy(data)
                extra["unexpected"] = 0
                with self.assertRaises(ProtocolError):
                    candidate_base_lifecycle.encode_input(algorithm, extra)
                missing = deepcopy(data)
                del missing[next(iter(missing))]
                with self.assertRaises(ProtocolError):
                    candidate_base_lifecycle.encode_input(algorithm, missing)

    def test_integer_and_boolean_fields_reject_wrong_types(self):
        for algorithm, data in self.examples.items():
            for key, value in data.items():
                if type(value) is int:
                    for replacement in (False, True, float(value), str(value)):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement), self.assertRaises(ProtocolError):
                            candidate_base_lifecycle.encode_input(algorithm, changed)
                elif type(value) is bool:
                    for replacement in (0, 1, "true", None):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement), self.assertRaises(ProtocolError):
                            candidate_base_lifecycle.encode_input(algorithm, changed)

    def test_orbital_output_validation(self):
        algo = "base_lifecycle.orbital_output.v1"
        invalid = [
            ("owner", 0), ("owner", 8),
            ("base_slot", -1), ("base_slot", 8),
            ("population", 0), ("population", 128),
            ("space_elevator", "owned"),
            ("cloudbase_academy", "absent"),
            ("satellites", {"nutrient": -1, "mineral": 0, "energy": 0, "defense": 0}),
            ("satellites", {"nutrient": 1025, "mineral": 0, "energy": 0, "defense": 0}),
            ("satellites", {"nutrient": 0, "mineral": 0, "energy": 0}),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_base_lifecycle.encode_input(algo, changed)

    def test_specialists_validation(self):
        algo = "base_lifecycle.specialists.v1"
        invalid = [
            ("known_techs", [99]),
            ("known_techs", [10, 10]),
            ("known_techs", [True]),
            ("population", 0), ("population", 128),
            ("minimum_size", 0), ("minimum_size", 17),
            ("overflow", -1), ("overflow", 128),
            ("difficulty", -1), ("difficulty", 6),
            ("social_talent", -9), ("social_talent", 9),
            ("edited_slot", -1), ("edited_slot", 127), ("edited_slot", True),
            ("jobs", ["doctor"] * 17),
            ("jobs", ["scientist"]),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_base_lifecycle.encode_input(algo, changed)

    def test_ranked_commerce_validation(self):
        algo = "base_lifecycle.ranked_commerce.v1"
        invalid = [
            ("bases", []),
            ("bases", [[0, 10]]),
            ("bases", [[1, -1]]),
            ("current_base", -1), ("current_base", 2),
            ("convoy_energy", -1), ("convoy_energy", 1025),
            ("commerce_tech_count", -1), ("commerce_tech_count", 9),
            ("governor", -2), ("governor", 8),
            ("trade_passes", -1), ("trade_repeals", -1),
            ("empath_guild_base", -2), ("planetary_energy_grid_base", 32),
            ("factions", []),
            ("relations", [{"peer": 2, "forward": "war", "reverse": "none", "atrocity_victim": False}]),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_base_lifecycle.encode_input(algo, changed)

    def test_capture_validation(self):
        algo = "base_lifecycle.capture.v1"
        invalid = [
            ("population", 0), ("population", 128),
            ("other_base_pops", [1, 2, 3]), ("other_base_pops", [0]),
            ("defender_credits", -100001), ("captor_credits", -1),
            ("market_reserve", -1), ("market_deadline", -1),
            ("facilities", [2, 2]), ("facilities", [5, 3]), ("facilities", [42]),
            ("rng_seed", -1), ("rng_seed", 4294967296),
            ("objective", "capital"),
            ("shared_techs", -1), ("defender_only_techs", 65),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_base_lifecycle.encode_input(algo, changed)

    def test_growth_and_upkeep_validation(self):
        algo = "base_lifecycle.growth_and_upkeep.v1"
        bad_op = deepcopy(self.examples[algo])
        bad_op["operation"] = "unknown"
        with self.assertRaises(ProtocolError):
            candidate_base_lifecycle.encode_input(algo, bad_op)

        hap = deepcopy(self.sub_examples[(algo, "happiness")])
        hap["population"] = 4
        hap["talents"] = 5
        with self.assertRaises(ProtocolError):
            candidate_base_lifecycle.encode_input(algo, hap)

        stock = deepcopy(self.sub_examples[(algo, "stockpile")])
        stock["energy_grid"] = "local"
        with self.assertRaises(ProtocolError):
            candidate_base_lifecycle.encode_input(algo, stock)

        col = deepcopy(self.sub_examples[(algo, "colony")])
        col["difficulty"] = 6
        with self.assertRaises(ProtocolError):
            candidate_base_lifecycle.encode_input(algo, col)

    def test_nutrient_growth_decision_validation(self):
        algo = "base.nutrient_growth_decision.v1"
        invalid = [
            ("population", 0), ("population", 128),
            ("hab_limit", 0), ("dome_limit", 65),
            ("population_rule", -9), ("population_rule", 9),
            ("ascetic_virtues", "unbuilt"),
            ("cloning_vats", "own"),
            ("state", "revolt"),
            ("intake", -1),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[algo])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_base_lifecycle.encode_input(algo, changed)

    def test_facility_upkeep_and_availability_validation(self):
        algo = "base.facility_upkeep.v1"
        upkeep = self.sub_examples[(algo, "upkeep")]
        for key, value in (
            ("owner", 0), ("base_id", 8), ("best_reactor", 5), ("difficulty", 6),
            ("project", "own"), ("credits", -1), ("current_item", -42), ("industry", 6),
            ("facilities", [{"id": 5, "upkeep": 1, "cost_rows": 4}, {"id": 5, "upkeep": 1, "cost_rows": 4}]),
            ("bonuses", [{"kind": "discount", "facility": 7}]),
        ):
            changed = deepcopy(upkeep)
            changed[key] = value
            with self.subTest(mode="upkeep", key=key, value=value), self.assertRaises(ProtocolError):
                candidate_base_lifecycle.encode_input(algo, changed)

        avail = self.sub_examples[(algo, "availability")]
        for key, value in (
            ("query", "other"), ("facility", 0), ("facility", 42),
            ("prerequisite", "missing"), ("site", "river"),
            ("project", "cloning_vats"), ("host", "ours"),
            ("queue_count", 1),
        ):
            changed = deepcopy(avail)
            changed[key] = value
            with self.subTest(mode="availability", key=key, value=value), self.assertRaises(ProtocolError):
                candidate_base_lifecycle.encode_input(algo, changed)

    def test_production_quote_validation(self):
        algo = "unit.base_production_quote.v1"
        fixed = self.sub_examples[(algo, "fixed")]
        for key, value in (("unit_id", -1), ("base_id", 8), ("stored_rows", 256), ("plan", 15), ("offense", -2)):
            changed = deepcopy(fixed)
            changed[key] = value
            with self.subTest(mode="fixed", key=key, value=value), self.assertRaises(ProtocolError):
                candidate_base_lifecycle.encode_input(algo, changed)

        custom = self.sub_examples[(algo, "custom")]
        for key, value in (
            ("unit_id", 512), ("difficulty", 6), ("triad", 3),
            ("reactor", 0), ("component_cost", 33), ("surcharge_percent", 201),
        ):
            changed = deepcopy(custom)
            changed[key] = value
            with self.subTest(mode="custom", key=key, value=value), self.assertRaises(ProtocolError):
                candidate_base_lifecycle.encode_input(algo, changed)

    def test_unknown_contract_reports_unsupported_without_building(self):
        request = {"version": 1, "cases": [{"id": "unknown", "algorithm": "unknown.v1", "input": {}}]}
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_base_lifecycle.py")])
        response = compare.run_probe(command, request)
        self.assertEqual(response["results"][0]["status"], "unsupported")

    def test_native_parity_and_state_isolation_across_all_nine_suites(self):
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

        # Add held-out samples across every algorithm in heldout-v2-base-lifecycle.json.
        seen_heldout_algos = set()
        for case in self.heldout_cases:
            if case["algorithm"] not in seen_heldout_algos:
                seen_heldout_algos.add(case["algorithm"])
                mixed_cases.append({
                    "id": f"heldout-{case['id']}",
                    "algorithm": case["algorithm"],
                    "input": case["input"],
                })
                expected.append(self.heldout_observations[case["id"]])

        actual = candidate_base_lifecycle.run_cases(mixed_cases, "native")
        self.assertEqual(actual, expected)

    def test_wasm_parity_matches_native(self):
        emxx = os.environ.get("EMXX", "em++")
        if not (shutil.which(emxx) and shutil.which("node")):
            msg = f"em++ ({emxx!r}) and node required for WASM parity test"
            if os.environ.get("REQUIRE_WASM_CANDIDATE_TESTS") == "1":
                self.fail(msg)
            self.skipTest(msg)
        sample_cases = [self.suites[algo][0] for algo, _, _ in PRIMARY_SUITES]
        native = candidate_base_lifecycle.run_cases(sample_cases, "native")
        wasm = candidate_base_lifecycle.run_cases(sample_cases, "wasm")
        self.assertEqual(wasm, native)


if __name__ == "__main__":
    unittest.main()
