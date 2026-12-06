"""Asset-free provenance, schema, selection and signed-score checks for social_ai."""

import hashlib
from itertools import product
import json
from pathlib import Path
import unittest

from ai_strategy import social_original
from compare import read_json, validate_observations
from diplomacy_probe.evidence_checks import RecordedSuiteChecks
from generate_ai_strategy_social import generate
import original
from protocol import ProtocolError, canonical, fingerprint
import unicorn_runtime


class SocialPolicyTests(unittest.TestCase):
    # Reuse the subprocess check with poisoned optional imports.
    test_wrong_digest_precedes_emulator_imports = RecordedSuiteChecks.test_wrong_digest_precedes_emulator_imports
    adapter = social_original

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).parent
        cls.inputs = root / "cases/ai-strategy-social.json"
        cls.evidence = root / "observations/smacx-gog-2.0-ai-strategy-social.json"
        cls.suite = read_json(cls.inputs)
        cls.record = read_json(cls.evidence)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generator_and_unique_valid_inputs(self):
        for _ in range(2):
            self.assertEqual(self.inputs.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        rows = self.suite["cases"]
        self.assertEqual(len(rows), 1141)
        self.assertEqual(len({canonical(c["input"]) for c in rows}), len(rows))
        for case in rows:
            self.adapter.validate(case)
        matrix = {(tuple(d["priorities"]), d["fight"], tuple(d["population"]), d["relation"])
                  for c in rows if c["id"].startswith("strategy-") for d in [c["input"]]}
        self.assertEqual(matrix, set(product(product(range(2), repeat=4), (-1, 0, 1),
                                             ((1,), (6,), (7, 14), (8, 15, 32)), ("truce", "vendetta"))))

    def test_original_provenance(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.record["suite_sha256"], "4a2bb858a54999b9cb2795659279084e12f7d6090e34967186448b31bb1486f3")
        self.assertEqual(fingerprint(self.record["observations"]), "c594e497091d88f7157b4e05e254dc1919262bfad570dd5d84ea5c88f0f224a2")
        self.assertEqual(hashlib.sha256(self.evidence.read_bytes()).hexdigest(),
                         "47a498473fd1d0b0a14ed83d17e051c62ee2626fd6f4c60a1e1fa69b77347206")
        meta = self.record["reference"]
        self.assertEqual(meta["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual((meta["function"], meta["address"]), ("social_ai", "0x005B4790"))
        self.assertEqual((meta["engine"], meta["engine_version"], meta["pefile_version"]),
                         ("unicorn", "2.1.4", "2024.8.26"))
        for module in (social_original, unicorn_runtime):
            path = Path(module.__file__)
            self.assertEqual(meta["source_sha256"][path.name], hashlib.sha256(path.read_bytes()).hexdigest())

    def test_observed_comparisons_and_output_buffer_agree(self):
        comparisons = 0
        for c in self.suite["cases"]:
            with self.subTest(case=c["id"]):
                result = self.outputs[c["id"]]
                self.assertEqual(set(result), {"recommended", "scores"})
                rows = result["scores"]
                comparisons += len(rows)
                self.assertTrue(rows)
                self.assertTrue(all(type(code) is int and 0 <= code <= 255 and type(score) is int
                                    for code, score in rows))
                codes = [code for code, _ in rows]
                self.assertEqual(codes, sorted(set(codes)))
                model = result["recommended"]
                self.assertEqual(len(model), 4)
                self.assertTrue(all(type(m) is int and 0 <= m <= 3 for m in model))
                best = sum(m << (2 * i) for i, m in enumerate(model))
                self.assertEqual(dict(rows)[best], max(score for _, score in rows))
                for code in codes:
                    for i in range(4):
                        m = (code >> (2 * i)) & 3
                        if m:
                            tech = 3 * i + m
                            self.assertTrue(c["input"]["known_tech_mask"] & (1 << (tech - 1)))
                            self.assertNotEqual(c["input"]["opposition"], tech)
        self.assertEqual(comparisons, 39013)

    def test_agenda_opposition_and_tie_witnesses(self):
        self.assertEqual(self.outputs["gates-0-0-agenda0-current0"],
                         {"recommended": [0, 0, 0, 0], "scores": [[0, -33]]})
        self.assertEqual(self.outputs["gates-0-7-agenda0-current0"],
                         {"recommended": [1, 0, 0, 0], "scores": [[0, -33], [1, -33], [2, -47], [3, -42]]})
        self.assertEqual(self.outputs["gates-0-7-agenda3-current0"],
                         {"recommended": [0, 0, 0, 0], "scores": [[0, -33], [3, -40]]})
        self.assertEqual(self.outputs["gates-1-7-ban3-current2"],
                         {"recommended": [0, 2, 0, 0], "scores": [[0, -41], [4, -48], [8, -24]]})

    def test_priorities_relations_and_rating_focus(self):
        for name, models, count, score in (
            ("strategy-0000-f0-p6-truce", [0, 0, 0, 0], 16, -36),
            ("strategy-1111-f0-p6-truce", [1, 0, 0, 0], 16, -38),
            ("rival-4095-vendetta-0-slot1", [1, 3, 1, 1], 256, -18),
            ("rival-4095-vendetta-24-slot1", [1, 1, 3, 2], 256, -18),
            ("rival-4095-pact-24-slot1", [1, 3, 1, 1], 256, -15),
            ("rating10-p0000-tech4095-f1", [0, 0, 1, 0], 256, 3969),
        ):
            result = self.outputs[name]
            self.assertEqual(result["recommended"], models, name)
            self.assertEqual(len(result["scores"]), count, name)
            self.assertEqual(max(score for _, score in result["scores"]), score, name)

    def test_malformed_fixtures(self):
        good = self.suite["cases"][0]
        for field, value in (("slot", 0), ("slot", 8), ("fight", True), ("fight", -2),
                             ("priorities", [1, 1, 1]), ("priorities", [0, 0, 1, 2]),
                             ("current", [1, -1, 1, 1]), ("agenda", 13), ("opposition", -1),
                             ("known_tech_mask", 4096), ("focus_rating", 11), ("population", []),
                             ("population", [0]), ("population", [1] * 4), ("relation", []),
                             ("relation", "war"), ("rival_mind_control_total", 25), ("extra", None)):
            with self.subTest(field=field, value=value), self.assertRaises(ProtocolError):
                self.adapter.validate(dict(good, input={**good["input"], field: value}))
        with self.assertRaises(ProtocolError):
            self.adapter.validate(dict(good, algorithm="unrelated"))
        with self.assertRaises(ProtocolError):
            self.adapter.validate(dict(good, input={}))
