"""Asset-free checks for the governor and colony fixture contracts."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path

from compare import read_json, validate_observations
from diplomacy_probe.evidence_checks import RecordedSuiteChecks
import original
from protocol import ProtocolError, canonical, fingerprint

ROOT = Path(__file__).resolve().parents[1]


class WorldSuiteChecks:
    test_wrong_digest_precedes_emulator_imports = RecordedSuiteChecks.test_wrong_digest_precedes_emulator_imports

    @classmethod
    def setUpClass(cls):
        cls.inputs = ROOT / f"cases/ai-strategy-{cls.topic}.json"
        cls.evidence = ROOT / f"observations/smacx-gog-2.0-ai-strategy-{cls.topic}.json"
        cls.suite = read_json(cls.inputs)
        cls.record = read_json(cls.evidence)
        cls.output = validate_observations(cls.record, cls.suite)

    def test_repeat_and_provenance(self):
        ref = self.record["reference"]
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual((ref["engine"], ref["engine_version"], ref["pefile_version"]),
                         ("unicorn", "2.1.4", "2024.8.26"))
        self.assertEqual(ref["entries"], {k: hex(v) for k, v in self.adapter.ENTRIES.items()})
        self.assertEqual(fingerprint(self.record["observations"]), self.output_hash)
        files = [ROOT / "ai_strategy" / f for f in self.sources]
        files.extend((ROOT / "unicorn_runtime.py", ROOT / "protocol.py"))
        self.assertEqual(ref["source_sha256"],
                         {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files})

    def test_generator_and_fixture_validation(self):
        generated = self.generate()
        self.assertEqual(self.inputs.read_bytes(), (json.dumps(generated, separators=(",", ":"), sort_keys=True) + "\n").encode())
        identities = set()
        for case in generated["cases"]:
            self.adapter.validate_case(case)
            identities.add((case["algorithm"], canonical(case["input"])))
        self.assertEqual(len(identities), len(generated["cases"]))
        self.assertEqual(len(self.output), len(identities))

    def invalid(self, algorithm, **changes):
        prototype = next(c for c in self.suite["cases"] if c["algorithm"] == algorithm)
        case = deepcopy(prototype)
        case["input"].update(changes)
        with self.assertRaises(ProtocolError):
            self.adapter.validate_case(case)

    def test_binding_detects_changed_fixture_and_missing_observation(self):
        changed = deepcopy(self.suite)
        changed["cases"][0]["input"]["unrecorded"] = 1
        with self.assertRaises(ProtocolError):
            validate_observations(self.record, changed)
        with self.assertRaises(ProtocolError):
            validate_observations(dict(self.record, observations=self.record["observations"][1:]), self.suite)
