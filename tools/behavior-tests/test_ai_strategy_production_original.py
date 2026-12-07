"""Asset-free checks on the production matrices, provenance and observed decisions."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest
import hashlib

import original
import protocol
import unicorn_runtime
from ai_mapgen import runner
from ai_strategy import production_world, world

from diplomacy_probe.evidence_checks import RecordedSuiteChecks
from ai_strategy import production_original as adapter
from compare import read_json, validate_observations
from generate_ai_strategy_production import generate
from protocol import ProtocolError


class ProductionTests(RecordedSuiteChecks, unittest.TestCase):
    adapter = adapter
    generate = staticmethod(generate)
    count = 4663
    input_hash = "ba8a75c06fd8f803491245ec4714f8d5f1061df6229929fef11aeccf9d64f325"
    output_hash = "8d21904b8df52aff291a117efe9271c7468df4ad547b2cef6ef5f2ff15625f31"
    file_hash = "70e50084ca05a17b0655d5868bd2626ee9bfda6b107ca99b0b246ea305a4e886"

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent
        cls.inputs = root / "cases/ai-strategy-production.json"
        cls.evidence = root / "observations/smacx-gog-2.0-ai-strategy-production.json"
        cls.suite, cls.record = read_json(cls.inputs), read_json(cls.evidence)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_frozen_original_evidence(self):
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual(ref["kind"], "original-executable")
        self.assertEqual((ref["engine"], ref["engine_version"], ref["pefile_version"]),
                         ("unicorn", "2.1.4", "2024.8.26"))
        self.assertEqual(hashlib.sha256(self.evidence.read_bytes()).hexdigest(), self.file_hash)
        self.assertEqual(protocol.fingerprint(self.record["observations"]), self.output_hash)
        modules = (adapter, original, runner, production_world, world, unicorn_runtime, protocol)
        paths = [Path(m.__file__) for m in modules]
        self.assertEqual(ref["source_sha256"], {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                               for p in paths})

    def test_unit_choice_resource_and_garrison_witnesses(self):
        base = "build-p1-r0-arid-"
        self.assertEqual(self.outputs[base + "g0-f2-u1"]["selected_item"], 2)
        self.assertEqual(self.outputs[base + "g1-f2-u1"]["selected_item"], 1)
        self.assertEqual(self.outputs[base + "g1-f2-u0"]["selected_item"], 128)
        self.assertEqual(self.outputs[base + "g0-f4-u1"]["surplus"], [-2, 1, 1])
        self.assertEqual(self.outputs["build-p7-r0-farm-g0-f2-u0"]["drones"], 4)
        self.assertEqual(self.outputs[base + "g0-f2-u0"]["second_item"], 99999)

    def test_matrix_sizes_and_output_shapes(self):
        cases = self.suite["cases"]
        counts = Counter(case["algorithm"] for case in cases)
        self.assertEqual(counts, {adapter.BUILD: 360, adapter.CLAIM: 1485, adapter.MAKING: 1056, adapter.MAINT: 864,
                                  adapter.WANTS: 898})
        labels = {adapter.CLAIM: "claimed", adapter.MAKING: "retool_class",
                  adapter.MAINT: "energy_credits", adapter.WANTS: "wanted"}
        for case in cases:
            algorithm = case["algorithm"]
            result = self.outputs[case["id"]]
            if algorithm == adapter.BUILD:
                self.assertEqual(set(result), {"selected_item", "second_item", "third_item", "score",
                                               "queue_head", "worked_mask", "intake", "surplus",
                                               "drones", "talents"})
                self.assertEqual(result["queue_head"], 2)
                self.assertEqual(len(result["intake"]), 3)
                self.assertEqual(len(result["surplus"]), 3)
                self.assertIn(result["selected_item"], (1, 2, 128))
                if not case["input"]["former_available"]:
                    self.assertNotEqual(result["selected_item"], 1)
                continue
            self.assertEqual(set(result), {labels[algorithm]})
            value = result[labels[algorithm]]
            self.assertIs(type(value), int)
            if algorithm in (adapter.CLAIM, adapter.WANTS):
                self.assertIn(value, (0, 1))

    def test_production_claims(self):
        for name, result in (
            ("claim-i-70-active9-slots03-s0", 0), ("claim-i-70-active8-slots03-s0", 1),
            ("claim-i-70-active0-slots03-s-1", 0), ("claim-shared-s-2147483648-active0", 1),
            ("claim-shared-s2147483646-active7", 0), ("claim-shared-s2147483647-active7", 1),
        ):
            self.assertEqual(self.outputs[name], {"claimed": result}, name)

    def test_installed_facility_and_project_retool_codes(self):
        for name, result in (
            ("retool-s2-i-70-q-64-built-none", -70), ("retool-s2-i-70-q-64-built-10", 1),
            ("retool-s2-i-70-q-64-built-1.10.64", -1), ("retool-s2-i-64-q-64-built-none", -64),
            ("retool-s2-i-64-q-64-built-10", 3), ("retool-s1-i-70-q-65-built-none", 1),
        ):
            self.assertEqual(self.outputs[name], {"retool_class": result}, name)

    def test_maintenance_grants_and_command_center(self):
        for name, result in (
            ("maint-f8-fee7-t-2-k0-facility", 0), ("maint-f8-fee7-t-2-k0-freefac", 7),
            ("maint-f8-fee7-t-1-k0-last", 0), ("maint-f8-fee7-t87-k1-last", 0),
            ("maint-f8-fee7-t88-k1-last", 7), ("maint-f8-fee7-t0-k0-miss", 7),
            ("command-f1-d0-tech7-grant1", 0), ("command-f7-d5-tech0-grant1", 1),
            ("command-f7-d5-tech1-grant0", 2), ("command-f7-d5-tech2-grant0", 3),
        ):
            self.assertEqual(self.outputs[name], {"energy_credits": result}, name)

    def test_prototype_demand_witnesses(self):
        for name, result in (
            ("proto-empty", 1), ("proto-flags-1-0-slot63", 0), ("proto-flags-5-4-slot63", 1),
            ("proto-flags-5-5-slot63", 0), ("proto-group-f7-slot63-eligible0", 1),
            ("proto-group-f7-slot63-eligible1", 0), ("proto-weapon-m0-3-a3-4", 1),
            ("proto-weapon-m3-3-a3-0", 0), ("proto-mobility-p2-2-t0-1-s3", 1),
            ("proto-mobility-p2-2-t0-0-s3", 0), ("proto-armor-4-1-s3", 0),
            ("proto-armor-4-2-s3", 1), ("proto-armor-4-4-s3", 0), ("proto-armor-4-5-s3", 1),
        ):
            self.assertEqual(self.outputs[name], {"wanted": result}, name)

    def test_rejects_malformed_fixtures(self):
        examples = {case["algorithm"]: case for case in self.suite["cases"]}
        for algorithm, key, invalid in (
            (adapter.BUILD, "terrain", "outside"), (adapter.BUILD, "population", 0),
            (adapter.BUILD, "garrison", 1), (adapter.BUILD, "region_plan", 9),
            (adapter.CLAIM, "item", 512), (adapter.CLAIM, "score", 2**31),
            (adapter.CLAIM, "priorities", {}), (adapter.MAKING, "item", True),
            (adapter.MAKING, "installed", [1, 1]), (adapter.MAKING, "installed", [65]),
            (adapter.MAKING, "strictness", 4), (adapter.MAINT, "known_techs", [89]),
            (adapter.MAINT, "bonuses", [{}]), (adapter.MAINT, "faction", 0),
            (adapter.MAINT, "bonuses", [{"kind": 2, "facility": 3}] * 9),
            (adapter.WANTS, "design_slot", 64), (adapter.WANTS, "armor_defenses", []),
            (adapter.WANTS, "armor_defenses", [-2]), (adapter.WANTS, "unknown", []),
        ):
            with self.subTest(algorithm=algorithm, key=key, invalid=invalid):
                case = deepcopy(examples[algorithm])
                case["input"][key] = invalid
                with self.assertRaises(ProtocolError):
                    adapter.validate_case(case)
        row = dict(examples[adapter.WANTS]["input"]["design"], slot=0)
        case = deepcopy(examples[adapter.WANTS])
        case["input"]["alternatives"] = [row, row]
        with self.assertRaises(ProtocolError):
            adapter.validate_case(case)
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(case, algorithm="unrelated"))
