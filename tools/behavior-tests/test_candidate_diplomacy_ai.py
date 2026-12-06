"""Unit tests for the diplomacy, probe, council, AI design, score, and ZoC candidate."""

from copy import deepcopy
from pathlib import Path
import shlex
import sys
import unittest

import candidate_diplomacy_ai as candidate
import compare
from protocol import ProtocolError


DIRECTORY = Path(__file__).resolve().parent

PRIMARY_SUITES = (
    ("cases/diplomacy-probe-pricing.json", "observations/smacx-gog-2.0-diplomacy-probe-pricing.json"),
    ("cases/diplomacy-probe-council.json", "observations/smacx-gog-2.0-diplomacy-probe-council.json"),
    ("cases/diplomacy-probe-friction.json", "observations/smacx-gog-2.0-diplomacy-probe-friction.json"),
    ("cases/diplomacy-probe-morale.json", "observations/smacx-gog-2.0-diplomacy-probe-morale.json"),
    ("cases/diplomacy-probe-atrocity.json", "observations/smacx-gog-2.0-diplomacy-probe-atrocity.json"),
    ("cases/ai-mapgen-design.json", "observations/smacx-gog-2.0-ai-mapgen-design.json"),
    ("cases/ai-mapgen-score.json", "observations/smacx-gog-2.0-ai-mapgen-score.json"),
    ("cases/ai-mapgen-zoc.json", "observations/smacx-gog-2.0-ai-mapgen-zoc.json"),
)


class CandidateDiplomacyAiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {}
        cls.score_examples = {}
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
                if alg == "faction.score_and_rankings.v1":
                    op = case["input"]["operation"]
                    cls.score_examples.setdefault(op, case["input"])
                    key = f"{alg}:{op}"
                if key not in seen_in_suite:
                    seen_in_suite.add(key)
                    cls.sample_pairs.append((case, expected[case["id"]]))

    def test_all_eleven_contracts_have_strict_field_validation(self):
        self.assertEqual(set(self.examples), set(candidate.ALGORITHMS))
        for algorithm, data in self.examples.items():
            with self.subTest(algorithm=algorithm):
                self.assertTrue(candidate.encode_input(algorithm, data).endswith("\n"))
                extra = deepcopy(data)
                extra["unexpected"] = 0
                with self.assertRaises(ProtocolError):
                    candidate.encode_input(algorithm, extra)
                missing = deepcopy(data)
                del missing[next(iter(missing))]
                with self.assertRaises(ProtocolError):
                    candidate.encode_input(algorithm, missing)

    def test_integer_fields_reject_booleans_and_floats(self):
        samples = list(self.examples.items()) + [
            ("faction.score_and_rankings.v1", self.score_examples["rankings"]),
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

    def test_contract_specific_bounds_and_invariants(self):
        invalid = [
            ("probe.base_mind_control_price.v1", "population", 0),
            ("probe.base_mind_control_price.v1", "population", 128),
            ("probe.base_mind_control_price.v1", "hq", [1, 0]),
            ("probe.base_mind_control_price.v1", "facilities", ["creche", "creche"]),
            ("probe.base_mind_control_price.v1", "state", "revolt"),
            ("probe.base_mind_control_price.v1", "garrison", [{"plan": "air", "encrypted": False}]),
            ("diplomacy.council_votes_and_eligibility.v1", "empath_guild_base", 99),
            ("diplomacy.council_votes_and_eligibility.v1", "aliens", [1, 1]),
            ("diplomacy.council_votes_and_eligibility.v1", "living", [0]),
            ("diplomacy.friction_mood_patience.v1", "partner", 1),
            ("diplomacy.friction_mood_patience.v1", "friction", 21),
            ("diplomacy.friction_mood_patience.v1", "deltas", []),
            ("probe.morale_and_mission_rates.v1", "target", 1),
            ("probe.morale_and_mission_rates.v1", "unit_morale", 7),
            ("probe.morale_and_mission_rates.v1", "telepathic_matrix", "other"),
            ("diplomacy.two_party_atrocity.v1", "victim", 1),
            ("diplomacy.two_party_atrocity.v1", "event", "minor"),
            ("diplomacy.two_party_atrocity.v1", "difficulty", 6),
            ("ai.design_weapon_budget.v1", "faction", 0),
            ("ai.design_armor_budget.v1", "budget", -1),
            ("ai.design_pick_chassis.v1", "triad", 3),
            ("ai.design_best_reactor.v1", "known_techs", [0, 0]),
            ("map.zone_of_control.v1", "at", [1, 2]),
            ("map.zone_of_control.v1", "relations", ["none"] * 7),
            ("map.zone_of_control.v1", "altitude", 8),
        ]
        for algorithm, key, value in invalid:
            changed = deepcopy(self.examples[algorithm])
            changed[key] = value
            with self.subTest(algorithm=algorithm, key=key, value=value):
                with self.assertRaises(ProtocolError):
                    candidate.encode_input(algorithm, changed)

        # Score and rankings operation validation
        bad_op = deepcopy(self.score_examples["score"])
        bad_op["operation"] = "unknown"
        with self.assertRaises(ProtocolError):
            candidate.encode_input("faction.score_and_rankings.v1", bad_op)

        bad_pop = deepcopy(self.score_examples["rankings"])
        bad_pop["population"] = [1] * 6
        with self.assertRaises(ProtocolError):
            candidate.encode_input("faction.score_and_rankings.v1", bad_pop)

    def test_unknown_contract_reports_unsupported_without_building(self):
        request = {"version": 1, "cases": [{"id": "unknown-1", "algorithm": "unknown.contract.v1", "input": {}}]}
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_diplomacy_ai.py"), "--target", "native"])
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


if __name__ == "__main__":
    unittest.main()
