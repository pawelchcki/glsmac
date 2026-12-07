"""Validation and native parity tests for clean-room tactical combat rules."""

from copy import deepcopy
from pathlib import Path
import shlex
import sys
import unittest

import candidate_tactical_combat as candidate
import compare
from protocol import ProtocolError


DIRECTORY = Path(__file__).resolve().parent

SUITES = [
    ("cases/combat-tactical-strength.json", "observations/smacx-gog-2.0-combat-tactical-strength.json", 1268),
    ("cases/combat-tactical-defender.json", "observations/smacx-gog-2.0-combat-tactical-defender.json", 1345),
    ("cases/combat-tactical-promotion.json", "observations/smacx-gog-2.0-combat-tactical-promotion.json", 1977),
    ("cases/combat-tactical-resolution.json", "observations/smacx-gog-2.0-combat-tactical-resolution.json", 4869),
    ("cases/combat-tactical-planetary.json", "observations/smacx-gog-2.0-combat-tactical-planetary.json", 3460),
    ("cases/heldout-v2-combat-tactical.json", "observations/smacx-gog-2.0-heldout-v2-combat-tactical.json", 1600),
]


class TacticalCombatCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {}
        cls.stage_examples = {}
        for cases_rel, _, _ in SUITES[:-1]:
            suite = compare.read_json(DIRECTORY / cases_rel)
            for case in suite["cases"]:
                alg = case["algorithm"]
                inp = case["input"]
                cls.examples.setdefault(alg, inp)
                sub = inp.get("action") or inp.get("stage") or "default"
                cls.stage_examples.setdefault((alg, sub), inp)

    def test_all_contracts_and_stages_enforce_exact_fields(self):
        self.assertEqual(set(self.examples), set(candidate.ALGORITHMS))
        self.assertEqual(len(self.stage_examples), 20)
        for (alg, sub), data in self.stage_examples.items():
            with self.subTest(algorithm=alg, sub=sub):
                encoded = candidate.encode_input(alg, data)
                self.assertTrue(encoded.endswith("\n"))

                extra = deepcopy(data)
                extra["unexpected_extra_field"] = 0
                with self.assertRaises(ProtocolError):
                    candidate.encode_input(alg, extra)

                missing = deepcopy(data)
                del missing[next(iter(missing))]
                with self.assertRaises(ProtocolError):
                    candidate.encode_input(alg, missing)

    def test_integer_fields_reject_booleans_and_floats(self):
        for (alg, sub), data in self.stage_examples.items():
            for key, value in data.items():
                if type(value) is int:
                    for replacement in (False, float(value)):
                        changed = deepcopy(data)
                        changed[key] = replacement
                        with self.subTest(algorithm=alg, sub=sub, key=key, replacement=replacement):
                            with self.assertRaises(ProtocolError):
                                candidate.encode_input(alg, changed)

    def test_tactical_strength_rejects_invalid_enums_bounds_and_duplicates(self):
        base = self.stage_examples[("combat.tactical_strength.v1", "default")]

        bad_top = [
            ("terrain", "ocean"),
            ("project", "supercollider"),
            ("wild", "both"),
            ("mode", "artillery"),
            ("bunker", 1),
            ("sensor", 0),
            ("fanatic", "yes"),
            ("base_population", -1),
            ("difficulty", 6),
            ("turn", -1),
            ("facilities", ["perimeter", "perimeter"]),
            ("facilities", ["unknown_facility"]),
        ]
        for key, value in bad_top:
            changed = deepcopy(base)
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate.encode_input("combat.tactical_strength.v1", changed)

        bad_unit = [
            ("chassis", "cruiser"),
            ("weapon", "plasma"),
            ("armor", "silksteel"),
            ("reactor", 0),
            ("reactor", 5),
            ("morale", -1),
            ("morale", 7),
            ("social_morale", -5),
            ("social_morale", 5),
            ("planet", 5),
            ("altitude", 8),
            ("abilities", ["empath", "empath"]),
            ("abilities", ["nonexistent"]),
        ]
        for key, value in bad_unit:
            changed = deepcopy(base)
            changed["attacker"][key] = value
            with self.subTest(unit_key=key, value=value), self.assertRaises(ProtocolError):
                candidate.encode_input("combat.tactical_strength.v1", changed)

    def test_best_defender_and_stack_order_reject_bad_permutations(self):
        bd = deepcopy(self.stage_examples[("combat_tactical.best_defender.v1", "default")])
        for key, value in (
            ("site", "volcano"),
            ("prefer_artillery", 1),
            ("start", 0),
            ("start", len(bd["stack"]) + 1),
            ("stack", []),
            ("chain", [len(bd["stack"]) + 1] * len(bd["stack"])),
            ("chain", [1, 1]),
        ):
            changed = deepcopy(bd)
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate.encode_input("combat_tactical.best_defender.v1", changed)

        so = deepcopy(self.stage_examples[("combat.tactical_promotion.v1", "stack_order")])
        for key, value in (
            ("order", []),
            ("order", [0, 0]),
            ("order", [0, 2]),
            ("selected", len(so["order"])),
        ):
            changed = deepcopy(so)
            changed[key] = value
            with self.subTest(stack_key=key, value=value), self.assertRaises(ProtocolError):
                candidate.encode_input("combat.tactical_promotion.v1", changed)

    def test_planetary_rejects_bad_coordinates_and_parity(self):
        interception = self.stage_examples[("combat.tactical_planetary.v1", "interception")]
        for key, value in (
            ("center", [1, 2]),
            ("center", [16, 16]),
            ("center", [-1, -1]),
            ("flechette", "orbit"),
            ("owner", 0),
            ("pods", -1),
            ("wrap", 1),
        ):
            changed = deepcopy(interception)
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ProtocolError):
                candidate.encode_input("combat.tactical_planetary.v1", changed)

        crater = self.stage_examples[("combat.tactical_planetary.v1", "crater")]
        for key, value in (("level", 7), ("surrounding", -1), ("steps", 5), ("center", [6, 5])):
            changed = deepcopy(crater)
            changed[key] = value
            with self.subTest(crater_key=key, value=value), self.assertRaises(ProtocolError):
                candidate.encode_input("combat.tactical_planetary.v1", changed)

    def test_unknown_contract_reports_unsupported_without_building(self):
        request = {
            "version": 1,
            "cases": [{"id": "unknown-0", "algorithm": "combat.nonexistent.v1", "input": {}}],
        }
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_tactical_combat.py"), "--target", "native"])
        response = compare.run_probe(command, request)
        self.assertEqual(response["results"][0]["status"], "unsupported")

    def test_native_parity_across_all_six_suites(self):
        command = shlex.join([sys.executable, str(DIRECTORY / "candidate_tactical_combat.py"), "--target", "native"])
        total_matched = 0
        for cases_rel, obs_rel, expected_count in SUITES:
            with self.subTest(suite=cases_rel):
                suite = compare.read_json(DIRECTORY / cases_rel)
                observations = compare.read_json(DIRECTORY / obs_rel)
                compare.validate_observations(observations, suite)
                response = compare.run_probe(command, compare.probe_request(suite))
                report = compare.compare(suite, observations, response)
                summary = report["summary"]
                self.assertEqual(summary["matched"], expected_count, msg=summary)
                self.assertEqual(summary["mismatched"], 0, msg=summary)
                self.assertEqual(summary["unsupported"], 0, msg=summary)
                self.assertEqual(summary["errors"], 0, msg=summary)
                total_matched += summary["matched"]
        self.assertEqual(total_matched, 14519)


if __name__ == "__main__":
    unittest.main()
