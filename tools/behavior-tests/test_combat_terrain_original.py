"""Asset-free checks on the terrain factor, label state and reference boundary."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat.combat_terrain_original import ALGORITHM, validate_case
from compare import read_json, validate_observations
from generate_combat_terrain import generate
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, canonical, fingerprint


DIRECTORY = Path(__file__).resolve().parent


class TerrainDefenseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(DIRECTORY / "cases/combat-terrain.json")
        cls.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-combat-terrain.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_repeat_and_reproducibility(self):
        for _ in range(2):
            self.assertEqual(self.suite, generate())
        self.assertEqual(len(self.outputs), 480)
        self.assertEqual(len({canonical(c["input"]) for c in self.suite["cases"]}), 480)
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], ALGORITHM)
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((reference["engine"], reference["engine_version"]), ("unicorn", "2.1.4"))
        self.assertEqual(fingerprint(self.record["observations"]),
                         "00782772d5d7f9fdae448e27bd29d495b8249a1b9b30e92a69488289057c4869")

    def test_terrain_factor_and_label_witnesses(self):
        for case in self.suite["cases"]:
            values = validate_case(case)
            output = self.outputs[case["id"]]
            self.assertEqual(set(output), {"factor_half_units", "terrain_label"})
            self.assertIs(type(output["factor_half_units"]), int)
            self.assertIn(output["factor_half_units"], (2, 3, 4))
            self.assertIn(output["terrain_label"], ("unchanged", "rocky", "forest", "fungus"))
            if values["feature"] == "base" or values["altitude"] < 3:
                self.assertEqual(output, {"factor_half_units": 2, "terrain_label": "unchanged"})
        samples = {
            "alt3-rock0-clear-none-infantry-vs-infantry-pholus-1": (2, "rocky"),
            "alt3-rock0-forest-none-infantry-vs-infantry-pholus-1": (3, "forest"),
            "alt3-rock0-forest-none-aircraft-vs-infantry-pholus-1": (2, "rocky"),
            "alt3-rock2-forest-none-aircraft-vs-infantry-pholus-1": (3, "rocky"),
            "alt3-rock0-fungus-none-infantry-vs-infantry-pholus2": (4, "fungus"),
            "alt3-rock0-fungus-none-infantry-vs-infantry-pholus1": (2, "unchanged"),
            "alt3-rock0-fungus-none-infantry-vs-infantry-pholus7": (3, "fungus"),
            "alt3-rock0-fungus-none-mind_worms-vs-infantry-pholus-1": (2, "unchanged"),
            "alt3-rock0-fungus-none-custom_psi-vs-infantry-pholus-1": (3, "fungus"),
        }
        for case_id, (factor, label) in samples.items():
            with self.subTest(case=case_id):
                self.assertEqual(self.outputs[case_id], {"factor_half_units": factor, "terrain_label": label})

    def test_rejects_bad_inputs(self):
        case = self.suite["cases"][0]
        for field, invalid in (("altitude", True), ("altitude", 8), ("rockiness", 3),
                               ("attacker", []), ("defender", "aircraft"), ("feature", False),
                               ("altitude", 1), ("pholus_owner", 0), ("extra_rule", 1)):
            with self.subTest(field=field, value=invalid), self.assertRaises(ProtocolError):
                validate_case(dict(case, input=case["input"] | {field: invalid}))
        with self.assertRaises(ProtocolError):
            validate_case(dict(case, algorithm="combat.unknown"))
        with self.assertRaises(ProtocolError):
            validate_case(dict(case, input={}))

    def test_rejects_unrecognized_executable_without_emulator(self):
        request = canonical({"version": 1, "cases": self.suite["cases"][:1]})
        with tempfile.TemporaryDirectory() as temporary:
            exe = Path(temporary, "unrecognized.exe")
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = subprocess.run(
                [sys.executable, "-S", "-m", "combat.combat_terrain_original", "--exe", str(exe)],
                env={**os.environ, "PYTHONPATH": str(DIRECTORY)}, input=request,
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsupported executable SHA-256", result.stderr)
        self.assertEqual(result.stdout, "")
