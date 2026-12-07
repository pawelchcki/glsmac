"""Asset-free checks on the Classic recommendation buffer and ordered scores."""

import hashlib
import json
from pathlib import Path
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256
from classic_smac_ai import social_original
from compare import read_json, validate_observations
from diplomacy_probe.evidence_checks import RecordedSuiteChecks
from generate_classic_smac_ai_social import generate
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).resolve().parent


class ClassicSocialTests(unittest.TestCase):
    adapter = social_original
    test_wrong_digest_precedes_emulator_imports = RecordedSuiteChecks.test_wrong_digest_precedes_emulator_imports

    @classmethod
    def setUpClass(cls):
        cls.cases = ROOT / "cases/classic-smac-ai-social.json"
        cls.suite = read_json(cls.cases)
        cls.record = read_json(ROOT / "observations/smac-gog-classic-ai-social.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_grid_and_provenance(self):
        self.assertEqual(self.cases.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        self.assertEqual(len(self.outputs), 1141)
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual((ref["executable_sha256"], ref["engine_version"], ref["pefile_version"]),
                         (EXECUTABLE_SHA256, "2.1.4", "2024.8.26"))
        self.assertEqual((ref["function"], ref["address"]), ("social_ai", "0x005CBEE0"))
        self.assertEqual(fingerprint(self.record["observations"]),
                         "c594e497091d88f7157b4e05e254dc1919262bfad570dd5d84ea5c88f0f224a2")
        for filename, digest in ref["source_sha256"].items():
            self.assertEqual(hashlib.sha256((ROOT / filename).read_bytes()).hexdigest(), digest)
        for case in self.suite["cases"]:
            self.adapter.validate(case)

    def test_every_score_and_recommendation(self):
        count = 0
        for case in self.suite["cases"]:
            result = self.outputs[case["id"]]
            self.assertEqual(set(result), {"recommended", "scores"})
            scores = result["scores"]
            count += len(scores)
            codes = [code for code, _ in scores]
            self.assertEqual(codes, sorted(set(codes)))
            for code, score in scores:
                self.assertIs(type(code), int)
                self.assertTrue(0 <= code <= 255)
                self.assertIs(type(score), int)
                for category in range(4):
                    model = (code >> (category * 2)) & 3
                    if model:
                        tech = category * 3 + model
                        self.assertTrue(case["input"]["known_tech_mask"] & (1 << (tech - 1)))
                        self.assertNotEqual(case["input"]["opposition"], tech)
            models = result["recommended"]
            self.assertEqual(len(models), 4)
            self.assertTrue(all(type(m) is int and 0 <= m <= 3 for m in models))
            selection = sum(model << (2 * i) for i, model in enumerate(models))
            self.assertEqual(dict(scores)[selection], max(score for _, score in scores), case["id"])
        self.assertEqual(count, 39013)

    def test_tied_scores_and_rival_relations(self):
        self.assertEqual(self.outputs["gates-0-7-agenda0-current0"],
                         {"recommended": [1, 0, 0, 0], "scores": [[0, -33], [1, -33], [2, -47], [3, -42]]})
        for case_id, models in (("rival-4095-vendetta-0-slot1", [1, 3, 1, 1]),
                                ("rival-4095-vendetta-24-slot1", [1, 1, 3, 2]),
                                ("rival-4095-pact-24-slot1", [1, 3, 1, 1])):
            self.assertEqual(self.outputs[case_id]["recommended"], models)
            self.assertEqual(len(self.outputs[case_id]["scores"]), 256)

    def test_rejects_out_of_domain_inputs(self):
        case = self.suite["cases"][0]
        for field, value in (("slot", 8), ("agenda", 13), ("fight", True), ("known_tech_mask", 4096),
                             ("population", [0]), ("current", [1, 1, 4, 1]), ("relation", "war")):
            with self.subTest(field=field), self.assertRaises(ProtocolError):
                self.adapter.validate(dict(case, input=case["input"] | {field: value}))
