"""Asset-free checks on Classic production fixtures and complete recorded decisions."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest

from classic_smac.runtime import EXECUTABLE_SHA256
from classic_smac_ai import production_original as adapter
from compare import read_json, validate_observations
from generate_classic_smac_ai_production import generate
from protocol import ProtocolError, fingerprint


class ClassicProductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent
        cls.suite = read_json(root / "cases/classic-smac-ai-production.json")
        cls.record = read_json(root / "observations/smac-gog-classic-ai-production.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_grid_and_provenance(self):
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["entries"], {k: hex(v) for k, v in adapter.ENTRIES.items()})
        self.assertEqual((ref["engine_version"], ref["pefile_version"]), ("2.1.4", "2024.8.26"))
        self.assertEqual(self.suite, generate())
        for case in self.suite["cases"]:
            adapter.validate_case(case)
        self.assertEqual(Counter(c["algorithm"] for c in self.suite["cases"]), {
            adapter.BUILD: 360, adapter.CLAIM: 1485, adapter.MAKING: 528,
            adapter.MAINT: 720, adapter.WANTS: 898,
        })
        self.assertEqual(fingerprint(self.record["observations"]),
                         "2cb8683c7cb45f6abe7fc974544c9badc6ae48eb477234e631ee3a7170e466f6")

    def test_unit_choice_and_base_recalculation(self):
        prefix = "build-p1-r0-arid-"
        self.assertEqual(self.outputs[prefix + "g0-f2-u1"]["selected_item"], 2)
        self.assertEqual(self.outputs[prefix + "g1-f2-u1"]["selected_item"], 1)
        self.assertEqual(self.outputs[prefix + "g1-f2-u0"], dict(
            drones=0, talents=0, intake=[2, 1, 1], surplus=[0, 1, 1], queue_head=2, score=3072,
            selected_item=128, second_item=0, third_item=128, worked_mask=1))
        self.assertEqual(self.outputs["build-p7-r0-farm-g0-f2-u0"]["worked_mask"], 255)
        self.assertEqual(self.outputs["build-p7-r0-farm-g0-f2-u0"]["drones"], 4)
        for case in self.suite["cases"]:
            if case["algorithm"] == adapter.BUILD:
                output = self.outputs[case["id"]]
                self.assertEqual(output["queue_head"], 2)
                if not case["input"]["former_available"]:
                    self.assertNotEqual(output["selected_item"], 1)

    def test_claims_retool_and_prototype_comparisons(self):
        for case, field, value in (
            ("claim-i-70-active9-slots03-s0", "claimed", 0),
            ("claim-i-70-active8-slots03-s0", "claimed", 1),
            ("claim-shared-s2147483647-active7", "claimed", 1),
            ("retool-s2-i-70-q-64-built-none", "retool_class", -39),
            ("retool-s2-i-70-q-64-built-10", "retool_class", 1),
            ("retool-s1-i-69-q-70-built-none", "retool_class", 1),
            ("proto-armor-4-1-s3", "wanted", 0), ("proto-armor-4-2-s3", "wanted", 1),
            ("proto-group-f7-slot63-eligible0", "wanted", 1),
            ("proto-group-f7-slot63-eligible1", "wanted", 0),
        ):
            self.assertEqual(self.outputs[case], {field: value}, case)

    def test_maintenance_bonus_and_reactor_witnesses(self):
        for case, fee in (
            ("maint-f8-fee7-t-2-k0-facility", 0), ("maint-f8-fee7-t-2-k0-freefac", 7),
            ("maint-f8-fee7-t-1-k0-last", 7), ("maint-f8-fee7-t87-k1-last", 7),
            ("command-f7-d5-tech0-grant1", 1), ("command-f7-d5-tech1-grant0", 2),
            ("command-f7-d5-tech2-grant0", 3),
        ):
            self.assertEqual(self.outputs[case], {"energy_credits": fee}, case)

    def test_input_guards_including_edition_limits(self):
        cases = {c["algorithm"]: c for c in self.suite["cases"]}
        for algorithm, key, invalid in (
            (adapter.BUILD, "garrison", 1), (adapter.MAKING, "installed", [1, 64]),
            (adapter.CLAIM, "score", 2**31), (adapter.MAINT, "facility", 41),
            (adapter.MAINT, "bonuses", [{"kind": 2, "facility": 41}]),
            (adapter.WANTS, "armor_defenses", [0] * 11),
        ):
            case = deepcopy(cases[algorithm])
            case["input"][key] = invalid
            with self.subTest(algorithm=algorithm, key=key), self.assertRaises(ProtocolError):
                adapter.validate_case(case)
