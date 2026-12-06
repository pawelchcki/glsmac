"""Check the Classic terrestrial diplomacy grid and its read-only predicate."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from classic_smac import runtime
from classic_smac_ai import diplomacy_original as adapter
from compare import read_json, validate_observations
from generate_classic_smac_ai_diplomacy import generate
from protocol import ProtocolError, fingerprint


ROOT = Path(__file__).resolve().parent


class ClassicDiplomacyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = ROOT / "cases/classic-smac-ai-diplomacy.json"
        cls.suite = read_json(cls.cases)
        cls.record = read_json(ROOT / "observations/smac-gog-classic-ai-diplomacy.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_grid_and_provenance(self):
        self.assertEqual(self.cases.read_text(), json.dumps(generate(), separators=(",", ":"), sort_keys=True) + "\n")
        self.assertEqual(len(self.outputs), 1376)
        self.assertEqual(self.record["repeat"], 2)
        meta = self.record["reference"]
        self.assertEqual((meta["executable_sha256"], meta["engine"], meta["engine_version"]),
                         (runtime.EXECUTABLE_SHA256, "unicorn", "2.1.4"))
        self.assertEqual(meta["functions"][0]["address"], "0x5728a0")
        for filename, digest in meta["source_sha256"].items():
            self.assertEqual(hashlib.sha256((ROOT / filename).read_bytes()).hexdigest(), digest)
        self.assertEqual(fingerprint(self.record["observations"]),
                         "67c54579291ed8199465e316272f9057fef0741e6bfa32d11d21d19f38a4ea49")
        for case in self.suite["cases"]:
            adapter.validate(case["algorithm"], case["input"])

    def test_predicates_and_thresholds(self):
        for result in self.outputs.values():
            self.assertEqual(set(result), {"wants_to_attack"})
            self.assertIs(type(result["wants_to_attack"]), bool)
        self.assertEqual(sum(r["wants_to_attack"] for r in self.outputs.values()), 978)
        for case_id, expected in (("force-a8-t12-s0-f4", False), ("force-a8-t12-s1-f16", True),
                                  ("region-2-hq-none-bases0", True), ("region-2-hq-actor-bases0", False),
                                  ("rivalry-turn99-bases5-r0-d2", True), ("rivalry-turn100-bases5-r0-d2", False)):
            self.assertEqual(self.outputs[case_id], {"wants_to_attack": expected})
        slots = {tuple(c["input"]["slots"][:2]) for c in self.suite["cases"]}
        self.assertEqual(slots, {(a, t) for a in range(1, 8) for t in range(1, 8) if a != t})

    def test_rejects_aliens_and_unbounded_regions(self):
        sample = self.suite["cases"][0]["input"]
        for side in adapter.SIDES:
            with self.assertRaisesRegex(ProtocolError, "terrestrial"):
                adapter.validate(adapter.ALGORITHM, sample | {"profiles": {side: {"alien": True}}})
        for bad in ({"headquarters": {"target": 128}}, {"profiles": {"third": {"base_count": -1}}},
                    {"slots": [1, 2, 1]}):
            with self.assertRaises(ProtocolError):
                adapter.validate(adapter.ALGORITHM, sample | bad)

    def test_rejects_unknown_executable(self):
        with TemporaryDirectory() as tmp:
            executable = Path(tmp) / "terran.exe"
            with executable.open("wb") as stream:
                stream.truncate(runtime.EXECUTABLE_SIZE)
            with self.assertRaisesRegex(runtime.ProbeError, "unsupported Classic terran.exe fingerprint"):
                runtime.ClassicOracle(executable)
