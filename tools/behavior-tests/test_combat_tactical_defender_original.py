"""Asset-free integrity, fixture bounds, and observable defender-selection witnesses."""

from collections import Counter
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from combat_tactical import defender_original as adapter
from compare import read_json, validate_observations
from generate_combat_tactical_defender import suite
from original import EXECUTABLE_SHA256, EXECUTABLE_SIZE
from protocol import ProtocolError, canonical, fingerprint, probe_request


HERE = Path(__file__).resolve().parent


class DefenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = read_json(HERE / "cases/combat-tactical-defender.json")
        cls.record = read_json(HERE / "observations/smacx-gog-2.0-combat-tactical-defender.json")
        cls.results = validate_observations(cls.record, cls.suite)

    def test_exact_record(self):
        self.assertEqual(self.suite, suite())
        self.assertEqual(len({canonical(row["input"]) for row in self.suite["cases"]}), 1345)
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], adapter.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], EXECUTABLE_SHA256)
        self.assertEqual(ref["engine_version"], "2.1.4")
        for field, local in (("adapter_sha256", Path(adapter.__file__)),
                             ("oracle_sha256", HERE / "original.py"),
                             ("runner_sha256", HERE / "combat/trace_runner.py")):
            self.assertEqual(ref[field], hashlib.sha256(local.read_bytes()).hexdigest())
        self.assertEqual([f["name"] for f in ref["functions"]], [f[0] for f in adapter.FUNCTIONS])
        self.assertEqual(fingerprint(self.record["observations"]),
                         "73a0a1270d1706f393e56060a8ba9e8de50de9e15b6ceed8073fa209b202b9a5")

    def test_traversal_and_domain_coverage(self):
        visited, skipped = 0, 0
        selected = Counter()
        for case in self.suite["cases"]:
            values = adapter.validate_case(case)
            result = self.results[case["id"]]
            visits = result["visits"]
            self.assertEqual(set(result), {"visits", "selected"})
            self.assertEqual([v["vehicle"] for v in visits], values["chain"])
            self.assertIn(result["selected"], values["chain"])
            selected[result["selected"]] += 1
            visited += len(visits)
            for v in visits:
                self.assertEqual(set(v), {"vehicle", "strengths", "score", "leader"})
                if v["strengths"] is None:
                    self.assertIsNone(v["score"])
                    self.assertIsNone(v["leader"])
                    skipped += 1
                else:
                    self.assertEqual(len(v["strengths"]), 2)
                    self.assertTrue(all(type(s) is int for s in v["strengths"]))
                    self.assertIs(type(v["score"]), int)
                    self.assertIn(v["leader"], values["chain"])
        self.assertEqual((visited, skipped), (2856, 94))
        self.assertEqual(selected, {1: 649, 2: 626, 3: 70})

    def test_ties_damage_and_eligibility(self):
        equal = self.results["ties-0002"]
        damaged = self.results["damage-0086"]
        self.assertEqual([v["strengths"] for v in equal["visits"]], [[1024, 1024]] * 2)
        self.assertEqual([v["strengths"] for v in damaged["visits"]], [[1024, 1024]] * 2)
        self.assertEqual([v["leader"] for v in equal["visits"]], [1, 2])
        self.assertEqual([v["leader"] for v in damaged["visits"]], [1, 1])
        self.assertEqual(self.results["ties-0015"]["selected"], 1)
        self.assertEqual(self.results["ties-0014"]["selected"], 3)
        ocean = self.results["mixed-0949"]
        self.assertEqual(ocean["selected"], 1)
        self.assertEqual(ocean["visits"][0], dict(vehicle=2, strengths=None, score=None, leader=None))
        self.assertEqual(self.results["roles-1341"]["visits"][1]["strengths"], [1152, 512])

    def test_invalid_fixtures(self):
        case = self.suite["cases"][0]
        u = case["input"]["stack"][0]
        for patch in (dict(chain=[False]), dict(chain=[1, 1]), dict(chain=[]), dict(start=2),
                      dict(prefer_artillery=1), dict(site="crater"), dict(extra=0),
                      dict(stack=[]), dict(stack=[u] * 4), dict(attacker=u | {"profile": []}),
                      dict(stack=[u | {"morale": True}]), dict(stack=[u | {"damage": 10}]),
                      dict(stack=[u | {"designated": 0}]), dict(stack=[{"profile": "scout"}])):
            with self.subTest(patch=patch), self.assertRaises(ProtocolError):
                adapter.validate_case(case | {"input": case["input"] | patch})
        with self.assertRaises(ProtocolError):
            adapter.validate_case(case | {"algorithm": "other"})

    def test_digest_rejected_without_optional_modules(self):
        request = probe_request(dict(version=1, cases=self.suite["cases"][:1]))
        with tempfile.TemporaryDirectory() as where:
            fake = Path(where) / "terranx.exe"
            with fake.open("wb") as stream:
                stream.truncate(EXECUTABLE_SIZE)
            result = subprocess.run(
                [sys.executable, "-S", "-m", "combat_tactical.defender_original", "--exe", str(fake)],
                env={**os.environ, "PYTHONPATH": str(HERE)}, input=canonical(request),
                text=True, capture_output=True, check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256", result.stderr)
