"""Asset-free integrity, boundary and schema tests for the original probe controller."""

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from base_lifecycle import runtime as runner
from compare import read_json, validate_observations
from diplomacy_deep import probe_original as adapter
from generate_diplomacy_deep_probe import FIELD, MENU, SCAN, build_suite, tech
from original import EXECUTABLE_SHA256
from protocol import ProtocolError, canonical, fingerprint
import unicorn_runtime


HERE = Path(__file__).resolve().parent


class ProbeActionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = HERE / "cases/diplomacy-deep-probe.json"
        cls.suite = read_json(cls.inputs)
        cls.record = read_json(HERE / "observations/smacx-gog-2.0-diplomacy-deep-probe.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_exact_generator_and_schema(self):
        cases = build_suite()["cases"]
        self.assertEqual(self.inputs.read_text(), json.dumps(build_suite(), separators=(",", ":"), sort_keys=True) + "\n")
        self.assertEqual(len({canonical(c["input"]) for c in cases}), len(cases))
        self.assertEqual(Counter(c["input"]["mode"] for c in cases),
                         {"field": 798, "base_menu": 288, "theft_scan": 323})
        for case in cases:
            with self.subTest(case=case["id"]):
                adapter.validate_case(case)
                result = self.outputs[case["id"]]
                if case["input"]["mode"] == "base_menu":
                    self.assertEqual(set(result), {"action_ids", "sections"})
                    self.assertEqual(result["sections"], ["PROBE"])
                    ids = result["action_ids"]
                    self.assertEqual(ids, sorted(set(ids)))
                    self.assertTrue(all(type(i) is int and 0 <= i <= 8 for i in ids))
                elif case["input"]["mode"] == "theft_scan":
                    self.assertEqual(set(result), {"candidate_id", "candidates_rejected", "rng_state_after"})
                    self.assertIn(result["candidates_rejected"], range(90))
                elif "quote_credits" in result:
                    self.assertEqual(result["available_credits"], case["input"]["actor_credits"])
                    self.assertIs(type(result["quote_credits"]), int)
                    self.assertEqual(len(result["rate_text"]), 2)
                    for text in result["rate_text"]:
                        self.assertRegex(text, r"^\d+%(, \d+%)?$")
                else:
                    self.assertTrue(set(result) == {"notice"} or result == {"closed_before_offer": True})

    def test_bound_provenance(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "dd9c8fca0e50792da3ace4169de9ce3c7e63af09356f5e2ea017bc2448b62454")
        ref = self.record["reference"]
        self.assertEqual((ref["contract"], ref["executable_sha256"], ref["engine"],
                          ref["engine_version"], ref["pefile_version"]),
                         (adapter.ALGORITHM, EXECUTABLE_SHA256, "unicorn", "2.1.4", "2024.8.26"))
        for key, module in (("adapter_sha256", adapter), ("runner_sha256", runner),
                            ("runtime_sha256", unicorn_runtime)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_field_offer_and_immunity_boundaries(self):
        expected = {
            "funds-27-percent-100": (28, ["SUBVERT"]),
            "funds-28-percent-100": (28, ["SUBVERT", "SUBVERTMENU"]),
            "price-p0-c1-combat-e1-b100": (57, ["SUBVERT", "SUBVERTMENU"]),
            "distance-6-0-0-0-0": (66, ["SUBVERT", "SUBVERTMENU"]),
            "distance-6-1-0-0-0": (8, ["SUBVERT", "SUBVERTMENU"]),
            "distance-6-0-1-0-0": (100, ["SUBVERT", "SUBVERTMENU"]),
            "distance-6-0-1-1-0": (75, ["SUBVERT", "SUBVERTMENU"]),
            "defenses-air-1-0-0-0": (28, ["SUBVERT", "SUBVERTMENU"]),
        }
        for key, result in expected.items():
            output = self.outputs[key]
            self.assertEqual((output["quote_credits"], output["sections"]), result, key)
        for key, notice in (("target-air-0-0-0-0", "PROBEABILSUPERIORITY"),
                            ("target-native_weapon-0-0-0-0", "ALIENPROBE"),
                            ("target-spore_launcher-0-0-0-0", "ALIENPROBE"),
                            ("target-ordinary-0-0-1-0", "MINDIMMUNITY2"),
                            ("price-p3-c1-combat-e0-b100", "IMMUNITY")):
            self.assertEqual(self.outputs[key], {"notice": notice}, key)
        for key in ("target-ordinary-0-1-0-0", "defenses-air-1-1-1-0"):
            self.assertEqual(self.outputs[key], {"closed_before_offer": True})
        for actor in range(1, 8):
            for target in range(1, 8):
                if actor != target:
                    self.assertEqual(self.outputs[f"field-factions-{actor}-{target}"]["quote_credits"], 33)

    def test_action_menu_and_theft_boundaries(self):
        for key, ids in (
            ("actions-0-1-0-0--1-absent", [2, 3, 4, 6]),
            ("actions-1-0-1-1-6-actor", [0, 1, 2, 3, 4, 5, 7, 8]),
            ("actions-1-0-1-1-6-target", [0, 1, 2, 3, 4, 5, 8]),
            ("actions-1-0-1-1-6-last", [0, 1, 2, 3, 4, 5, 8]),
        ):
            self.assertEqual(self.outputs[key]["action_ids"], ids)
        for key, candidate, rejected, state in (
            ("theft-1-41-128--1", 41, 0, 2745024),
            ("theft-1-41-128--2", 9999, 89, 2745024),
            ("theft-1-41-130--1", 9999, 89, 2745024),
            ("theft-1-88-128--1", 9999, 89, 2745024),
            ("mixed-selection-0", 25, 2, 2531011),
            ("mixed-selection-1", 13, 8, 2745024),
            ("mixed-selection-2", 1, 1, 2959037),
        ):
            self.assertEqual(self.outputs[key], dict(candidate_id=candidate, candidates_rejected=rejected,
                                                      rng_state_after=state))

    def test_malformed_fixtures(self):
        row = tech(0, 128)
        for template, changes in (
            (FIELD, {"mode": "bad"}), (FIELD, {"actor": 7}), (FIELD, {"target": False}),
            (FIELD, {"plan": []}), (FIELD, {"target_kind": "unknown"}), (FIELD, {"flat_map": 0}),
            (FIELD, {"prototype_cost": 256}), (FIELD, {"hq": [3, 0]}), (FIELD, {"hq": [0]}),
            (FIELD, {"actor_credits": -1}), (MENU, {"technologies": [row, row]}),
            (MENU, {"captive_slot": 7}), (MENU, {"technologies": [row | {"id": 89}]}),
            (MENU, {"technologies": [row | {"prerequisites": [1, False]}]}),
            (MENU, {"technologies": [row | {"owners": 256}]}), (SCAN, {"rng_seed": -1}),
            (SCAN, {"rng_seed": 2**32}), (SCAN, {"extra": 0}),
        ):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                adapter.validate_case({"algorithm": adapter.ALGORITHM, "input": template | changes})
        with self.assertRaises(ProtocolError):
            adapter.validate_case({"algorithm": "unknown.v1", "input": FIELD})

    def test_bad_image_rejected_before_optional_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in ("unicorn", "pefile"):
                (directory / f"{name}.py").write_text("raise AssertionError('optional dependency imported')\n")
            exe = directory / "unknown.exe"
            exe.write_bytes(b"synthetic image")
            result = subprocess.run(
                [sys.executable, "-S", "-m", adapter.__name__, "--exe", str(exe)], text=True,
                cwd=directory, env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(HERE)))},
                input=canonical({"version": 1, "cases": self.suite["cases"][:1]}),
                capture_output=True, timeout=30,
            )
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("unsupported executable SHA-256:", result.stderr)
