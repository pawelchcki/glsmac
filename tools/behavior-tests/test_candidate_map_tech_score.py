"""Unit tests for the map/climate/pod, AI tech valuation/selection, and faction action/score candidate."""

from copy import deepcopy
from pathlib import Path
import shlex
import sys
import unittest

import candidate_map_tech_score as candidate
import compare
from protocol import ProtocolError


DIRECTORY = Path(__file__).resolve().parent

PRIMARY_SUITES = (
    ("cases/world-faction-actions.json", "observations/smacx-gog-2.0-world-faction-actions.json"),
    ("cases/ai-mapgen-tech.json", "observations/smacx-gog-2.0-ai-mapgen-tech.json"),
    ("cases/ai-mapgen-map.json", "observations/smacx-gog-2.0-ai-mapgen-map.json"),
)

HELDOUT_SUITES = (
    ("cases/heldout-stress-world.json", "observations/smacx-gog-2.0-heldout-stress-world.json", 712),
    ("cases/heldout-stress-ai-smax.json", "observations/smacx-gog-2.0-heldout-stress-ai-smax.json", 432),
)


class CandidateMapTechScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {}
        cls.tech_examples = {}
        cls.sample_pairs = []
        for case_rel, obs_rel in PRIMARY_SUITES:
            suite = compare.read_json(DIRECTORY / case_rel)
            obs = compare.read_json(DIRECTORY / obs_rel)
            expected = compare.validate_observations(obs, suite)
            seen_in_suite = set()
            for case in suite["cases"]:
                alg = case["algorithm"]
                cls.examples.setdefault(alg, case["input"])
                key = alg
                if alg == "technology.ai_valuation_and_selection.v1":
                    mode = case["input"]["mode"]
                    cls.tech_examples.setdefault(mode, case["input"])
                    key = f"{alg}:{mode}"
                if key not in seen_in_suite:
                    seen_in_suite.add(key)
                    cls.sample_pairs.append((case, expected[case["id"]]))

    def test_all_nine_contracts_have_strict_field_validation(self):
        self.assertEqual(set(self.examples), set(candidate.ALGORITHMS))
        self.assertEqual(set(self.tech_examples), {"value", "select", "select-computer"})
        samples = list(self.examples.items()) + [
            ("technology.ai_valuation_and_selection.v1", self.tech_examples["select"]),
            ("technology.ai_valuation_and_selection.v1", self.tech_examples["select-computer"]),
        ]
        for algorithm, data in samples:
            with self.subTest(algorithm=algorithm, mode=data.get("mode")):
                self.assertTrue(candidate.encode_input(algorithm, data).endswith("\n"))
                extra = deepcopy(data)
                extra["unexpected"] = 0
                with self.assertRaises(ProtocolError):
                    candidate.encode_input(algorithm, extra)
                missing = deepcopy(data)
                del missing[next(iter(missing))]
                with self.assertRaises(ProtocolError):
                    candidate.encode_input(algorithm, missing)

    def test_integer_and_boolean_fields_reject_wrong_types(self):
        samples = list(self.examples.items()) + [
            ("technology.ai_valuation_and_selection.v1", self.tech_examples["select"]),
        ]
        for algorithm, data in samples:
            for key, value in data.items():
                if type(value) is int:
                    for replacement in (False, float(value)):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement):
                            with self.assertRaises(ProtocolError):
                                candidate.encode_input(algorithm, changed)
                elif type(value) is bool:
                    for replacement in (0, 1, "true"):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement):
                            with self.assertRaises(ProtocolError):
                                candidate.encode_input(algorithm, changed)

    def test_contract_specific_bounds_and_invariants(self):
        invalid = [
            ("world.probe_success.v1", "target_faction", 0),
            ("world.probe_success.v1", "morale", 7),
            ("world.probe_success.v1", "difficulty", -2),
            ("world.probe_success.v1", "base", "bunker"),
            ("world.base_mind_control_cost.v1", "population", 0),
            ("world.base_mind_control_cost.v1", "population", 128),
            ("world.base_mind_control_cost.v1", "hq", "unknown"),
            ("world.base_mind_control_cost.v1", "garrison", "air"),
            ("world.base_mind_control_cost.v1", "facilities", ["creche", "creche"]),
            ("world.base_mind_control_cost.v1", "facilities", ["unknown"]),
            ("world.base_mind_control_cost.v1", "state", "revolt"),
            ("world.base_mind_control_cost.v1", "grievance", "both"),
            ("world.council_votes.v1", "faction", 8),
            ("world.council_votes.v1", "guild_base", 0),
            ("world.council_votes.v1", "vote_bonus", -2),
            ("score.endgame_rating.v1", "faction_id", 0),
            ("score.endgame_rating.v1", "difficulty", 6),
            ("score.endgame_rating.v1", "score_points", -1),
            ("score.scenario_objective_count.v1", "faction_id", 8),
            ("score.scenario_objective_count.v1", "energy_credits", -1),
            ("technology.ai_valuation_and_selection.v1", "mode", "unknown"),
            ("technology.ai_valuation_and_selection.v1", "tech", 89),
            ("technology.ai_valuation_and_selection.v1", "priorities", [0, 1, 0]),
            ("technology.ai_valuation_and_selection.v1", "priorities", [0, 2, 0, 0]),
            ("technology.ai_valuation_and_selection.v1", "weights", [1, 2, 3]),
            ("map.tile_elevation.v1", "x", 18),
            ("map.tile_elevation.v1", "climate", 256),
            ("map.tile_elevation.v1", "contour", -1),
            ("map.tile_climate_edit.v1", "x", 1),
            ("map.tile_climate_edit.v1", "rain_to", 4),
            ("map.tile_climate_edit.v1", "rock_to", 4),
            ("map.tile_climate_edit.v1", "region_to", 256),
            ("map.seeded_bonus_pod.v1", "x", 1),
            ("map.seeded_bonus_pod.v1", "altitude", 8),
            ("map.seeded_bonus_pod.v1", "items", -1),
        ]
        for algorithm, key, value in invalid:
            changed = deepcopy(self.examples[algorithm])
            changed[key] = value
            with self.subTest(algorithm=algorithm, key=key, value=value):
                with self.assertRaises(ProtocolError):
                    candidate.encode_input(algorithm, changed)

        # Duplicate choice tech IDs must be rejected in select mode
        dup_choices = deepcopy(self.tech_examples["select"])
        dup_choices["choices"] = [
            {"id": 0, "owned": False, "weights": [1, 1, 1, 1]},
            {"id": 0, "owned": True, "weights": [1, 1, 1, 1]},
        ]
        with self.assertRaises(ProtocolError):
            candidate.encode_input("technology.ai_valuation_and_selection.v1", dup_choices)

    def test_unknown_contract_reports_unsupported_without_building(self):
        request = {"version": 1, "cases": [{"id": "unknown-1", "algorithm": "unknown.contract.v1", "input": {}}]}
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_map_tech_score.py"), "--target", "native"])
        response = compare.run_probe(command, request)
        self.assertEqual(response["results"][0]["status"], "unsupported")

    def test_native_parity_across_all_contracts_and_state_isolation(self):
        # Repeat sample cases twice to confirm zero cross-case state leakage.
        cases = []
        expected = {}
        for rep in (0, 1):
            for idx, (case, expected_output) in enumerate(self.sample_pairs):
                cid = f"sample-{rep}-{idx}"
                cases.append({"id": cid, "algorithm": case["algorithm"], "input": case["input"]})
                expected[cid] = expected_output
        outputs = candidate.run_cases(cases, "native")
        self.assertEqual(len(outputs), len(cases))
        for case, actual in zip(cases, outputs):
            with self.subTest(case_id=case["id"], algorithm=case["algorithm"]):
                self.assertEqual(actual, expected[case["id"]])

    def test_full_primary_and_heldout_suites_native(self):
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_map_tech_score.py"), "--target", "native"])
        for case_rel, obs_rel in PRIMARY_SUITES:
            with self.subTest(suite=case_rel):
                suite = compare.read_json(DIRECTORY / case_rel)
                obs = compare.read_json(DIRECTORY / obs_rel)
                request = compare.probe_request(suite)
                response = compare.run_probe(command, request, timeout=120)
                report = compare.compare(suite, obs, response)
                self.assertEqual(report["summary"]["matched"], len(suite["cases"]))
                self.assertEqual(report["summary"]["mismatched"], 0)
                self.assertEqual(report["summary"]["unsupported"], 0)
                self.assertEqual(report["summary"]["errors"], 0)

        for case_rel, obs_rel, expected_count in HELDOUT_SUITES:
            with self.subTest(suite=case_rel):
                suite = compare.read_json(DIRECTORY / case_rel)
                obs = compare.read_json(DIRECTORY / obs_rel)
                matching_ids = [c["id"] for c in suite["cases"] if c["algorithm"] in candidate.ALGORITHM_SET]
                self.assertEqual(len(matching_ids), expected_count)
                sub_suite, sub_obs = compare.select_cases(suite, obs, matching_ids)
                request = compare.probe_request(sub_suite)
                response = compare.run_probe(command, request, timeout=120)
                report = compare.compare(sub_suite, sub_obs, response)
                self.assertEqual(report["summary"]["matched"], expected_count)
                self.assertEqual(report["summary"]["mismatched"], 0)
                self.assertEqual(report["summary"]["unsupported"], 0)
                self.assertEqual(report["summary"]["errors"], 0)


if __name__ == "__main__":
    unittest.main()
