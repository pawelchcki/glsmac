"""Asset-free checks shared by the movement and faction helper evidence tests."""

import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

import compare
import original
from protocol import canonical, fingerprint
from world_rules import trace_runner


ROOT = Path(__file__).resolve().parents[1]


def load_suite(name):
    suite = compare.read_json(ROOT / "cases" / f"world-{name}.json")
    record = compare.read_json(ROOT / "observations" / f"smacx-gog-2.0-world-{name}.json")
    return suite, record, compare.validate_observations(record, suite)


def check_record(test, suite, record, generator, adapter, digest):
    test.assertEqual(suite, generator())
    test.assertEqual(generator(), generator())
    cases = suite["cases"]
    test.assertEqual(len(cases), len({(c["algorithm"], fingerprint(c["input"])) for c in cases}))
    for case in cases:
        adapter.validate_case(case)
    test.assertEqual(record["repeat"], 2)
    ref = record["reference"]
    test.assertEqual(ref["executable_sha256"], original.EXECUTABLE_SHA256)
    test.assertEqual((ref["engine"], ref["engine_version"]), ("unicorn", "2.1.4"))
    for name, module in (("adapter", adapter), ("runner", trace_runner), ("oracle", original)):
        test.assertEqual(ref[f"{name}_sha256"], hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())
    test.assertEqual(fingerprint(record["observations"]), digest)


def check_cli_rejection(test, module, case):
    with tempfile.TemporaryDirectory() as temporary:
        exe = Path(temporary) / "terranx.exe"
        with exe.open("wb") as stream:
            stream.truncate(original.EXECUTABLE_SIZE)
        command = [sys.executable, "-S", "-m", module, "--exe", str(exe)]
        for row, reason in ((case, "unsupported executable SHA-256"),
                            (dict(case, algorithm="unknown.v1"), "unsupported algorithm")):
            result = subprocess.run(command, cwd=ROOT, input=canonical({"version": 1, "cases": [row]}),
                                    text=True, capture_output=True, timeout=10)
            test.assertEqual(result.returncode, 1)
            test.assertIn(reason, result.stderr)
            test.assertEqual(result.stdout, "")
