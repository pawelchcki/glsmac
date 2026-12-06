"""Unit tests for clean-room GLSMAC combat rule modules and probe adapter."""

from copy import deepcopy
from pathlib import Path
import shlex
import sys
import unittest

import candidate_combat
import compare
from protocol import ProtocolError


DIRECTORY = Path(__file__).resolve().parent

COMBAT_SUITES = (
    ("cases/combat-psi.json", "observations/smacx-gog-2.0-combat-psi.json", 676),
    ("cases/combat-terrain.json", "observations/smacx-gog-2.0-combat-terrain.json", 480),
    ("cases/combat-morale.json", "observations/smacx-gog-2.0-combat-morale.json", 1493),
    ("cases/combat-artillery.json", "observations/smacx-gog-2.0-combat-artillery.json", 654),
    ("cases/combat-interception.json", "observations/smacx-gog-2.0-combat-interception.json", 1215),
    ("cases/heldout-stress-combat.json", "observations/smacx-gog-2.0-heldout-stress-combat.json", 1600),
)


class CandidateCombatValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {}
        for cases_rel, _, _ in COMBAT_SUITES[:5]:
            for case in compare.read_json(DIRECTORY / cases_rel)["cases"]:
                cls.examples.setdefault(case["algorithm"], case["input"])

    def test_all_combat_contracts_enforce_exact_field_sets(self):
        self.assertEqual(set(self.examples), set(candidate_combat.ALGORITHMS))
        for algorithm, data in self.examples.items():
            with self.subTest(algorithm=algorithm):
                self.assertTrue(candidate_combat.encode_input(algorithm, data).endswith("\n"))
                extra = deepcopy(data)
                extra["unexpected"] = 0
                with self.assertRaises(ProtocolError):
                    candidate_combat.encode_input(algorithm, extra)
                missing = deepcopy(data)
                del missing[next(iter(missing))]
                with self.assertRaises(ProtocolError):
                    candidate_combat.encode_input(algorithm, missing)

    def test_integer_fields_reject_booleans_and_floats(self):
        for algorithm, data in self.examples.items():
            for key, value in data.items():
                if type(value) is int:
                    for replacement in (False, float(value)):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=algorithm, key=key, replacement=replacement), \
                                self.assertRaises(ProtocolError):
                            candidate_combat.encode_input(algorithm, changed)

    def test_strategic_psi_bounds(self):
        alg = "combat.strategic_psi.v1"
        invalid = [
            ("faction", 0), ("faction", 8),
            ("faction_psi_percent", -101), ("faction_psi_percent", 101),
            ("enemy_best_weapon", -1), ("enemy_best_weapon", 100),
            ("enemy_best_armor", -1), ("enemy_best_armor", 100),
            ("land_psi_offense", 0), ("land_psi_offense", 9),
            ("land_psi_defense", 0), ("land_psi_defense", 9),
            ("dream_twister_owner", 0), ("dream_twister_owner", 8), ("dream_twister_owner", False),
            ("neural_amplifier_owner", -1), ("neural_amplifier_owner", 8),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[alg])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_combat.encode_input(alg, changed)

    def test_terrain_defense_bounds_and_ocean_constraints(self):
        alg = "combat.terrain_defense.v1"
        invalid = [
            ("altitude", -1), ("altitude", 8),
            ("rockiness", -1), ("rockiness", 3),
            ("surface", "jungle"),
            ("feature", "monolith"),
            ("defender", "aircraft"),
            ("attacker", "tank"),
            ("pholus_owner", 0), ("pholus_owner", -2), ("pholus_owner", 8),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[alg])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_combat.encode_input(alg, changed)

        # Ocean tiles cannot be rocky, forested, or have land features.
        for patch in (
            {"altitude": 1, "rockiness": 1},
            {"altitude": 2, "surface": "forest"},
            {"altitude": 0, "feature": "bunker"},
        ):
            changed = deepcopy(self.examples[alg])
            changed.update(patch)
            with self.subTest(patch=patch), self.assertRaises(ProtocolError):
                candidate_combat.encode_input(alg, changed)

    def test_base_morale_bounds_and_collections(self):
        alg = "combat.base_morale_modifiers.v1"
        invalid = [
            ("base_slot", -1), ("base_slot", 3),
            ("faction_id", 0), ("faction_id", 8),
            ("pending_morale", -5), ("pending_morale", 5),
            ("faction_psi", -51), ("faction_psi", 51),
            ("facilities", ["command_center", "command_center"]),
            ("facilities", ["perimeter_defense"]),
            ("facilities", "command_center"),
            ("projects", {"unknown_project": "own"}),
            ("projects", {"command_nexus": "ally"}),
            ("projects", []),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[alg])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_combat.encode_input(alg, changed)

    def test_artillery_bounds_and_mode_constraints(self):
        alg = "combat.artillery_strengths.v1"
        invalid = [
            ("mode", "melee"),
            ("bunker", 1),
            ("bunker", True),  # invalid in duel mode
            ("sensor", "target"),  # invalid in duel mode
            ("sensor", "adjacent"),
            ("altitude_percent", -1), ("altitude_percent", 101),
            ("land_guns_percent", -1), ("land_guns_percent", 101),
            ("sensor_percent", -1), ("sensor_percent", 101),
        ]
        for key, value in invalid:
            changed = deepcopy(self.examples[alg])
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_combat.encode_input(alg, changed)

        # Nested unit validation (altitude/triad consistency, weapon/armor/morale bounds).
        for patch in (
            {"triad": "air"},
            {"triad": "sea", "altitude": 3},
            {"triad": "land", "altitude": 2},
            {"weapon": 0}, {"weapon": 25},
            {"armor": 0}, {"armor": 13},
            {"morale": -1}, {"morale": 7},
        ):
            changed = deepcopy(self.examples[alg])
            changed["attacker"].update(patch)
            with self.subTest(patch=patch), self.assertRaises(ProtocolError):
                candidate_combat.encode_input(alg, changed)

    def test_interceptor_dispatch_bounds_and_stack_invariants(self):
        alg = "combat.interceptor_dispatch.v1"
        base = deepcopy(self.examples[alg])
        invalid_top = [
            ("flat", 0),
            ("target", [1, 0]),   # mismatched parity
            ("target", [16, 0]),  # out of bounds
            ("target", [0, 8]),   # out of bounds
            ("units", {}),
        ]
        for key, value in invalid_top:
            changed = deepcopy(base)
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate_combat.encode_input(alg, changed)

        for patch in (
            {"position": [1, 2]},
            {"site": "fungus"},
            {"owner": 3},
            {"triad": "psi"},
            {"air_superiority": 1},
            {"carrier_deck": 0},
            {"offense": 0}, {"offense": 17},
            {"reactor": 0}, {"reactor": 5},
            {"reactor": 1, "damage": 10},
            {"state": 0x1},  # unsupported bit outside 0x03004304
            {"order": 3},
        ):
            changed = deepcopy(base)
            changed["units"][0].update(patch)
            with self.subTest(patch=patch), self.assertRaises(ProtocolError):
                candidate_combat.encode_input(alg, changed)

        # Stacked units with mismatched site or owner must be rejected.
        for mismatch in ({"site": "airbase"}, {"owner": 2}):
            changed = deepcopy(base)
            second = deepcopy(changed["units"][0])
            second.update(mismatch)
            changed["units"].append(second)
            with self.subTest(mismatch=mismatch), self.assertRaises(ProtocolError):
                candidate_combat.encode_input(alg, changed)

    def test_unknown_contract_reports_unsupported_without_building(self):
        request = {"version": 1, "cases": [{"id": "unknown", "algorithm": "unknown.v1", "input": {}}]}
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_combat.py"), "--target", "native"])
        response = compare.run_probe(command, request)
        self.assertEqual(response["results"][0]["status"], "unsupported")


