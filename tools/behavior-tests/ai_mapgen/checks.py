"""Asset-free provenance checks for the component and zone-of-control contracts."""

import hashlib
from pathlib import Path

from compare import read_json, validate_observations
from diplomacy_probe.evidence_checks import RecordedSuiteChecks
import original
from protocol import fingerprint
from ai_mapgen import runner


class SuiteChecks(RecordedSuiteChecks):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.inputs = root / f"cases/ai-mapgen-{cls.topic}.json"
        cls.evidence = root / f"observations/smacx-gog-2.0-ai-mapgen-{cls.topic}.json"
        cls.suite = read_json(cls.inputs)
        cls.record = read_json(cls.evidence)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_frozen_original_evidence(self):
        self.assertEqual(self.record["repeat"], 2)
        self.assertEqual(self.file_hash, hashlib.sha256(self.evidence.read_bytes()).hexdigest())
        self.assertEqual(self.output_hash, fingerprint(self.record["observations"]))
        reference = self.record["reference"]
        self.assertEqual(reference["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual((reference["engine"], reference["engine_version"], reference["pefile_version"]),
                         ("unicorn", "2.1.4", "2024.8.26"))
        files = [Path(m.__file__) for m in (self.adapter, original, runner)]
        self.assertEqual(reference["source_sha256"],
                         {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
