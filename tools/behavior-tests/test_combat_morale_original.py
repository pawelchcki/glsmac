"""Asset-free integrity, schema and contrast checks for base training traces."""

import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat import combat_morale_original as adapter, trace_runner
from compare import read_json, validate_observations
from generate_combat_morale import suite
import original
from protocol import ProtocolError, canonical, fingerprint, probe_request


HERE = Path(__file__).resolve().parent


class BaseMoraleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/combat-morale.json")
        cls.record = read_json(HERE / "observations/smacx-gog-2.0-combat-morale.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_exact_inputs_observations_and_sources(self):
        generated = suite()
        self.assertEqual(self.suite, generated)
        self.assertEqual(generated, suite())
        self.assertEqual(len(set(canonical(row["input"]) for row in self.suite["cases"])), 1493)
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "7bc605c38f608a22de15e770f16e340b195e6bb18de0dfdbeb672d7c88cb450e")
        ref = self.record["reference"]
        self.assertEqual((ref["contract"], ref["executable_sha256"], ref["engine_version"]),
                         (adapter.ALGORITHM, original.EXECUTABLE_SHA256, "2.1.4"))
        for key, module in (("adapter_sha256", adapter), ("oracle_sha256", original),
                            ("runner_sha256", trace_runner)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_return_domains_and_units(self):
        for case in self.suite["cases"]:
            with self.subTest(case=case["id"]):
                adapter.validate_case(case)
                output = self.outputs[case["id"]]
                self.assertEqual(set(output), {"conventional", "breeding_modifier", "native_lifecycle_modifier"})
                self.assertEqual(set(output["conventional"]), {"land", "sea", "air"})
                for level in output["conventional"].values():
                    self.assertIs(type(level), int)
                    self.assertIn(level, range(5))
                for field, upper in (("breeding_modifier", 7), ("native_lifecycle_modifier", 10)):
                    self.assertIs(type(output[field]), int)
                    self.assertIn(output[field], range(upper + 1))

    def test_isolated_facilities_and_project_ownership(self):
        # Observed control pairs keep local facility state and project ownership distinct.
        out = self.outputs
        self.assertEqual(out["facilities-000"], out["facilities-001"])  # Children's Creche
        self.assertEqual(out["facilities-000"], out["facilities-100"])  # Brood Pit
        self.assertEqual(out["facilities-004"]["conventional"], {"land": 2, "sea": 0, "air": 0})
        self.assertEqual(out["facilities-008"]["conventional"], {"land": 0, "sea": 2, "air": 0})
        self.assertEqual(out["facilities-010"]["conventional"], {"land": 0, "sea": 0, "air": 2})
        self.assertEqual(out["native-001"], out["native-000"])  # rival Neural Amplifier
        self.assertEqual(out["native-002"]["breeding_modifier"], 0)
        self.assertEqual(out["native-002"]["native_lifecycle_modifier"], 1)
        self.assertEqual(out["training-80-rating-2"]["conventional"]["sea"], 2)
        self.assertEqual(out["training-80-rating-1"]["conventional"]["sea"], 4)

    def test_rejects_unsupported_inputs(self):
        case = self.suite["cases"][0]
        with self.assertRaises(ProtocolError):
            adapter.validate_case(dict(case, algorithm="combat.unknown"))
        for changes in ({"base_slot": 3}, {"faction_id": 0}, {"pending_morale": True}, {"faction_psi": 51},
                        {"facilities": [[]]}, {"facilities": ["command_center"] * 2},
                        {"facilities": ["monolith"]}, {"projects": {"cyborg_factory": 1}},
                        {"projects": {"missing": "own"}}, {"projects": []}, {"extra": 0}):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                adapter.validate_case(dict(case, input=case["input"] | changes))

    def test_adapter_refuses_unknown_digest_before_optional_imports(self):
        case = self.suite["cases"][0]
        request = canonical(probe_request({"version": 1, "cases": [case]}))
        with tempfile.TemporaryDirectory() as directory:
            exe = Path(directory) / "terranx.exe"
            with exe.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            result = subprocess.run([sys.executable, "-S", "-m", "combat.combat_morale_original",
                                     "--exe", str(exe)], input=request, capture_output=True,
                                    text=True, cwd=HERE, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsupported executable SHA-256", result.stderr)
        self.assertEqual(result.stdout, "")
