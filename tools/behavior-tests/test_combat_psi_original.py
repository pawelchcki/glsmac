import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat.combat_psi_original import ALGORITHM, validate_case
from compare import read_json, validate_observations
from generate_combat_psi import suite
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, canonical, fingerprint, probe_request


DIRECTORY = Path(__file__).resolve().parent


class StrategicPsiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(DIRECTORY / "cases/combat-psi.json")
        cls.record = read_json(DIRECTORY / "observations/smacx-gog-2.0-combat-psi.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_repeated_record_and_reproducible_input_matrix(self):
        generated = suite()
        self.assertEqual(self.suite, generated)
        self.assertEqual(suite(), generated)
        self.assertEqual(len(self.outputs), 676)
        self.assertEqual(len({canonical(c["input"]) for c in self.suite["cases"]}), len(self.outputs))
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["contract"], ALGORITHM)
        self.assertEqual(reference["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual((reference["engine"], reference["engine_version"]), ("unicorn", "2.1.4"))
        self.assertEqual([row["name"] for row in reference["functions"]],
                         ["weap_strat", "arm_strat", "psi_factor"])
        self.assertEqual(fingerprint(self.record["observations"]),
                         "25f93778778c758cce4cdca63e5c87309859dc553330dad5689e5d1749ba492b")

    def test_numeric_schema_and_project_ownership_controls(self):
        project_pairs = {}
        for case in self.suite["cases"]:
            values = validate_case(case)
            scores = self.outputs[case["id"]]
            self.assertEqual(set(scores), {"weapon_score", "armor_score"})
            for score in scores.values():
                self.assertIs(type(score), int)
                self.assertGreaterEqual(score, 0)
            if case["id"].startswith("psi-projects-"):
                common = tuple(values[key] for key in ("faction", "faction_psi_percent",
                                                       "enemy_best_weapon", "enemy_best_armor"))
                owners = (values["dream_twister_owner"], values["neural_amplifier_owner"])
                project_pairs.setdefault(common, {})[owners] = scores
        self.assertEqual(len(project_pairs), 44)
        for (faction, *_), group in project_pairs.items():
            foreign = 1 + faction % 7
            self.assertEqual(len(group), 9)
            self.assertEqual(group[foreign, foreign], group[None, None])
            for owner in (None, faction, foreign):
                self.assertEqual(group[faction, owner]["armor_score"], group[None, owner]["armor_score"])
                self.assertEqual(group[owner, faction]["weapon_score"], group[owner, None]["weapon_score"])
        sample = project_pairs[3, 25, 12, 8]
        self.assertEqual(sample[None, None], {"weapon_score": 15, "armor_score": 10})
        self.assertEqual(sample[3, 3], {"weapon_score": 22, "armor_score": 15})

    def test_rejects_unsupported_inputs(self):
        case = self.suite["cases"][0]
        for field, value in (("enemy_best_weapon", True), ("enemy_best_armor", -1),
                             ("land_psi_offense", 0), ("land_psi_defense", 9),
                             ("faction", 0), ("faction_psi_percent", -101),
                             ("dream_twister_owner", 0), ("neural_amplifier_owner", False),
                             ("planet", 1)):
            with self.subTest(field=field), self.assertRaises(ProtocolError):
                validate_case(dict(case, input=case["input"] | {field: value}))
        incomplete = case["input"].copy()
        del incomplete["enemy_best_armor"]
        with self.assertRaises(ProtocolError):
            validate_case(dict(case, input=incomplete))
        with self.assertRaises(ProtocolError):
            validate_case(dict(case, algorithm="combat.unknown"))

    def test_cli_rejects_wrong_fingerprint_without_reference_dependencies(self):
        request = {"version": 1, "cases": self.suite["cases"][:1]}
        with tempfile.TemporaryDirectory() as temporary:
            exe = Path(temporary) / "terranx.exe"
            with exe.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            process = subprocess.run(
                [sys.executable, "-S", "-m", "combat.combat_psi_original", "--exe", str(exe)],
                env={**os.environ, "PYTHONPATH": str(DIRECTORY)},
                input=canonical(probe_request(request)), capture_output=True, text=True, check=False,
            )
        self.assertEqual(process.returncode, 1)
        self.assertEqual(process.stdout, "")
        self.assertIn("unsupported executable SHA-256", process.stderr)
