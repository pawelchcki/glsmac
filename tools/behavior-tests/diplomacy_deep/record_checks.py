"""Shared asset-free evidence and runner checks for treaty and trade probes."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from base_lifecycle import runtime
from compare import read_json, validate_observations
from original import EXECUTABLE_SHA256
from protocol import ProtocolError, canonical, fingerprint
import unicorn_runtime


ROOT = Path(__file__).resolve().parents[1]


class RecordChecks:
    @classmethod
    def setUpClass(cls):
        topic = cls.adapter.__name__.split(".")[-1].removesuffix("_original")
        cls.inputs = ROOT / f"cases/diplomacy-deep-{topic}.json"
        cls.suite = read_json(cls.inputs)
        cls.record = read_json(ROOT / f"observations/smacx-gog-2.0-diplomacy-deep-{topic}.json")
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_record_and_generator_bindings(self):
        generated = self.generate()
        self.assertEqual(self.inputs.read_text(), json.dumps(generated, separators=(",", ":"), sort_keys=True) + "\n")
        self.assertEqual(self.record["suite_sha256"], self.input_hash)
        self.assertEqual(fingerprint(self.outputs), self.output_hash)
        self.assertEqual(len({canonical(c["input"]) for c in generated["cases"]}), len(self.outputs))
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual((ref["executable_sha256"], ref["contract"]), (EXECUTABLE_SHA256, self.adapter.ALGORITHM))
        self.assertEqual((ref["engine_version"], ref["pefile_version"]), ("2.1.4", "2024.8.26"))
        for key, module in (("adapter", self.adapter), ("runner", runtime), ("runtime", unicorn_runtime)):
            self.assertEqual(ref[key + "_sha256"], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())
        for case in generated["cases"]:
            self.adapter.validate_case(case)

    def test_fingerprint_gate_precedes_optional_imports(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "wrong.exe").write_bytes(b"synthetic fixture")
            for name in ("unicorn", "pefile"):
                (path / f"{name}.py").write_text("raise AssertionError('optional module imported')\n")
            probe = subprocess.run(
                [sys.executable, "-S", "-m", self.adapter.__name__, "--exe", "wrong.exe"], cwd=temp,
                env={**os.environ, "PYTHONPATH": os.pathsep.join((temp, str(ROOT)))},
                input=canonical({"version": 1, "cases": self.suite["cases"][:1]}),
                text=True, capture_output=True, timeout=15,
            )
        self.assertEqual(probe.returncode, 1)
        self.assertEqual(probe.stdout, "")
        self.assertIn("unsupported executable SHA-256:", probe.stderr)

    def reject_changes(self, mode, pairs):
        case = next(c for c in self.suite["cases"] if c["input"].get("mode") == mode)
        for key, value in pairs:
            with self.subTest(mode=mode, key=key, value=value), self.assertRaises(ProtocolError):
                self.adapter.validate_case(case | {"input": case["input"] | {key: value}})
        with self.assertRaises(ProtocolError):
            self.adapter.validate_case(case | {"algorithm": "unknown"})
