"""Asset-free checks shared by the directed diplomacy and atrocity suites."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from combat import trace_runner
from compare import read_json, validate_observations
import original
from protocol import canonical, fingerprint


ROOT = Path(__file__).resolve().parents[1]


class RecordedSuiteChecks:
    @classmethod
    def setUpClass(cls):
        topic = cls.adapter.__name__.split(".")[-1].removesuffix("_original")
        cls.inputs = ROOT / f"cases/diplomacy-probe-{topic}.json"
        cls.evidence = ROOT / f"observations/smacx-gog-2.0-diplomacy-probe-{topic}.json"
        cls.suite = read_json(cls.inputs)
        cls.record = read_json(cls.evidence)
        cls.outputs = validate_observations(cls.record, cls.suite)

    def test_generator_and_input_binding(self):
        for _ in range(2):
            generated = json.dumps(self.generate(), separators=(",", ":"), sort_keys=True) + "\n"
            self.assertEqual(self.inputs.read_bytes(), generated.encode())
        self.assertEqual(len(self.outputs), self.count)
        for case in self.suite["cases"]:
            self.adapter.validate_case(case)
        self.assertEqual(len({canonical(row["input"]) for row in self.suite["cases"]}), self.count)
        self.assertEqual(self.record["suite_sha256"], self.input_hash)

    def test_frozen_original_evidence(self):
        self.assertEqual(hashlib.sha256(self.evidence.read_bytes()).hexdigest(), self.file_hash)
        self.assertEqual(fingerprint(self.record["observations"]), self.output_hash)
        self.assertEqual(self.record["repeat"], 2)
        ref = self.record["reference"]
        self.assertEqual(ref["contract"], self.adapter.ALGORITHM)
        self.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual((ref["engine"], ref["engine_version"]), ("unicorn", "2.1.4"))
        for key, module in (("adapter_sha256", self.adapter), ("oracle_sha256", original),
                            ("runner_sha256", trace_runner)):
            self.assertEqual(ref[key], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())

    def test_wrong_digest_precedes_emulator_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            exe = directory / "wrong.exe"
            with exe.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            for name in ("pefile", "unicorn"):
                (directory / f"{name}.py").write_text("raise AssertionError('unexpected import')\n")
            result = subprocess.run(
                [sys.executable, "-S", "-m", self.adapter.__name__, "--exe", str(exe)],
                env={**os.environ, "PYTHONPATH": os.pathsep.join((tmp, str(ROOT)))}, cwd=directory,
                input=canonical({"version": 1, "cases": self.suite["cases"][:1]}),
                capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("unsupported executable SHA-256:", result.stderr)
