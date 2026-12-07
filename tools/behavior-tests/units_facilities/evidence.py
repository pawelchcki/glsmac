"""Asset-free integrity checks shared by the unit and base reference contracts."""

import importlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import original
from combat import trace_runner
from compare import read_json, validate_observations
from protocol import canonical, fingerprint, probe_request


DIRECTORY = Path(__file__).resolve().parents[1]
# The capture metadata pins the adapter, runner, and oracle. These two modules
# additionally implement memory guards and checkpoint selection for state traces.
CHECKPOINT_SOURCES = {
    "economy/blocks.py": "a57e5a6ea40e95ce25fa3b4d86c54fea9937c7ccde2381ade5276598c65d501b",
    "units_facilities/checkpoints.py": "d6bbc09bfa395dcb9976467bdc76881ef23310d251f0cba17a75fa5d2e1cc119",
}


class EvidenceMixin:
    """Each suite supplies its topic, case count and canonical observation digest."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        stem = f"units-facilities-{cls.topic}"
        cls.suite = read_json(DIRECTORY / "cases" / f"{stem}.json")
        cls.record = read_json(DIRECTORY / "observations" / f"smacx-gog-2.0-{stem}.json")
        cls.outputs = validate_observations(cls.record, cls.suite)
        cls.adapter = importlib.import_module(f"units_facilities.{cls.topic}_original")

    def test_regeneration_and_reference_identity(self):
        generator = importlib.import_module(f"generate_units_facilities_{self.topic}")
        for _ in range(2):
            self.assertEqual(self.suite, generator.generate())
        cases = self.suite["cases"]
        self.assertEqual(len({canonical(row["input"]) for row in cases}), self.case_count)
        self.assertEqual(len(self.outputs), self.case_count)
        for row in cases:
            self.adapter.validate_case(row)
        self.assertEqual(self.record["repeat"], 2)
        reference = self.record["reference"]
        self.assertEqual(reference["executable_sha256"], original.EXECUTABLE_SHA256)
        self.assertEqual(reference["contract"], self.adapter.ALGORITHM)
        self.assertEqual((reference["engine"], reference["engine_version"]), ("unicorn", "2.1.4"))
        for field, module in (("adapter_sha256", self.adapter), ("oracle_sha256", original),
                              ("runner_sha256", trace_runner)):
            self.assertEqual(reference[field], trace_runner.source_hash(module.__file__))
        if self.topic in ("repair", "growth", "upkeep", "mobility"):
            for path, digest in CHECKPOINT_SOURCES.items():
                self.assertEqual(trace_runner.source_hash(DIRECTORY / path), digest)
        functions = [{"name": name, "entry": f"0x{start:08X}", "end": f"0x{end:08X}"}
                     for name, start, end in self.adapter.FUNCTIONS]
        self.assertEqual(reference["functions"], functions)
        self.assertEqual(fingerprint(self.record["observations"]), self.observation_sha256)

    def test_digest_check_precedes_optional_imports(self):
        # The import guard also catches optional imports made and swallowed by a runner.
        script = """
import runpy, sys
class Guard:
    def find_spec(self, name, *args):
        if name.split('.')[0] in ('unicorn', 'pefile'):
            raise AssertionError('optional import before digest: ' + name)
sys.meta_path.insert(0, Guard())
runpy.run_module(sys.argv.pop(1), run_name='__main__', alter_sys=True)
"""
        request = probe_request({"version": 1, "cases": self.suite["cases"][:1]})
        with tempfile.TemporaryDirectory() as temporary:
            exe = Path(temporary, "wrong.exe")
            with exe.open("wb") as stream:
                stream.truncate(original.EXECUTABLE_SIZE)
            result = subprocess.run(
                [sys.executable, "-S", "-c", script, self.adapter.__name__, "--exe", str(exe)],
                env={**os.environ, "PYTHONPATH": str(DIRECTORY)}, cwd=temporary,
                input=canonical(request), capture_output=True, text=True, timeout=15,
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("unsupported executable SHA-256", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")