class CandidateCombatNativeParityTests(unittest.TestCase):
    def test_native_state_is_isolated_between_cases(self):
        suite = compare.read_json(DIRECTORY / "cases/combat-interception.json")
        evidence = compare.read_json(DIRECTORY / "observations/smacx-gog-2.0-combat-interception.json")
        cases = {case["id"]: case for case in suite["cases"]}
        expected = {row["id"]: row["output"] for row in evidence["observations"]}
        sample_ids = list(cases)[:5]
        # Repeat in reverse and forward order to verify zero cross-case leakage.
        sequence = sample_ids + list(reversed(sample_ids))
        actual = candidate_combat.run_cases([cases[cid] for cid in sequence], "native")
        self.assertEqual(actual, [expected[cid] for cid in sequence])

    def test_native_parity_across_all_primary_and_heldout_combat_suites(self):
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_combat.py"), "--target", "native"])
        for cases_rel, obs_rel, expected_count in COMBAT_SUITES:
            with self.subTest(suite=cases_rel):
                suite = compare.read_json(DIRECTORY / cases_rel)
                evidence = compare.read_json(DIRECTORY / obs_rel)
                request = compare.probe_request(suite)
                candidate = compare.run_probe(command, request, timeout=120)
                report = compare.compare(suite, evidence, candidate)
                self.assertEqual(
                    report["summary"],
                    {"matched": expected_count, "mismatched": 0, "unsupported": 0, "errors": 0},
                )


if __name__ == "__main__":
    unittest.main()
