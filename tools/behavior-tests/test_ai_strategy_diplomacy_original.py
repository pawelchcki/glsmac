"""Asset-free provenance, validation and boundary witnesses for attack preferences."""

from copy import deepcopy
from pathlib import Path
import unittest

from ai_mapgen.checks import SuiteChecks
from ai_strategy import diplomacy_original as adapter
from compare import read_json, validate_observations
from generate_ai_strategy_diplomacy import generate
from protocol import ProtocolError


class DiplomacyTests(SuiteChecks, unittest.TestCase):
    adapter = adapter
    generate = staticmethod(generate)
    count = 1388
    input_hash = "b9290e89394c0b42b01db85d36b700c1aad9653c2185cac6b56f5d0610763f48"
    output_hash = "9f8008ea319bea61c646580ec17a5ba0f58febbb0155984e2b696d8f28c339b9"
    file_hash = "d2a8b9030fa934e57f5b1ca65649e75ab26ee5d627e8a89fa41e29744a7c8500"

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent
        cls.inputs = root / "cases/ai-strategy-diplomacy.json"
        cls.evidence = root / "observations/smacx-gog-2.0-ai-strategy-diplomacy.json"
        cls.suite = read_json(cls.inputs)
        cls.record = read_json(cls.evidence)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_return_and_provenance(self):
        for result in self.outputs.values():
            self.assertEqual(set(result), {"wants_to_attack"})
            self.assertIs(type(result["wants_to_attack"]), bool)
        self.assertEqual(self.record["reference"]["functions"], [
            {"name": name, "address": f"0x{start:08X}", "end": f"0x{end:08X}"}
            for name, start, end in adapter.FUNCTIONS
        ])
        self.assertEqual({tuple(row["input"]["slots"][:2]) for row in self.suite["cases"]},
                         {(a, b) for a in range(1, 8) for b in range(1, 8) if a != b})

    def assert_decision(self, name, expected):
        self.assertEqual(self.outputs[name], {"wants_to_attack": expected}, name)

    def test_attack_witnesses(self):
        for name, expected in (
            ("direct-b2-l0-h0-team0", False), ("direct-b2-l20-h0-team0", True),
            ("direct-b2-l4000000-h0-team0", False), ("direct-b2-l4000020-h0-team0", True),
            ("triangle-l2000001-r2-back0-hthird", False), ("triangle-l2000001-r10-back0-hthird", True),
            ("force-a8-t12-s0-f4", False), ("force-a8-t12-s1-f16", True),
            ("region-2-hq-none-bases0", True), ("region-2-hq-actor-bases0", False),
            ("rivalry-turn99-bases5-r0-d2", True), ("rivalry-turn100-bases5-r0-d2", False),
            ("war-strength6-target4-link0", True), ("war-strength7-target4-link0", False),
            ("morale--4-rule0-rival0-fight0", False), ("morale-4-rule0-rival0-fight0", True),
            ("empire-c10-blemish0-w4-armor4", False), ("empire-c10-blemish0-w5-armor4", True),
        ):
            self.assert_decision(name, expected)

    def test_rejects_malformed_and_unbounded_fixtures(self):
        example = next(c for c in self.suite["cases"] if c["id"].startswith("force-"))
        for key, invalid in (
            ("slots", [1, 2, True]), ("slots", [1, 2, 1]), ("slots", [1, 2]),
            ("links", {"target_actor": 1}), ("links", {"actor_target": -1}),
            ("human", "actor"), ("support", 1), ("turn", 1201), ("leader", 7),
            ("headquarters", {"third": 3}), ("headquarters", {"actor": 128}),
            ("profiles", {"actor": {"alien": 1}}), ("profiles", {"actor": {"unknown": 3}}),
            ("profiles", {"third": {"base_count": -1}}), ("profiles", {"other": {}}),
            ("profiles", {"target": {"rule_morale": False}}),
        ):
            with self.subTest(field=key, bad=invalid):
                case = deepcopy(example)
                case["input"][key] = invalid
                with self.assertRaises(ProtocolError):
                    adapter.validate_case(case)
        row = example["input"]["regions"][0]
        for rows in ([row, row], [dict(row, actor_bases=256)], [dict(row, target_combat=-1)],
                     [dict(row, third_force=65536)], [dict(row, region=True)]):
            case = deepcopy(example)
            case["input"]["regions"] = rows
            with self.assertRaises(ProtocolError):
                adapter.validate_case(case)
        case = deepcopy(example)
        case["input"].update(support=True, leader="third", human="third",
                             profiles={"third": {"base_count": 5}})
        with self.assertRaises(ProtocolError):
            adapter.validate_case(case)
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(example, algorithm="other.v1"))
